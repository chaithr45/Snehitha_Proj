#!/usr/bin/env python3
"""
Cross-dataset test: the deployed int8 fall detector, trained on KFall only, on SisFall.

SisFall (Sucerquia et al., Sensors 2017): 38 subjects -- 23 adults aged 19-30 and 15 aged
60-75 -- with a waist-worn ADXL345 accelerometer and ITG3200 gyroscope at 200 Hz; 4,505
recordings (2,707 activities of daily living, 1,798 falls). The elderly subjects performed
activities only, except SE06 (a judo expert), who also simulated falls.

Nothing is retrained or re-tuned. The device's int8 model (fall_model_int8.tflite), its input
scaling (fall_model_data.h), threshold and two-window rule, and the impact + posture rule
with the thresholds selected on KFall (1.8 g, 60 deg) are used exactly as on KFall.

SisFall's axes coincide with the device's default mounting (+y down, +z forward: an upright
subject reads about (0, -0.97, -0.14) g, a supine one about (0, -0.07, 0.98) g), and its gyroscope
axes are consistent with its accelerometer (checked from the rotation kinematics), so the
raw data need no axis mapping (both checks are repeated by axis_check() and stored in the
results).

Conditions (the same recordings in every condition)
  as_worn        SisFall as recorded
  calibrated     per subject, the device's two-pose orientation calibration, computed from
                 that subject's D16 recording ("standing, slowly bending without bending
                 knees, and getting up"): the first still 2 s while standing, then the still
                 2 s bent furthest forward (the device's stillness test: sd |a| <= 0.05 g)
  tilted45       every subject's device mounted 45 deg off, about a random axis
  tilted45_cal   the same, followed by the two-pose calibration from the tilted D16 recording

False alarms are also broken down into vigorous activities (jogging, fast stairs, stumbling,
jumping: D03, D04, D06, D18, D19) and all other activities.

Impact time: SisFall has no impact labels, so the peak of |a| (200 Hz, unfiltered) is used.
A fall counts as detected for an alarm from 1 s before that peak onwards (as on KFall);
latency is measured from the peak. Every alarm in an activity recording is a false alarm.

    python research/sisfall_eval.py --data path/to/SisFall_dataset

Writes research/results/sisfall.json and research/results/fig_sisfall.png. The parsed data
are cached in research/results/cache/ (not committed).
"""
import argparse
import glob
import json
import os
import re
import sys
from collections import Counter
from multiprocessing import Pool

import numpy as np
from scipy.signal import resample_poly
from scipy.stats import binomtest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import phase1_pipeline as P  # noqa: E402
import experiments as E  # noqa: E402

FS_RAW = 200
THR_UFT, THR_ANG = 1.8, 60.0          # impact + posture thresholds selected on KFall (4 of 5 folds)
CONDITIONS = ("as_worn", "calibrated", "tilted45", "tilted45_cal")
CAL_TASK = "D16"
# Activities with sustained running, jumping or stumbling (SisFall readme): jogging slowly and
# quickly, stairs quickly, stumble while walking, gently jump. Used only to break down false alarms.
VIGOROUS = {"D03", "D04", "D06", "D18", "D19"}
NAME = re.compile(r"([DF])(\d{2})_(S[AE]\d{2})_R(\d{2})\.txt$", re.IGNORECASE)


# ---------------------------------------------------------------------------- data
def read_raw(path):
    import pandas as pd
    df = pd.read_csv(path, header=None, usecols=range(6), skipinitialspace=True,
                     on_bad_lines="skip", engine="c")
    return df.apply(pd.to_numeric, errors="coerce").dropna().to_numpy(np.float64)


def load_one(path):
    raw = read_raw(path)
    acc = raw[:, :3] * P.ACC_SCALE
    peak = int(np.argmax(np.linalg.norm(acc, axis=1)))
    x = P.preprocess(raw)                                   # 50 Hz, causal 5 Hz low-pass, g and deg/s
    acc50 = resample_poly(acc, P.FS, FS_RAW, axis=0).astype(np.float32)   # unfiltered, for calibration
    return x, acc50, peak / FS_RAW


