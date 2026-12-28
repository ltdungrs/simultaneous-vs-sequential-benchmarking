# Rerunning the H02N1 analysis from the repository alone

For a reader who has only a checkout of this repository (no access to the measuring Mac). Everything below runs on a scratch copy and a
throwaway home folder; the repository, its raw data and the measuring Mac's own staging folders are never touched.

Status of each part (be strict about this):

- Part A, `compute_metrics.py`: TESTED BY THE REVIEWER, not by the worker. `06_reviews/review_evidence_round1.md` (N2) says it ran with an
  empty home folder and gave the committed `metrics.json` byte for byte. The worker did not repeat it.
- Part B, `compute_replication.py`: TESTED ON LINUX, three times, not by the worker (see Part B). The values agree with the committed ones except for the last
  digits of some floating-point numbers, so the files are not byte for byte equal. The third run includes the tables as corrected on 2026-12-28.
- Part C, tables and figures: TESTED BY THE WORKER (clean virtual environment from `requirements.txt` with `--require-hashes`; every table `.tex`
  and every figure `.pdf` and `.png` came out byte for byte equal to the committed one; the figures were also rerun twice in the same environment with identical bytes).
  That test was made before the layout fix of 2026-12-27; see the note at the end of Part C.

Python used for every committed result: 3.15.3 on macOS 15.7.7 (build 24G720). The reruns on other systems known to this guide are listed in Part B.

## Why the replication step wants the ledger copy (reading of the code, untested)

`compute_replication.py` refuses to run (exit 2) unless the replication series has stopped. `rep_session.py` (`rep_stop_reason`, lines 133 to 148) says the series
has stopped in either of two ways: the ledger shows 18 sessions started, or the clock is past Sunday 27 December 2026, 22:30 local time (`WINDOW_END_NS`, line 45).
On the measuring Mac the ledger lives in a folder `.h02n1_rep_staging` inside the home folder; the repository keeps a copy of it:
`02_experiments/replication/run_logs/ledger_final.jsonl`. The steps below put that copy where the program looks for it, inside a throwaway home folder
(the program reads `~` from the environment variable `HOME`). So:

- before 22:30 on 27 December 2026, a copy without the ledger is refused (the clock rule is not yet true and no ledger says 18);
- after that time the clock rule is true by itself, so forgetting the ledger copy gives no error. By the code no number comes from the ledger in the home folder (the program
  recomputes both series from the raw folders and reads the session list from the ledger copies inside every `raw_rep/sess_*` folder), so the output should be the same either way.
  Nobody has tested that, so do not rely on it: copy the ledger as the steps say.

The main series needs no ledger file (its stop rule is read from the ledger copies inside every `raw/sess_*` folder); a missing main staging folder is treated as empty.

## Common setup (scratch copy of the committed files)

Run from the repository root. `SCRATCH` must be a new folder outside the repository.

```
SCRATCH=<a new folder outside the repository>
T=research_projects/h02n1_paired_benchmarking_laptops
mkdir -p "$SCRATCH/tree" && git archive HEAD "$T" | tar -x -C "$SCRATCH/tree"
```

`git archive` only reads the repository. The copy holds the raw folders, the scripts, `metrics.json` and `metrics_replication.json`.

## Part A: compute_metrics.py (reviewer-tested)

```
mkdir -p "$SCRATCH/home_a"
rm "$SCRATCH/tree/$T/03_derived/metrics.json"
HOME="$SCRATCH/home_a" python3 -B "$SCRATCH/tree/$T/03_derived/compute_metrics.py"
cmp "$SCRATCH/tree/$T/03_derived/metrics.json" "$T/03_derived/metrics.json" && echo IDENTICAL
```

