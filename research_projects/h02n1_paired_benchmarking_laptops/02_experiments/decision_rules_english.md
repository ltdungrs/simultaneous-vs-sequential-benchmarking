# Decision rules of the study in English

This is a translation, made for readers of the article after the study was finished. **The Vietnamese locked files are the authority.** Where this text and those files
differ, the Vietnamese files count.

| Locked file | Subject | SHA-256 when locked |
|---|---|---|
| `protocol_lock.md` | main series, dated 2026-12-24 | `049cf337f6106cc211580a641cf9e4b5cec3683caaaccb6934181f345c5bda7b` |
| `protocol_addendum_replication.md` | replication, dated 2026-12-25 | `6a615fe6d0f65e3b1588041ad57ef15f62f744c389a6f76361412711899a0f1f` |

- In the released copies of these files chat messages were removed, so their checksums there are different.
- The translation was made by an AI system (Claude Opus 5.6, Anthropic) on 2026-12-28. No author has checked it word by word.
- It covers research questions, hypotheses, thresholds, exclusion rules, stopping rules and the rules of the two series. It leaves out how the scripts are built, the power
  tables, the file layout and the commands. It holds no results and adds no rule. Sections of the locked files are given in brackets.
- The protocol was not registered publicly.

## 1. Terms [protocol 0.1]

| Term | Meaning |
|---|---|
| Versions A and B | the two sides compared. In an A/A comparison they are identical. In an injected comparison side B runs 1.05 times as many iterations as side A |
| Run (trial) | one new Python process: warm-up, then N timed iterations. It gives one time T in nanoseconds |
| Comparison | 10 runs of A and 10 runs of B in one layout; it gives one estimate of the ratio B/A and one confidence interval |
| SEQ | ten runs of one side, then ten runs of the other |
| RMIT | ten blocks, each with one run of A and one of B in random order |
| DUET | ten pairs, each with one run of A and one of B started at the same time |
| Triple | the same comparison made in all three layouts, one after the other, in random order; the unit of analysis |
| Session | 15 triples on one machine, about 40 minutes: for each of the five workloads two A/A triples and one injected triple |
| Error e | the estimate minus the true answer, on the natural log scale; for A/A the true answer is 0 |
| Instrument check | a short trial run that never counts as a result and shows that the measurement works |

## 2. Research questions and hypotheses [protocol P1]

- **RQ1.** On a laptop left in the state in which its owner uses it, how large is the error of an A/A comparison under SEQ, RMIT and DUET; does DUET err less than SEQ; and if so,
  does the reduction reach a factor of 1.5?
- **RQ2.** Within a DUET pair, does noise hit both sides equally, (a) on a hybrid processor whose cores cannot be pinned (Mac M3 Pro, main path) and (b) on two pinned cores under
  the background services of Windows (a second laptop, only if that optional extension is run)?
- **Main estimate**, for each machine: rho = MAE_SEQ / MAE_DUET, where MAE_L is the mean of |e| over the n valid A/A triples of the machine in layout L. The divisor is n, because the
  true answer is known. rho > 1 means that SEQ errs more than DUET.
- **H0:** rho = 1. **H1:** rho is not 1 (two-sided).
- **The family of confirmatory tests holds exactly one test: rho of the Mac.** This does not depend on whether the second machine is run. A rho of the second machine would be
  labelled by the same rules, outside the family, as exploratory.
- **Smallest effect of practical interest:** a factor of 1.5. The study was sized for this value, not for an expected effect; no estimate of the effect existed for this machine.
- An ADV outcome (section 4) supports only "DUET errs less than SEQ on this machine". "Less by a factor of at least 1.5" may be written only if the lower bound of the interval in
  section 4 is 1.5 or more.

## 3. Estimates in one comparison [protocol P1]

R = 10; x_i = ln T_A,i; y_i = ln T_B,i; all variances with divisor R - 1.

- SEQ and RMIT: estimate = mean(y) - mean(x); SE = sqrt(s_x^2/R + s_y^2/R); Welch-Satterthwaite degrees of freedom; 95% t interval.
- DUET: d_j = y_j - x_j; estimate = mean(d); SE = s_d / sqrt(R); 9 degrees of freedom; 95% t interval.

## 4. Interval of rho and labels [protocol P1]

- **Bootstrap.** In each repetition, for each session h with n_h valid A/A triples, draw n_h - 1 triples with replacement (the same triples for both layouts), put the sessions together
  and compute rho*. 10,000 repetitions, seed 20261224, percentile interval of ln rho*. Triples of a session with n_h < 2 are kept as they are.