def load(root, cache):
    path = os.path.join(cache, "sisfall_eval_cache.npz")
    if os.path.exists(path):
        z = np.load(path, allow_pickle=True)
        return list(z["meta"]), list(z["x"]), list(z["acc"])
    files = sorted(f for f in glob.glob(os.path.join(root, "**", "*.txt"), recursive=True)
                   if NAME.search(os.path.basename(f)))
    if not files:
        raise SystemExit(f"No SisFall recordings (e.g. F01_SA01_R01.txt) under {root}")
    print(f"[sisfall] parsing {len(files)} recordings ...")
    with Pool() as pool:
        out = pool.map(load_one, files, chunksize=16)
    meta = []
    for f, (x, _, imp) in zip(files, out):
        kind, act, subj, rep = NAME.search(os.path.basename(f)).groups()
        meta.append(dict(subject=subj.upper(), task=f"{kind.upper()}{act}", rep=int(rep),
                         is_fall=kind.upper() == "F", impact_s=imp, dur_s=len(x) / P.FS))
    xs = [o[0] for o in out]
    accs = [o[1] for o in out]
    os.makedirs(cache, exist_ok=True)
    obj = lambda L: np.array(L + [None], dtype=object)[:-1]  # noqa: E731  (ragged object arrays)
    np.savez(path, meta=np.array(meta, dtype=object), x=obj(xs), acc=obj(accs))
    return meta, xs, accs


# ---------------------------------------------------------------------------- axis check
def axis_check(root):
    """Mean gravity direction of upright (first second of D07) and supine (first second of D14)
    subjects, and how well each of the 48 axis permutations / sign changes of the gyroscope
    predicts the rotation of the gravity vector, d(u)/dt = -w x u, on bending and lying tasks."""
    import itertools
    from scipy.signal import butter, sosfiltfilt

    def first_r01(task):
        return sorted(glob.glob(os.path.join(root, "S*", f"{task}_*_R01.txt")))

    def unit_mean(task):
        v = []
        for f in first_r01(task):
            a = read_raw(f)[:FS_RAW, :3].mean(0)
            v.append(a / np.linalg.norm(a))
        return np.mean(v, 0).round(2).tolist()

    sos = butter(2, 1.5, fs=FS_RAW, output="sos")
    U, Wr, dU = [], [], []
    for task in ("D16", "D07", "D12", "D14", "D15", "D09"):
        for f in [f for f in first_r01(task) if os.path.basename(os.path.dirname(f)).startswith("SA")][:12]:
            raw = read_raw(f)
            a = sosfiltfilt(sos, raw[:, :3] * P.ACC_SCALE, axis=0)
            u = a / np.linalg.norm(a, axis=1, keepdims=True)
            U.append(u); dU.append(np.gradient(u, 1 / FS_RAW, axis=0))
            Wr.append(np.deg2rad(sosfiltfilt(sos, raw[:, 3:6] * P.GYR_SCALE, axis=0)))
    U, Wr, dU = map(np.vstack, (U, Wr, dU))
    base = np.mean(np.sum(dU ** 2, 1))
    fits = sorted((float(np.mean(np.sum((-np.cross(Wr[:, list(p)] * np.array(sg), U) - dU) ** 2, 1)) / base),
                   "".join("+-"[s < 0] + "xyz"[i] for i, s in zip(p, sg)))
                  for p in itertools.permutations(range(3)) for sg in itertools.product((1, -1), repeat=3))
    return dict(upright_g=unit_mean("D07"), supine_g=unit_mean("D14"),
                gyro_axes_best=fits[0][1], gyro_rel_error_best=fits[0][0],
                gyro_rel_error_second=fits[1][0], gyro_axes_second=fits[1][1])