Expected: the program prints `COMPUTE OK: 268 metrics written to <scratch path>/metrics.json; outcome R-A (Mac label ADV)` (the path is the scratch one), about 15 seconds,
and `cmp` prints nothing before `IDENTICAL`. SHA-256 of the committed file: `e61526f81b7ba431846890546d23fd945567aaf93650e9d564f20e8cb1de72a9`.
Give no flag (`--raw`, `--out`, `--now-epoch-ns`, `--boot-b` are for the program's own tests only).

## Part B: compute_replication.py (tested on Linux, not by the worker)

Three reruns on Linux, each of the analysis as a whole and not of this part alone:

1. GitHub Actions run 52132909713 in the private repository `ltdungrs/simultaneous-vs-sequential-benchmarking`, commit `0cd8a93`, Python 3.15: checksums match;
   largest relative difference from the committed result files 2.5e-14 (main series), 3.43e-13 (replication), 0 (posthoc); tables identical.
   The log of this run is not stored in this repository, so these figures cannot be checked from a checkout of it.
2. The reviewer, manuscript round 3, from commit `5073f8c56`, WSL Ubuntu 24.04, Python 3.12.3: checksums match in 26 raw folders; 5 values of `metrics.json`,
   75 of `metrics_replication.json` and 0 of `metrics_posthoc.json` differ, largest relative difference 3.4e-13; the six table files identical.
   Script and output: `06_reviews/checks/manuscript_round3/` (`linux_rerun.sh`, `linux_rerun_stdout.txt`, `compare_results.py`, `compare_results_stdout.txt`).
3. GitHub Actions run 52192057625 in the same private repository, commit `0f19d0a`, Ubuntu 26.04.1, Python 3.15.3: checksums match; 5 values of `metrics.json`,
   75 of `metrics_replication.json` and 0 of `metrics_posthoc.json` differ, largest relative difference 3.43e-13; the table files identical.
   The log of this run is not stored in the released repository, so these figures cannot be checked from a checkout of it.

**Runs 1 and 2 tested the tables as they were before 2026-12-28**, when the Bootstrap row of Table 1 was corrected (`tables/build_tables.py`,
`tab_01_design_machine.tex`, `tables_sources.json`). Run 3 tested the corrected table script; it did not redraw the figures.
The folder `06_reviews/`, where this guide places the reviewer's files, is not part of the released repository.

The shell lines below have not been run by the worker as written. The reviewer's `linux_rerun.sh` takes the same steps (throwaway home, ledger copy, remove,
run) on its own copy of the project folder. On a system other than the measuring Mac, expect `cmp` to report a difference for `metrics.json` and
`metrics_replication.json`; then compare value by value:
`python3 compare_metrics.py <committed file> <recomputed file>` (the script at the root of the released repository).

Needs Part A's `metrics.json` in the scratch copy (it is, because the copy holds the committed one; if you ran Part A, the file is the one Part A wrote).

```
mkdir -p "$SCRATCH/home_b/.h02n1_rep_staging"
cp "$T/02_experiments/replication/run_logs/ledger_final.jsonl" "$SCRATCH/home_b/.h02n1_rep_staging/ledger.jsonl"
rm "$SCRATCH/tree/$T/03_derived/metrics_replication.json"
HOME="$SCRATCH/home_b" python3 -B "$SCRATCH/tree/$T/02_experiments/replication/compute_replication.py"
cmp "$SCRATCH/tree/$T/03_derived/metrics_replication.json" "$T/03_derived/metrics_replication.json" && echo IDENTICAL
```

Expected: `REPLICATION OK: 558 metrics written to <scratch path>/metrics_replication.json; outcome LỆCH`, about one minute, then `IDENTICAL`.
SHA-256 of the committed file: `3541193e202f484239096fe72e16fa0fe8c09f2d2c33aa7820303ed20995f27c`.

If it prints `REPLICATION REFUSED: ...`, read the reason and stop; do not edit a script. Reasons the program can give and what they mean:
a refused measurement lock (a measurement running: not possible on a scratch copy), `metrics.json does not exist` (do Part A or keep the committed file),
`the replication series has not stopped` (the ledger copy did not land in `.h02n1_rep_staging/ledger.jsonl` of the throwaway home: check the `cp` and that `HOME` was set for the command),
`session(s) ... have a STARTED line or a staging folder but no folder under raw_rep/` (the scratch copy is incomplete), a script-hash mismatch (the checkout differs from the committed scripts).
If it prints `already present with identical content; nothing written`, you did not remove the file first.

