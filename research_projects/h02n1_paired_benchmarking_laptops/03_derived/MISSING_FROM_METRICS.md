# Numbers the manuscript may want that are NOT entries of metrics.json or metrics_replication.json

The tables and figures use only entries of the two result files. The evidence review (`06_reviews/review_evidence_round1.md`) names the numbers
below; none of them is an entry of either file, so no table or figure carries them and the worker has not copied them. To use one, the worker must
compute it with a committed script and label it "exploratory, done after seeing the numbers" (review section 5), or the producer must leave it out.

1. Seed sensitivity of the 97.5% lower bound (24 other seeds; review section 2, K2, and C3).
2. Randomisation-test probabilities (TD1) and the false-alarm check of the rule on shuffled data (TD2).
3. Interval for rho when whole sessions and triples are both resampled, and D under it (TD3).
4. rho SEQ/DUET and RMIT/DUET without `sha256_chain`, either series (TD4; limit 4, C8).
5. rho for the four main sessions without a user present (sessions 1, 2, 5, 6) and D against the replication (TD5, TD9); limit 2 and the review's section 3.1 item 4 need these.
6. The share of the SEQ and DUET error that comes from sessions 3 and 4 (review section 3.2, point 2). (The per-session user-present counts are now in `metrics_posthoc.json`, X1.)
7. Injected-pair diagnostics: DUET interval coverage of the true value per workload (TD7). (TD6 and TD8 are X4 and X3 in `metrics_posthoc.json`, printed in full in online appendix S5; where their values differ from the evidence review, the reviewer ruled in round 2 that the worker's definitions stand. TD10, the trimmed ratio, is replaced by X5, the medians: ratios in appendix S6, medians in appendix S7.)
8. (Done: the calendar span of each series is `metrics_posthoc.json`, X2; `hours_sessions_*` is machine time inside sessions, a different quantity.)
9. Load of other programs per session (the 132 to 175% of one core in the review) and the time of the last user input.
10. kappa, MAE and machine-state counts per replication block (the metrics hold rho and its two intervals per block only).
11. The instrument-check result (14 of 14 passed, folder name): a fact of `raw/ic_*`, not a metric.

Derived in the table script, not stored in either file (each is flagged in its table): exp(D) and the exp of the bounds of D (`tab_04`), the smallest of the
omit-one-session values and how many of them have a lower bound below 1.5 (`tab_03`), and percentage scaling of the smallest-detectable-slowdown entries (online appendix S2).