- **Two levels.** For ADV and REV: two-sided, nominal 97.5% (percentiles 1.25 and 98.75). For EQ: two-sided, nominal 94% (percentiles 3 and 97).
- **Error rates, by simulation for one machine:** the published level is at most 0.05. A difference is reported although rho is 1 with probability 0.0308 to 0.0387 over eight
  situations; EQ is reported although rho is 1.5 with probability 0.0222 to 0.0330. This holds for the simulated distributions (normal and heavy-tailed errors, layouts independent of
  each other). A text must say "nominal 97.5%, calibrated by simulation", not "alpha = 0.05 exactly".

The label of a machine is the first of these that applies:

| Label | Condition |
|---|---|
| TOO FEW DATA | fewer than 48 valid A/A triples when the machine has stopped, also if it was dropped on the way |
| EQ, "equal within a factor of 1.5" | the 94% interval of rho lies entirely inside (1/1.5, 1.5) |
| ADV, "simultaneous pairs err less" | not EQ, and the lower bound of the 97.5% interval is above 1 |
| REV, "simultaneous pairs err more" | not EQ, and the upper bound of the 97.5% interval is below 1 |
| INC, "inconclusive" | all other cases |

The label of the Mac alone decides the outcome of the study:

| Outcome | Condition | What the paper is |
|---|---|---|
| R-A | ADV | on one Apple M3 Pro in daily use, simultaneous pairs give a smaller A/A error than consecutive blocks; with size, interval, kappa and the number of triples by machine state |
| R-B | REV | on this machine, whose hybrid cores cannot be pinned, the assumption that noise hits both sides equally does not hold; with kappa |
| R-C | EQ | a confirmation on one machine: consecutive blocks are not worse by a factor of 1.5; to be written only if the locked journal still fits |
| R-D | INC or TOO FEW DATA, or the Mac dropped before any counted session | nothing firm enough; the advice fixed in advance is to stop and to write no paper |

One machine supports a statement about this machine, this operating system, these five workloads and the days measured. It does not support statements on "laptops", on Windows or on Intel
processors. Title, abstract and conclusion must say "one machine".

## 5. Secondary quantities: descriptive, never used for the outcome [protocol P1]

- rho of RMIT/DUET and SEQ/RMIT, rho by machine state and by workload, and the ratio of root mean square errors: the same bootstrap repetitions, percentiles 2.5 and 97.5, to be called
  "nominal 95% bootstrap interval", because their real coverage was not simulated.
- **kappa** = sum of the variances of d over the A/A triples in DUET, divided by the sum of (variance of x + variance of y); the same bootstrap. kappa = 1: pairing cancels nothing;
  below 1: shared noise is cancelled; above 1: the two sides compete. Descriptive labels: "cancels" if the upper bound is below 1, "competes" if the lower bound is above 1, otherwise
  "no evidence of cancelling".
- False-alarm rate (A/A comparisons whose 95% interval does not contain 0), coverage (comparisons whose 95% interval contains the true answer) and detection rate of the 5% slowdown
  (injected comparisons whose lower bound is above 0): Wilson 95% intervals.
- Mean error of the injected comparisons: 95% t interval. Smallest detectable slowdown, exp(t SE) - 1, and time per comparison: median and quartiles.
- **Sensitivity analyses fixed in advance:** S1 RMIT analysed by pairs inside its blocks; S2 DUET with the first ten pairs whatever their start difference; S3 without sessions marked as
  "state changed"; S4 leaving out one session at a time; S5 root mean square error in place of MAE; S6 errors of A/A and injected comparisons together.
- **Machine state of a triple**, labelled afterwards from four readings per triple, in this order: USER PRESENT if the smallest time without input is under 120 seconds; BACKGROUND BUSY if
  the median of the summed CPU use of all other processes is 100% of one core or more; otherwise QUIET; UNKNOWN if readings are missing. A group with fewer than 12 valid A/A triples gets
  counts only, no ratio.

## 6. What makes a measurement void [protocol P4]

If a triple is void, all three of its layouts are void. The reason is recorded, and the triple is not repeated in the session. **Background load, heat, other processes, a person using the
machine, or a slow run below the time limit are never reasons to discard data**; leaving out by such signs would select by the result.

| Rule | Condition | Consequence |
|---|---|---|
| V1 | mains power not found at one of four readings per triple | triple void; the session ends as PARTIAL (POWER) |
| V2 | one of the 60 runs of the triple has a non-zero exit code, gives no result within 20 seconds, or has a wrong checksum of its work | triple void; the session goes on |
| V3 | the two sides of a DUET pair start more than 40 ms apart; such a pair is recorded and replaced, at most 3 extra pairs per comparison | fewer than 10 good pairs: triple void |
| V4 | the machine slept during the triple: a clock that counts sleep and one that does not differ by more than 0.1 second | triple void; the session goes on |
| V5 | core pinning did not take effect (second machine only) | triple void; the session goes on |
| V6 | one of the seven measuring scripts changed during the session or differs from the locked checksums | the whole session is INTEGRITY-VOID; none of its triples is used |
| V7 | the session reaches its limit of 68 minutes | the open triple is void; the session ends as PARTIAL (TIME) |

