# Simultaneous versus sequential runs for comparing program execution times

Measurement code, raw data and analysis for the manuscript *Simultaneous Versus Sequential Runs for Comparing Program Execution
Times: Measured Errors on One Machine in Two Series* by Dung Le Trung, Dat Lam Quoc, Truong Nguyen Xuan, Quang Le Nhut Thanh,
Trung Lam Van and Loi Truong Nguyen Thang.

Five small Python workloads were compared with themselves on one Apple M3 Pro Mac, so the true difference is zero and every reported
difference is error. Three layouts were used:

- **SEQ**: all runs of one version, then all runs of the other
- **RMIT**: runs of both versions in random order
- **DUET**: one run of each version started at the same moment

| Mean absolute error, SEQ divided by DUET | Ratio | 97.5% interval |
|---|---|---|
| Main series (6 sessions, 60 self-comparisons) | 4.69 | 2.86 to 7.74 |
| Replication (18 sessions, 180 self-comparisons) | 1.99 | 1.50 to 2.62 |

By the median error the gain is smaller, and it is not seen throughout the replication. The results hold for one machine; they say
nothing about other computers.

## Contents

Everything is under `research_projects/h02n1_paired_benchmarking_laptops/`, the path that the scripts and logs refer to.

| Folder | What it holds |
|---|---|
| `02_experiments/protocol_lock.md` | The protocol, fixed before the first counted session (in Vietnamese) |
| `02_experiments/protocol_addendum_replication.md` | Dated addendum for the replication (in Vietnamese) |
| `02_experiments/decision_rules_english.md` | English translation of the decision rules in the two files above; the Vietnamese files are the authority |
| `02_experiments/scripts/`, `replication/` | Measurement programs and their tests |
| `02_experiments/raw/`, `raw_rep/` | Raw timings, schedules and session ledgers, each folder with SHA-256 checksums |
| `03_derived/` | Analysis programs, result files, tables and figures |
| `03_derived/RERUN_GUIDE.md` | Step-by-step instructions to recompute everything |

## Recomputing the results

The workflow `.github/workflows/reproduce.yml` checks the checksums of the raw data, recomputes the three result files on Linux with
Python 3.15 and rebuilds the tables. It needs no package. The committed files were made on macOS with Python 3.15.3; elsewhere the
last digits of some numbers can differ, so `compare_metrics.py` compares numbers with a relative tolerance of 1e-9. The analysis of
the replication needs macOS or Linux. The workflow does not redraw the figures.

Do not run the measurement programs just to check the results: they start new timing sessions.

## Notes

- A login name and a home path were replaced by `<HOME>` in two log files; see `REDACTION_REPORT.json`. Raw data are unchanged.
- Private chat messages quoted in four protocol files were replaced by `[message removed]`. The protocol and its addendum are otherwise
  unchanged, but their checksums differ from the originals; the same report gives both values.
- Some documents and scripts mention files that are not in this repository, such as internal reviews and the manuscript.
  `04_verify_raw.py`, `03_derived/measure_floats.py` and some checks in `protocol_evidence/` depend on them and cannot be run from here.

## Licence

Code: MIT, see [LICENSE](LICENSE). Data, documents, tables and figures: CC BY 4.0, see [LICENSE-DATA.md](LICENSE-DATA.md).