Do not point `HOME` at your real home folder, and never run these programs inside the repository itself: they refuse to overwrite a result file with other content,
but a first run in the repository would write the file.

## Part C: tables and figures (tested by the worker)

```
python3 -B "$T/03_derived/tables/build_tables.py" --out "$SCRATCH/tables"
python3 -m venv "$SCRATCH/venv"
"$SCRATCH/venv/bin/pip" install --only-binary=:all: --require-hashes -r "$T/03_derived/requirements.txt"
"$SCRATCH/venv/bin/python" -B "$T/03_derived/figures/generate_figures.py" --out "$SCRATCH/figures"
for f in "$SCRATCH"/tables/*.tex "$SCRATCH"/figures/fig_0*; do cmp "$f" "$T/03_derived/$(basename "$(dirname "$f")")/$(basename "$f")" || echo DIFFERENT "$f"; done
```

Expected: `TABLES OK: 5 body tables and 7 appendix tables, ... none missing`, `FIGURES OK: 6 files; points read: main 60, replication 180 A/A comparisons; ...`, and no `DIFFERENT` line.
`requirements.txt` hashes are those of the macOS arm64 wheels for Python 3.15; another platform needs its own wheel hashes (the installed versions are pinned).
`build_tables.py` needs no package. Both scripts read the committed `metrics*.json` and the raw folders; they refuse (exit 2) when an id is missing or a plotted number
disagrees with the result file.

Note on the layout fix of 2026-12-27 (table widths and figure 2; no number changed). `fig_02_rho_intervals.pdf` and `.png` were redrawn on Windows 11 with
Python 3.11.9 and matplotlib 3.10.8 (`generate_figures.py --only fig_02`); figures 1 and 3 are still the macOS files drawn with matplotlib 3.11.2
(`graphics_program_by_figure` in `figures/figures_manifest.json`). A rerun with `requirements.txt` will therefore report the two files of figure 2 as
`DIFFERENT`, and its manifest names 3.11.2 for all three figures. The macOS rerun has not been made since the fix.

## Part D: compute_posthoc.py (tested by the worker)

`metrics_posthoc.json` holds numbers computed after the results were seen (per-session user-present counts and calendar spans, X1 and X2; X3 and X4; medians of the absolute error, X5 and X5b; the comparison of the two series by medians, X5c; every entry enters a table in the online appendix, tables S4 to S7, except the X5 control bounds, the counts of the omit-one runs and the empty groups; for the 72 values of the omit-one runs of analysis S4 "enters" means that they are read to print the smallest ratio, the smallest lower bound and a count. The table script checks this before it writes anything and prints how many are printed as such).
It reads the raw folders, and for the X5 control only the two locked result files (`metrics.json`, `metrics_replication.json`; nothing from them is stored); it needs no home-folder file:

```
HOME="$SCRATCH/home_a" python3 -B "$T/03_derived/compute_posthoc.py" --out "$SCRATCH/metrics_posthoc.json"
cmp "$SCRATCH/metrics_posthoc.json" "$T/03_derived/metrics_posthoc.json" && echo IDENTICAL
```

Expected: 2 lines `X5 control ... EQUAL` and 29 lines `X5b control ... EQUAL`, 2 lines `X5c control ... EQUAL`, then `POSTHOC OK: 412 entries written to ...`, about 65 seconds, `IDENTICAL` (the worker ran exactly this with an empty home folder and got identical bytes).

## What a successful rerun does not show

It shows that the committed result files follow from the committed raw data and committed programs. It does not show that the raw data are what the Mac measured:
for that see the SHA-256 manifests in every raw folder and the reviewer's file `06_reviews/review_evidence_round1.md`.