A session with a damaged or missing file is INTEGRITY-VOID too. The main analysis refuses to run before the stopping rule is met: there is no interim analysis.

## 7. Instrument check: 14 of 14 items before any counted session [protocol P6]

| Item | Passes if |
|---|---|
| IC1 environment | Python 3.10 or later, 64-bit; 7 of 7 script checksums match; mains power read and present; machine kept awake; both clocks of V4 readable and at most 0.1 second apart after 1 second |
| IC2 clock | monotonic, resolution 1e-6 second or finer |
| IC3 clock shared by two processes | in 20 of 20 exchanges the reading of the child lies between two readings of the parent |
| IC4 calibration | for each workload N_A is a multiple of 20 and at least 100, and the median timed duration of 3 runs lies in [1.60, 2.50] seconds |
| IC5 fixed work | the checksum of the work is the same in 3 of 3 runs of each workload |
| IC6 warm-up | first sub-block divided by the median of the other 19, median over 3 runs, in [0.80, 1.20] for each workload |
| IC7 memory | peak memory of the child process at most 256 MiB in 15 of 15 runs |
| IC8 simultaneous start | at least 19 of 20 pairs start at most 40 ms apart |
| IC9 pinning | second machine: correct in 40 of 40 processes; Mac: not applicable, counted as passed |
| IC10 known answers | one A/A triple: all three estimated ratios in [0.80, 1.25]; one triple with 50% more work: all three in [1.25, 1.80] |
| IC11 time | the A/A triple of IC10 takes 30 to 240 seconds; the whole check stays under 19 minutes |
| IC12 data path | all checksums match, no carriage returns, the verification script passes |
| IC13 known duration | a pause of 1.000 second is reported as 0.99 to 1.25 seconds in 3 of 3 runs |
| IC14 known start difference | in 5 of 5 pairs with a start delayed by 0.200 second, 0.18 to 0.40 second is measured, and the 40 ms rule rejects all 5 |

The check computes no rho, MAE or kappa. A check counts once it has reached IC2; at most 3 counted checks per machine. After a failure only in items sensitive to load (IC8, IC10, IC11, IC13,
IC14) it may be repeated without a change of code; after any other failure a reviewed amendment is needed first. Counted sessions start only after a pass of 14 of 14 and an approval of
its evidence by the reviewing agent. A machine that fails 3 counted checks is dropped.

## 8. Main series: sessions, stopping rule and pace [protocol P6, 0.5]

- **Plan:** 6 COMPLETE sessions: 60 A/A and 30 injected triples; at least 48 valid A/A triples are needed for a label.
- **States of a session.** COMPLETE: all 15 triples were run, at least 12 are valid, among them at least 8 A/A, scripts unchanged. PARTIAL: ended early (POWER, TIME, INTERRUPTED) or too few
  valid triples (YIELD); its valid triples are still used. INTEGRITY-VOID: nothing is used, the folder is kept. REFUSED: a check before the start failed, nothing was measured.
- **Stopping rule:** the machine stops at 6 COMPLETE sessions, or at 8 started sessions, or 21 days after its first counted session, whichever comes first. There is no rule for
  "measuring more because the result is unclear".
- **Pace:** at most 2 sessions a day; a session starts at least 60 minutes after the end of the one before.
- **Nobody chooses a time by load.** The next session starts as soon as it is assigned and the checks before the start pass. No agent makes load on purpose. Other work on the machine is
  neither required nor forbidden; it is recorded.
- **Technical stop:** two sessions in a row with fewer than 8 valid triples, or three refusals in a row for a reason of method. One repair is allowed (reviewed amendment, new instrument
  check); the second time the machine is dropped. Its valid triples are still analysed under section 4.
- **Ceilings per machine:** 8 counted sessions, 3 counted instrument checks, 10.33 machine hours, no spending.
- **Analysis:** once, after the machine has stopped. Thresholds, main measure and exclusion rules do not change after the first counted session has started.

## 9. Replication [addendum 0 to 4]

**Status.** It was added on the way, because an author asked for a repetition, when 4 of the 6 main sessions were complete and before any estimate had been computed. The main series does not
change: same stopping rule, same single confirmatory test. Sessions of the replication are never added to it and never change its label or outcome. The two series are never pooled. It is the same
machine, the same code and the same calibration, so an error built into the method would come back unchanged.