# ---------------------------------------------------------------------------- device calibration
def still_windows(acc, n=2 * P.FS):
    """Unit gravity of every 2 s span that passes the device's stillness test."""
    out = []
    for s in range(0, len(acc) - n + 1, P.FS // 5):
        w = acc[s:s + n]
        m = np.linalg.norm(w, axis=1)
        if m.std() <= 0.05 and 0.7 <= m.mean() <= 1.3:
            g = w.mean(0)
            out.append((s, g / np.linalg.norm(g)))
    return out


def two_pose_rotation(acc):
    """The firmware's calibration (provision.c): rows X = Y x Z, Y = -up, Z = forward, where
    forward = -(b - (b.up) up) from the bent pose b. None if no valid pair of poses exists."""
    st = still_windows(acc)
    early = [g for s, g in st if s <= 3 * P.FS]
    if not early:
        return None, None
    a = early[0]
    best, bend = None, 0.0
    for _, b in st:
        f = -(b - (b @ a) * a)
        fn = np.linalg.norm(f)
        if fn >= 0.34 and fn > bend:          # at least 20 degrees, as on the device
            best, bend = f / fn, fn
    if best is None:
        return None, None
    y = -a
    return np.vstack([np.cross(y, best), y, best]), float(np.degrees(np.arcsin(min(1.0, bend))))


# ---------------------------------------------------------------------------- evaluation
def device_model():
    hdr = open(os.path.join(ROOT, "fall_model_data.h")).read()

    def arr(name):
        return np.array([float(v.rstrip("f")) for v in
                         re.search(name + r"\[6\]\s*=\s*\{([^}]*)\}", hdr).group(1).split(",")], np.float32)
    thr = float(re.search(r"FALL_THRESHOLD\s+([\d.]+)f", hdr).group(1))
    consec = int(re.search(r"FALL_CONSEC\s+(\d+)", hdr).group(1))
    model = P.Int8Model(open(os.path.join(ROOT, "fall_model_int8.tflite"), "rb").read())
    return model, arr("FALL_MEAN"), arr("FALL_STD"), thr, consec


def clopper(k, n):
    if n == 0:
        return [float("nan")] * 2
    ci = binomtest(k, n).proportion_ci(method="exact")
    return [float(ci.low), float(ci.high)]


def summarise(meta, trig, boot):
    s = E.score(meta, trig, boot=boot)
    s["sensitivity_ci95"] = clopper(s["detected"], s["falls"])
    s["specificity_ci95"] = clopper(s["adl_recordings"] - s["adl_with_alarm"], s["adl_recordings"])
    det, lat, alarms, _ = E.outcomes(meta, trig)
    fall = np.array([m["is_fall"] for m in meta])
    elderly = np.array([m["subject"].split("-")[-1].startswith("SE") for m in meta])
    dur = np.array([m["dur_s"] for m in meta])
    groups = {}
    for g, sel in (("young", ~elderly), ("elderly", elderly)):
        adl = sel & ~fall
        k, h = int(alarms[adl].sum()), float(dur[adl].sum() / 3600)
        groups[g] = dict(adl_recordings=int(adl.sum()), adl_with_alarm=int((alarms[adl] > 0).sum()),
                         adl_hours=h, false_alarms=k, fa_per_h=k / h, fa_per_h_ci95=E.poisson_ci(k, h),
                         falls=int((sel & fall).sum()), detected=int(det[sel & fall].sum()))
    s["groups"] = groups
    vig = np.array([m["task"] in VIGOROUS for m in meta])
    s["activity_types"] = {}
    for g, sel in (("vigorous", vig), ("other", ~vig)):
        adl = sel & ~fall
        k, h = int(alarms[adl].sum()), float(dur[adl].sum() / 3600)
        s["activity_types"][g] = dict(adl_hours=h, false_alarms=k, fa_per_h=k / h, fa_per_h_ci95=E.poisson_ci(k, h))
    s["false_alarms_by_task"] = dict(sorted(Counter(m["task"] for m, a in zip(meta, alarms)
                                                    if not m["is_fall"] for _ in range(a)).items()))
    s["adl_hours_by_task"] = {t: float(sum(m["dur_s"] for m in meta if m["task"] == t) / 3600)
                              for t in sorted({m["task"] for m in meta if not m["is_fall"]})}
    s["missed_by_task"] = dict(sorted(Counter(m["task"] for m, d in zip(meta, det)
                                              if m["is_fall"] and not d).items()))
    return s, lat


def plot(S, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    labels = {"as_worn": "as worn", "calibrated": "calibrated", "tilted45": "45° off",
              "tilted45_cal": "45° off +\ncalibration"}
    fig, ax = plt.subplots(1, 2, figsize=(7.0, 2.5))
    x = np.arange(len(CONDITIONS))
    for j, (m, col, lab) in enumerate((("cnn", "#2a6fbb", "1D CNN (int8)"), ("thr", "#c8553d", "Impact and posture rule"))):
        sens = [100 * S[c][m]["sensitivity"] for c in CONDITIONS]
        fa = [S[c][m]["fa_per_h"] for c in CONDITIONS]
        ax[0].bar(x + (j - 0.5) * 0.38, sens, 0.36, color=col, label=lab)
        ax[1].bar(x + (j - 0.5) * 0.38, fa, 0.36, color=col, label=lab)
        for i, v in enumerate(fa):
            ax[1].text(x[i] + (j - 0.5) * 0.38, v, f"{v:.1f}", ha="center", va="bottom", fontsize=6.5)
    ax[0].set_ylim(80, 100.5)
    ax[0].set_ylabel("Falls detected (%)")
    ax[1].set_ylabel("False alarms per hour")
    for a in ax:
        a.set_xticks(x, [labels[c] for c in CONDITIONS], fontsize=7)
        a.spines[["top", "right"]].set_visible(False)
        a.tick_params(labelsize=7)
        a.yaxis.label.set_size(8)
    ax[0].legend(fontsize=7, frameon=False, loc="lower left")
    fig.tight_layout()
    fig.savefig(path, dpi=300)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True, help="SisFall_dataset folder (SA01 ... SE15)")
    ap.add_argument("--out", default=os.path.join(ROOT, "research", "results"))
    ap.add_argument("--boot", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=7)
    a = ap.parse_args()
    meta, xs, accs = load(a.data, os.path.join(a.out, "cache"))
    subjects = sorted({m["subject"] for m in meta})
    fall = np.array([m["is_fall"] for m in meta])
    print(f"[sisfall] {len(meta)} recordings, {len(subjects)} subjects, {fall.sum()} falls, "
          f"ADL {sum(m['dur_s'] for m in meta if not m['is_fall']) / 3600:.2f} h")

    model, mean, std, thr, consec = device_model()
    rng = np.random.default_rng(a.seed)
    tilt = {s: E.rand_rot(45, int(rng.integers(1 << 30))) for s in subjects}
    calib = {}
    for s in subjects:
        cal = [i for i, m in enumerate(meta) if m["subject"] == s and m["task"] == CAL_TASK]
        cal.sort(key=lambda i: meta[i]["rep"])
        R0 = R1 = None
        for i in cal:                         # first trial that yields a valid calibration
            R0, b0 = two_pose_rotation(accs[i]) if R0 is None else (R0, b0)
            R1, b1 = two_pose_rotation(accs[i] @ tilt[s].T) if R1 is None else (R1, b1)
        calib[s] = dict(as_worn=R0, tilted=R1, bend_deg=b0, bend_deg_tilted=b1)
    ok = [s for s in subjects if calib[s]["as_worn"] is not None and calib[s]["tilted"] is not None]
    print(f"[calibration] valid for {len(ok)}/{len(subjects)} subjects; residual angle from the "
          f"default mounting: " + ", ".join(f"{s} {np.degrees(np.arccos(np.clip((np.trace(calib[s]['as_worn']) - 1) / 2, -1, 1))):.0f}"
                                            for s in ok))

    def transform(cond, i):
        s, x = meta[i]["subject"], xs[i]
        if cond in ("tilted45", "tilted45_cal"):
            x = E.rotate(x, tilt[s])
        R = calib[s]["as_worn"] if cond == "calibrated" else calib[s]["tilted"] if cond == "tilted45_cal" else None
        return x if R is None else E.rotate(x, R)

    S, trig_all, lat_all = {}, {}, {}
    for cond in CONDITIONS:
        trig_cnn, trig_thr = [], []
        for i in range(len(meta)):
            x = transform(cond, i)
            W, t_end = E.stream(x, P.WIN)
            prob = model((W - mean) / std)
            trig_cnn.append(E.triggers(prob, t_end, thr, consec))
            trig_thr.append(E.thr_triggers(x, THR_UFT, THR_ANG))
        S[cond] = {}
        for m, tr in (("cnn", trig_cnn), ("thr", trig_thr)):
            S[cond][m], lat_all[(cond, m)] = summarise(meta, tr, a.boot)
            trig_all[(cond, m)] = tr
        S[cond]["mcnemar_cnn_vs_thr"] = E.mcnemar(E.correct(meta, trig_cnn), E.correct(meta, trig_thr))
        c, t = S[cond]["cnn"], S[cond]["thr"]
        print(f"[{cond:12s}] CNN {c['detected']}/{c['falls']} falls, {c['false_alarms']} FA in {c['adl_hours']:.2f} h "
              f"({c['fa_per_h']:.2f}/h; elderly {c['groups']['elderly']['fa_per_h']:.2f}/h), "
              f"latency {c['latency_s']['median']:.2f} s | rule {t['detected']}/{t['falls']}, {t['fa_per_h']:.2f}/h, "
              f"latency {t['latency_s']['median']:.2f} s | McNemar p={S[cond]['mcnemar_cnn_vs_thr']['p']:.2g}")
    cc = {cond: E.correct(meta, trig_all[(cond, "cnn")]) for cond in CONDITIONS}
    out = dict(
        protocol=dict(recordings=len(meta), subjects=len(subjects), young=sum(s.startswith("SA") for s in subjects),
                      elderly=sum(s.startswith("SE") for s in subjects), falls=int(fall.sum()),
                      adl_hours=float(sum(m["dur_s"] for m in meta if not m["is_fall"]) / 3600),
                      threshold=thr, consec=consec, rule=dict(impact_g=THR_UFT, posture_deg=THR_ANG),
                      impact="peak |a| at 200 Hz", calibration_task=CAL_TASK, seed=a.seed,
                      calibration_valid=len(ok),
                      calibration_bend_deg=dict(median=float(np.median([calib[s]["bend_deg"] for s in ok])),
                                                min=float(min(calib[s]["bend_deg"] for s in ok)))),
        axes=axis_check(a.data),
        conditions=S,
        mcnemar_cnn=dict(calibrated_vs_as_worn=E.mcnemar(cc["calibrated"], cc["as_worn"]),
                         tilted45_cal_vs_tilted45=E.mcnemar(cc["tilted45_cal"], cc["tilted45"]),
                         tilted45_cal_vs_as_worn=E.mcnemar(cc["tilted45_cal"], cc["as_worn"])))
    os.makedirs(a.out, exist_ok=True)
    json.dump(out, open(os.path.join(a.out, "sisfall.json"), "w"), indent=1, default=float)
    plot(S, os.path.join(a.out, "fig_sisfall.png"))
    print(json.dumps(out["mcnemar_cnn"], indent=1))
    for cond in CONDITIONS:
        print(cond, "CNN FA by task", S[cond]["cnn"]["false_alarms_by_task"], "missed", S[cond]["cnn"]["missed_by_task"])
        print(cond, "rule FA by task", S[cond]["thr"]["false_alarms_by_task"], "missed", S[cond]["thr"]["missed_by_task"])


if __name__ == "__main__":
    main()
