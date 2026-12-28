# Analysis choices fixed before any data (compute_metrics.py)

Revised 2026-12-24 (code read round 2, items D1 to D5 and the two text/code mismatches of choices 1 and 8). Still before any data.

Dated 2026-12-24, written by research-worker. FIXED BEFORE ANY DATA: at the time of writing, raw/ holds no measurement and no
instrument-check run has taken place. This file and 03_derived/compute_metrics.py are committed before the first
03_session.py run. A change after the first counted session is a dated addendum that the reviewer must approve.

Scope. protocol_lock.md (frozen at 8757fb1f9) defines the outcomes, labels, thresholds and the main interval rule. It leaves a few
choices open. For each, this file records the choice and the reason. The rule used everywhere: take the option the protocol's own
simulation used (protocol_evidence/pl_size_sim.py) or, where the simulation says nothing, the most conventional option.

## The choices the code review listed as open

1. Order of sessions and triples fed to the bootstrap. Sessions in ascending session number k; inside a session, triples in the
   order of the lines of triples.jsonl (the order in which they ran). Only valid A/A triples enter the primary set. Reason: this is
   the order of the simulation (sessions in sequence, triples inside a session), and it is the only order that exists on disk without
   a further choice. The one exception is S6, which pools two kinds of triple: inside a session
   its A/A triples come first and its injected triples after them, each group in the order of triples.jsonl. The random stream is h02n1_lib.SplitMix64 with seed 20261224. In a session with n_h >= 2 triples the code draws
   n_h - 1 times with randbelow(n_h); a session with fewer than 2 triples is kept whole. All columns of one pass share the same draws
   ("the same triples drawn" for rho SEQ/DUET, rho RMIT/DUET, rho SEQ/RMIT, S1, S5 and kappa). At run time the code checks that the
   replicates for rho SEQ/DUET equal h02n1_lib.bootstrap_ln_rho on the same groups and refuses to write anything if they differ.

2. Percentile rule. Linear interpolation between order statistics, h02n1_lib.pct. Reason: it is the rule of pl_size_sim.py, on which
   the stated error rates (0.0308 to 0.0387) were simulated.

3. Rank correlation. Spearman: the Pearson correlation of average ranks (ties share the mean position). Reason: it is the usual
   rank correlation, needs no distribution, and handles ties. It is reported as a coefficient and the number of observations, with no
   interval, as the protocol says. One cpu_frac per comparison: the mean of cpu_ns / wall_ns over the trials of that comparison
   (SEQ and RMIT: its 20 trials; DUET: the 20 trials of the 10 pairs used). The pairs of the correlation are (|e| of the comparison,
   1 - cpu_frac of the comparison), over the valid A/A triples, one correlation per layout. "By position in the DUET pair": the side
   that received GO first, and the side that received GO second (compared by parent_go_ns), each as the mean 1 - cpu_frac over the pairs
   used, correlated with |e_DUET|. A correlation with fewer than 3 observations or a constant column is None.

4. Quartile rule. The same linear interpolation (it equals the default quartile rule of common software). Median, first and third
   quartile are reported as three entries.

5. Intervals of S1, S2, S3, S4 and S6. The same as the other secondary ratios: nominal 95% percentile interval (percentiles 2.5 and 97.5
   of the bootstrap replicates), B = 10000, seed 20261224, the n_h - 1 rule, on the set of triples that analysis uses. They are
   written as descriptive (the _d95_ entries): their coverage was not simulated. S3 and S4 also get the 97.5% and 94% intervals and a
   label (s3_label, s4_label_without_session_NN), because the protocol reads S3 and S4 as checks on the label.

## The analyses, as implemented

6. Error. e = theta_hat - truth on the log scale. Truth is 0 for an A/A triple and ln(21/20) = ln 1.05 for an injected triple (the
   code sets N_B = N_A / 20 * 21, so the true ratio is exactly 21/20). MAE and RMSE divide by n (ddof 0, the truth is known).

7. Main DUET analysis. The first 10 pair attempts, in attempt order, whose two trials both finished and whose start skew was at most
   40 ms (skew_ok). A valid triple has at least 10 such pairs. S2 takes the first 10 attempts (attempt numbers 0 to 9), whatever
   their skew, and needs all 10 pairs to have finished.