**Design.**

- 18 sessions, a fixed number, numbered 101 to 118, in three blocks in order of start (101-106, 107-112, 113-118). Each block is as large as the main series.
- A session is as in the main series: 15 triples, the same seven scripts, the same iteration counts, V1 to V7, the 68-minute limit. No new instrument check, unless the operating system,
  Python or a script changes; in that case the replication ends.
- A session starts at least 10 minutes after the end of the one before; no limit per day.
- It starts only after the main series has stopped and 60 minutes have passed since its last session. Latest first start: Sunday 2026-12-27, 18:00 local time. No session starts after 22:30 that
  day. Ceiling: 21.0 machine hours.
- It runs while the user does not use the Mac, and no agent does other work on it from the first to the last session. This state was arranged, so the series must not be pooled. It may be called "quiet machine"
  only if at least 80% of the valid A/A triples carry the label QUIET; otherwise "machine without a user".

**Stopping rule.** It ends when 18 sessions have started or the time window is over. No session is made up.

| Event | Action |
|---|---|
| COMPLETE, or PARTIAL (its valid triples are used) | counts as one of the 18; next session after 10 minutes |
| Interrupted, or still running 70 minutes after its launch | closed as PARTIAL (INTERRUPTED), counts as one of the 18 if it had started; goes on if operating system and Python are unchanged |
| Refused for a condition | does not count; new attempt after 10 minutes |
| Refused for a reason of method | the chain stops; one restart if the reason can be removed without changing a script; the second time the replication ends |
| INTEGRITY-VOID, two sessions in a row with fewer than 8 valid triples, or a changed operating system or Python | the replication ends; its data are kept and reported |

**Comparison with the main series: exactly one.** D = ln rho(replication) - ln rho(main). The bootstrap of section 4 is run for each series alone, 10,000 repetitions, seed 20261224 for the
main series and 20261226 for the replication; D* is the difference of the two values with the same number. The first line that applies counts:

| Result | Condition |
|---|---|
| TOO FEW TO COMPARE | one of the series has fewer than 48 valid A/A triples |
| DIFFERS | the 97.5% interval of D does not contain 0, or one series is labelled ADV and the other REV |
| AGREES within a factor of 2 | not DIFFERS, and the 94% interval of D lies entirely inside (-ln 2, ln 2) |
| UNCLEAR | all other cases |

By simulation with 18 sessions, two series that are really equal are called DIFFERS with probability 0.031 to 0.033. Two series that really differ by a factor of 1.5 are still called AGREES with
probability 0.32 to 0.35, so a text must keep the words "within a factor of 2" and print D with both intervals.

Described without the words "agrees" or "differs": rho of the replication with both intervals and its label, as a whole and by block (labels with seed 20261224); the ratio of the MAE
of each layout, replication to main; kappa, false-alarm rate, coverage and mean error of the injected comparisons beside those of the main series; D on QUIET triples only, if each series has at
least 12.

**What the paper must say.** The replication is reported whatever its result, in a section of its own, with the statement that it was added after 4 of 6 main sessions and before any estimate, the
numbers of planned and completed sessions, every failed session and all three blocks. The conclusion of the paper rests on the main series.

| Result | Required | Not allowed |
|---|---|---|
| AGREES, same label | agrees within a factor of 2 and gives the same conclusion, on the same machine without a user | "independently confirmed"; "true on laptops"; "more exact" by pooling |
| AGREES, other label | in the abstract and in its section: agrees within a factor of 2 but does not give the same conclusion, with both labels and both rho | only "agrees" without the two labels; "the result was replicated" |
| DIFFERS, same label | in the abstract and in the limits: same conclusion, different size; both rho, D and its intervals; the value of the main series holds only for the everyday state of the days measured; the three differences between the series (use of the machine by the user and agents, pauses, days) without choosing one as the cause | "the main conclusion was not repeated"; "same conclusion" while hiding the difference; dropping a series; calling one series more correct; measuring more to resolve it |
| DIFFERS, other label | in the abstract and in the limits: the ratio changes with the state or the time of the measurement; both labels, both rho, D and its intervals; the main conclusion holds only for the everyday state of the days measured; the three differences, none chosen as the cause | dropping a series; calling one series more correct; measuring more to resolve it |
| UNCLEAR or TOO FEW TO COMPARE | the replication is not firm enough to say either; numbers and both labels | "no difference seen" as evidence that they are equal |

If the main label is INC or TOO FEW DATA, the outcome stays R-D, whatever the replication shows.

**Order of calculation.** No estimate of either series is computed before the replication has stopped or its window is over and its analysis script has been approved. Then the main analysis is run once, and
after it the comparison once.
