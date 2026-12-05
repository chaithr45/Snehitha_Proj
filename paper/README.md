# Paper

`main.tex` (IEEE conference format, A4), `refs.bib` (bibliographic data retrieved from
Crossref and arXiv by DOI / arXiv ID) and `main.pdf` (6 pages).

Build: `make` (pdflatex + bibtex).

## Where the numbers come from

| Part of the paper | Source |
|---|---|
| Table I, Fig. 4, Fig. 5 (KFall) | `research/results/summary.json`, from `python research/experiments.py --cache phase1_outputs` |
| Table II and the SisFall section | `research/results/sisfall.json`, from `python research/sisfall_eval.py --data path/to/SisFall_dataset` |
| "Training on both datasets" | `research/results/pooled.json`, from `python research/pooled_eval.py --kfall path/to/kfall --sisfall path/to/SisFall_dataset` |
| Firmware size and RAM | CI job *Build esp32* (`idf.py size`) |
| Tensor arena, bit-exact self-test, end-to-end scenario | CI emulator jobs |
| C/Python parity on 957 recordings | `firmware/test/host`, run on the KFall test subjects (see `firmware/README.md`) |

## Before submitting

1. Fill in the values shown in red: author names, department, university, city, email,
   and the funding line in the acknowledgment. Add your supervisor as a co-author.
2. For a double-blind venue, remove the names and the repository URL (Data and Code
   Availability) and write "anonymised for review" instead.
3. Check the conference's page limit (the paper is 6 pages on A4 including references)
   and whether it wants A4 or US letter (`a4paper` in the first line).
4. If the conference publishes in IEEE Xplore, run the PDF through IEEE PDF eXpress with
   the conference ID they give you.
5. The repository is public: make sure no KFall files are downloadable from it (no
   commits and no release assets), because KFall may not be redistributed.

## Writing conventions

The text uses no dashes as punctuation and no hyphenated compounds; hyphens appear only
in product names (ESP32-S3, Wi-Fi, ESP-IDF) and in the titles of cited papers.

## What would make it stronger

Measurements on a worn device: inference time (printed at boot as
`MODEL BENCHMARK: x.xxx ms per inference`), battery life, and false alarms over a full
shift. See *Discussion and Limitations*.
