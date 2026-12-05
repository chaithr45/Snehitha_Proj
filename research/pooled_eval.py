#!/usr/bin/env python3
"""
Does the SisFall false-alarm rate come from the model or from what it was trained on?

The same network, augmentation, early stopping, threshold choice and device decision rule as
the KFall experiments (experiments.py), trained on KFall and SisFall together: 5-fold
cross-validation grouped by subject over all 70 subjects (32 KFall, 38 SisFall; the
datasets' subject codes are kept apart). Inside each fold 1/8 of the training subjects (at
least two) are held out for early stopping and the threshold. Every recording of both
datasets is tested exactly once by a model that never saw its subject.

KFall falls are scored against the labelled impact, SisFall falls against the peak of |a|
(as in sisfall_eval.py).

    python research/pooled_eval.py --kfall path/to/kfall --sisfall path/to/SisFall_dataset

Writes research/results/pooled.json. Per-fold predictions are cached in
research/results/cache/ (dataset-derived: never commit).
"""
import argparse
import json
import os
import sys
import time

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import phase1_pipeline as P  # noqa: E402
import experiments as E  # noqa: E402
import sisfall_eval as SF  # noqa: E402

K = 5


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kfall", help="KFall folder (only needed if phase1_outputs/kfall_cache.npz does not exist)")
    ap.add_argument("--kfall-cache", default=os.path.join(ROOT, "phase1_outputs"))
    ap.add_argument("--sisfall", required=True)
    ap.add_argument("--out", default=os.path.join(ROOT, "research", "results"))
    ap.add_argument("--epochs", type=int, default=40)
    ap.add_argument("--boot", type=int, default=2000)
    a = ap.parse_args()
    cache = os.path.join(a.out, "cache")
    os.makedirs(cache, exist_ok=True)
    os.makedirs(a.kfall_cache, exist_ok=True)

    kt, kd = P.load_dataset(a.kfall, a.kfall_cache, "kfall")
    smeta, sx, _ = SF.load(a.sisfall, cache)
    trials, data, recs = [], [], []
    for t, x in zip(kt, kd):
        trials.append(dict(subject="K-" + t["subject"], is_fall=bool(t["is_fall"]), impact=t["impact"]))
        recs.append(dict(subject="K-" + t["subject"], task=t["activity"], is_fall=bool(t["is_fall"]),
                         impact_s=(t["impact"] / P.FS if t["impact"] is not None else None),
                         dur_s=len(x) / P.FS, dataset="kfall"))
        data.append(x)
    for m, x in zip(smeta, sx):
        trials.append(dict(subject="S-" + m["subject"], is_fall=m["is_fall"],
                           impact=int(round(m["impact_s"] * P.FS)) if m["is_fall"] else None))
        recs.append(dict(m, subject="S-" + m["subject"], dataset="sisfall"))
        data.append(x)
    ds = np.array([r["dataset"] for r in recs])
    print(f"[pooled] {len(recs)} recordings ({(ds == 'kfall').sum()} KFall, {(ds == 'sisfall').sum()} SisFall), "
          f"{len({r['subject'] for r in recs})} subjects", flush=True)

    folds = E.make_folds(trials)
    trig = [None] * len(recs)
    info = []
    for f, (fit_i, val_i, te_i) in enumerate(folds):
        path = os.path.join(cache, f"pooled_f{f}.npz")
        if not os.path.exists(path):
            t0 = time.time()
            T = lambda I: [trials[i] for i in I]  # noqa: E731
            D = lambda I: [data[i] for i in I]    # noqa: E731
            Xtr, ytr = E.windows(T(fit_i), D(fit_i), P.WIN, train=True)
            Xva, yva = E.windows(T(val_i), D(val_i), P.WIN, train=False)
            model, predict = E.fit_cnn(Xtr, ytr, Xva, yva, P.WIN, E.ALL, True, P.SEED + f, a.epochs)
            thr = P.pick_threshold(yva, predict(Xva))
            Ws, te = [], []
            for i in te_i:
                W, t_end = E.stream(data[i], P.WIN)
                Ws.append(W); te.append(t_end)
            p = predict(np.concatenate(Ws))
            cut = np.cumsum([len(w) for w in Ws])[:-1]
            fi = dict(threshold=thr, epochs_run=model.epochs_run, train_windows=int(len(Xtr)),
                      test_subjects=sorted({trials[i]["subject"] for i in te_i}), seconds=time.time() - t0)
            np.savez(path, prob=np.array(np.split(p, cut), dtype=object), tend=np.array(te, dtype=object),
                     test_idx=np.array(te_i), info=np.array(json.dumps(fi)))
            print(f"  fold {f}: {fi['threshold']=} {fi['epochs_run']=} {fi['seconds']:.0f}s", flush=True)
        z = np.load(path, allow_pickle=True)
        fi = json.loads(str(z["info"]))
        info.append(fi)
        for j, i in enumerate(z["test_idx"]):
            trig[i] = E.triggers(z["prob"][j], z["tend"][j], fi["threshold"])

    out = dict(protocol=dict(folds=K, subjects=len({r["subject"] for r in recs}), recordings=len(recs)),
               fold_info=info)
    for name in ("kfall", "sisfall"):
        idx = np.flatnonzero(ds == name)
        R, Tg = [recs[i] for i in idx], [trig[i] for i in idx]
        if name == "kfall":
            out[name] = E.score(R, Tg, boot=a.boot)
        else:
            out[name], _ = SF.summarise(R, Tg, a.boot)
        s = out[name]
        print(f"[{name}] {s['detected']}/{s['falls']} falls ({100 * s['sensitivity']:.2f} %), {s['false_alarms']} FA in "
              f"{s['adl_hours']:.2f} h = {s['fa_per_h']:.2f}/h {s['fa_per_h_ci95']}, latency "
              f"{s['latency_s']['median']:.2f}/{s['latency_s']['p95']:.2f} s", flush=True)
    sg = out["sisfall"]["groups"]
    print("[sisfall] young", sg["young"]["fa_per_h"], "elderly", sg["elderly"]["fa_per_h"],
          "FA by task", out["sisfall"]["false_alarms_by_task"], "missed", out["sisfall"]["missed_by_task"])
    json.dump(out, open(os.path.join(a.out, "pooled.json"), "w"), indent=1, default=float)


if __name__ == "__main__":
    main()