8. S2 sample. All A/A triples that are valid, plus A/A triples voided by V3 alone (every reason starts with V3), provided SEQ is
   complete (20 trials), RMIT is complete (20 trials) and the first 10 DUET attempts finished; the program checks all three. This follows P:445 ("S2 phân tích lại
   không lọc") and the reviewer's ruling that triples voided by V3 belong to S2. Triples voided by V1, V2, V4, V5 or V7 are never used.
   The counts s2_n_aa and s2_n_v3_voided are reported.

9. S1. RMIT estimated pairwise inside the blocks (the DUET estimator applied to block j: A_j against B_j). Entries: ratio of
   MAE_RMIT(paired) to MAE_DUET and of MAE_SEQ to MAE_RMIT(paired).

10. S5. The ratio RMSE_SEQ / RMSE_DUET, same draws; ln of the ratio is half the log of the ratio of sums of squares.

11. S6. A/A and injected triples pooled: sum of |e_SEQ| over sum of |e_DUET| over all valid A/A and injected triples, each against its
    own truth.

12. kappa. kappa = sum of s2_d over sum of (s2_x + s2_y), ddof 1 in each variance over the 10 trials or pairs of the comparison, over
    the valid A/A triples, for DUET (the 10 pairs used) and for RMIT (the 10 blocks, paired within a block). The interval is a
    percentile interval of the replicates on the kappa scale, not on ln kappa, because kappa can be 0. Label: "triệt" when the upper end
    is below 1, "giành nhau" when the lower end is above 1, else "không thấy bằng chứng triệt". Descriptive only.

13. False alarms, coverage, detection. For each layout: false-alarm rate = valid A/A comparisons whose 95% t interval excludes 0
    over valid A/A comparisons; coverage = valid comparisons (A/A and injected) whose 95% interval contains its truth over all of
    them; detection = injected comparisons whose interval has a lower end above 0 over injected comparisons. Wilson 95% intervals
    (z = 1.959964). The interval of one comparison is the 95% t interval of the protocol (SEQ, RMIT: Welch-Satterthwaite df; DUET: df 9).

14. Smallest slowdown seen. For every valid comparison (A/A and injected) in a layout: exp(t(0.975, df) * SE) - 1; median and quartiles.
    Wall-clock time of a comparison: seconds from the earliest parent_launch to the latest parent_done among the trials of that layout
    of the triple (DUET: all pair attempts, replaced pairs included), converted by h02n1_lib.ns_to_s; median and quartiles.

15. Bias of the injected pair. Mean error over the valid injected comparisons per layout, t interval with ddof 1 and df n - 1, overall
    and per workload (per workload only when there are at least 2 comparisons).

16. Usage labels. Per triple, from its four diag.jsonl readings with NA read as missing, by h02n1_lib.label_usage (a missing number that
    could still change the label gives KHÔNG RÕ). Rho by label is reported only for a label with at least 12 valid A/A triples; with
    fewer, the entry is None and only the count is given (P:164). Rho by workload has no minimum and is reported with its n, as exploratory.

17. Which data are used. Only sess_ folders, only sessions whose status is not INTEGRITY-VOID (those are not read at all). PARTIAL
    sessions are used through their valid triples. A triple that has a line in triples.jsonl with valid = true must have complete data in
    trials.jsonl or the run is refused. Lines cut by an interruption are dropped and counted. Instrument-check (ic_) and state_ folders are
    never read into a result, except that three failed ic_ folders with no session make the Mac "excluded" (outcome R-D).

18. Machines. Mac entries carry the suffix _mac; Y545 entries, if the optional extension produced sessions, carry _y545 and are marked
    exploratory = true. outcome_study comes from the label of the Mac alone. If the Mac has no session and is not excluded, the run is
    refused. A Y545 label uses the same rule but is outside the family of the main test.

19. State flag. S3 drops sessions with state_changed equal to 1. A session whose flag is None (session.json rebuilt by recovery) is not dropped.

20. Hours. The sum over sessions of end_epoch_ns - start_epoch_ns (STARTED line to last checkpoint), in hours.

## Counts that the protocol asks to be read with the main result (D3)

21. Skewed pairs. n_duet_skewed_pairs counts, from trials.jsonl, every DUET pair attempt of every triple that has a line in
    triples.jsonl (valid or not, including triples voided by V3 and every attempt after the tenth) whose two trials finished and which
    started more than 40 ms apart. n_duet_skewed_pairs_usage_<label> splits the same count by the usage label of the triple; the four labels
    add up to the machine total. n_duet_replaced_pairs_* (the pairs among the first 10 attempts that the main analysis replaced, valid
    triples only) stays as it was.

22. Session states. n_sessions_complete, n_sessions_partial (and by reason), n_sessions_integrity_void and n_sessions_started count session
    folders; the names and reasons of the INTEGRITY-VOID ones are in the field "sessions" of n_sessions_integrity_void. REFUSED is the
    fourth state and has no folder: n_refused_method and n_refused_precondition count the REFUSED lines found in the ledger copies inside
    the session folders, each line once (the copies are cumulative). A refusal after the last session is in no copy and is not counted.

23. State classes (Y545). The id of a state-class entry is state_class_<the class text with every run of other characters turned into
    one underscore>_<machine>; the id is never cut short. If two different class texts would give the same id, 8 hex of the SHA-256 of the
    class text are appended to the later one. The text itself is in the entry's state_class field.

## What makes the program refuse (exit code 2, nothing written)

- the seven scripts do not match SCRIPTS_SHA256.txt;
- the lock file of a measurement is held by a living process (P:154-155: no analysis during a session);
- a session number has a STARTED line (in a ledger copy inside a session folder, or in the machine's own ledger) or a staging folder, but
  no folder under raw/: it is running, interrupted and not yet packaged, or lost; the message names it (04_verify_raw.py --recover packages
  an interrupted one, a lost folder is restored from git);
- an instrument-check or state folder under raw/ fails h02n1_lib.verify_folder (the protocol is silent on it);
- a machine with sessions has not met the stop rule of P:599-600: 6 COMPLETE sessions, or 8 sessions started, or more than 21 days since
  its first session; or the Mac has no session and is not excluded (3 counted instrument checks, none passed). A technical stop (two
  sessions under 8 valid triples, or three REFUSED (method) in a row) is not a stop: the one fix and the measuring after it are still
  open, and the analysis waits for the 21 days at the latest;
- metrics.json already exists with different content. A rerun on the same data writes nothing and reports identical content.

What it does NOT refuse for: a session folder that fails verification (changed hash, CR byte, missing file, wrong schema, a cut line
inside a file). That session is INTEGRITY-VOID (P:450, P:585): none of its triples is read, it still counts as a started session and
not as COMPLETE, and the "sessions" field of n_sessions_integrity_void_<machine> lists its name and the reason.

The output contains no clock reading, and the "stop" text of a machine depends only on the data (the reason is picked in the order
6 COMPLETE, 8 started, 21 days, excluded, so it does not change with the day of the run). The same raw data give the same bytes on any
day and on any host: every number comes from the folders under raw/. The machine's own ledger and the lock file are read only to decide
whether to refuse. The clock is read only to compare with the 21 days.
