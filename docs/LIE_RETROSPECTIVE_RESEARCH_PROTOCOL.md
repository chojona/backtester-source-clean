# Retrospective level research protocol — proposal only

LIE-001 · 8 December 2026 · Base `a42979ef958a21240c8f929cbcc0becc875a5459`

**This document does not authorize a study.** It does not admit a session,
open a holdout, estimate a probability, or change a certification gate.
Phase 1 stops at constructed sessions and a descriptive terminal panel.
Any later historical pass needs its own written approval after the gates below
are actually met.

The proposal is the separate retrospective lane described as Path B in the
[Phase 2B decision](PHASE_2B_DECISION.md) and left unauthorized in the
[Phase 2C decision](PHASE_2C_DECISION.md). It is not an amendment of the
original point-in-time selector, and it does not adopt A1–A6 or A01–A12.

## 1. Why the original point-in-time admission selector rejected all sessions

The [historical admission feasibility](HISTORICAL_ADMISSION_FEASIBILITY.md)
review found zero admissible sessions. The eligible count is unknown. The
selector failed closed for independent reasons:

- Contract selection could not be reconstructed. Per-origin evidence for the
  bounded 2022 and 2023 groups is incomplete: a dated CME expansion was missing
  from the earlier 2023 audit, volumes are missing, the venue roster is not
  proved, and original availability was not recorded. No winner could be
  certified. See [contract selection evidence](CONTRACT_SELECTION_EVIDENCE.md).
- The calendar is not closed. Four ordinary regimes and bounded dated support
  leave 23 unresolved calendar candidates and 130 unresolved boundary
  observations in the completeness ledger. See [calendar validation](CALENDAR_VALIDATION.md).
- Bar publication is not proved. Interval labels and archive vintages
  reproduce. First publication, revision history, and strategy ingestion do
  not. See [data availability](DATA_AVAILABILITY.md).
- There is no approved selector calendar and no exposure-adjusted split.
  Terminal coverage of 1,557 dates is a retrospective grid check, not an
  admission. See [sample feasibility](SAMPLE_FEASIBILITY.md).
- Protocol authority is open. A1–A6 remain pending. The A01–A12 source was
  not recovered. See [amendment provenance](AMENDMENT_PROVENANCE.md) and
  [protocol recovery](PROTOCOL_RECOVERY_STATUS.md).

A session that fails any one of those gates is not admitted. Passing a later,
narrower question does not repair the original selector.

## 2. What completed-bar retrospective research can answer

A pinned archive can support descriptive questions about observations that
are already in that snapshot: which completed bars' ranges included a stated
level, in what order, under an explicit contract rule and an explicit clock
assumption. Those questions describe the pinned bytes. They do not establish
the original selector, an executable fill, or a point-in-time confirmation.

Completed-bar work is useful only for questions written in advance as
properties of that snapshot. Examples that stay inside that scope are counts
of causal contacts and the order of first passage under the declared rules.
Examples that leave it are arrival probabilities, tradable rejection rates,
and any claim that a participant could have known the level when the archive
says the bar existed.

Path B in the Phase 2B decision remains **NO-GO for execution** until a
separate approval names the question, the contract rule, the price vintage,
and the clock. This proposal does not supply that approval.

## 3. Retrospective observations are not real-time availability

A retrospective observation is a field in a sealed snapshot. Real-time
availability is the time at which that field could have been used. The
[availability note](DATA_AVAILABILITY.md) distinguishes the trade event, the
bar label `t`, the nominal close `t + 1 minute`, provider receipt, and local
ingestion. The cleaned panel retains the bar label and the OHLC values. It
does not retain first emission or a contemporaneous calculation log.

`available_no_earlier_than = t + 1 minute` is an ordering constraint for a
completed bar. It is not a measured publication time. Batch seals date
possession of the snapshot. They do not move that possession back to the
session. LIE-001 uses the same ordering rule on constructed bars, where the
availability is defined by the fixture. Applying that rule to the archive
would still be a proxy clock and would need its own approval.

## 4. Outcome-blind development session eligibility

Eligibility for an exploratory pass, if one is later approved, is a property
of inputs only. It is decided before any contact, rejection, continuation, or
failure label is computed.

A date may enter the development candidate list only when all of the following
are recorded without reference to outcomes:

- exact outright and the declared contract rule
- a verified observed grid for the windows the question names
- a calendar disposition that is not an unresolved candidate or boundary
- an explicit availability clock, labeled as measured or assumed
- an exposure disposition (see section 5)

The terminal flag `eligible_full_session` does not satisfy this list. The
original selector's zero admitted dates stay zero. This proposal does not
publish a substitute date list.

## 5. Exposure register and unresolved exposure dates

[Sample feasibility](SAMPLE_FEASIBILITY.md) records that a complete signed
exposure register is missing, and that the M0 evidence names 7 July 2026
through 4 September 2026 as a segment requiring exposure review. Those dates,
and any other date without a signed disposition, are unresolved.

An unresolved exposure date is not a development date and not a holdout date.
It is excluded from both until the register names it. The register has to
identify the person, the dates, the information seen, and the date of the
attestation. A missing register is not an empty register. No exploratory
sample can be frozen while that gap is open.

## 6. Prior hypothesis contamination

H1–H10 already occupy the experiment family. H4 revision 1.0.0 is frozen,
including its parameters and pending amendments A1–A6. LIE-001 is a different
identifier and does not reuse those slots.

The archive has also been inventoried for admission, coverage, and calendar
questions. That inspection did not compute level-interaction outcomes, but it
was not blind to the existence of the history. Any exploratory level question
is therefore contaminated relative to a confirmatory claim on the same dates.
Contamination is handled by keeping the exploratory pass on a declared
development segment and by refusing to treat its findings as confirmation.
It is not handled by renaming H4 or by editing the frozen registry.

## 7. Matched arbitrary-level controls

A descriptive contact rate is not interpretable against an unnamed baseline.
If a later protocol asks how often price meets prior RTH or overnight levels,
the same sessions must carry controls built before outcomes are read:

- the control price is an arbitrary level from a frozen rule (a fixed offset
  from the same session's open, or a draw from a seed written in the protocol)
- the control uses the same contact, passage, censoring, and ambiguity rules
- the control is computed on the same sessions and the same cutoff
- the seed, offset, and session list are hashed before labels are produced

The comparison, if approved, is a difference of descriptive counts under that
predeclared rule. It is not a fitted threshold and not a trading score.
Phase 1 does not compute it.

## 8. Session-block confidence intervals

If an approved exploratory report includes an interval, the resampling unit
is the session, not the bar. Bars inside a session share a level and a path.
The existing session-block machinery (`backtester.experiments` block lengths
and the session resampling used by interaction evaluation) is the relevant
pattern. An interval that treats minutes as independent is not acceptable
for this question.

No interval is estimated in Phase 1. A future interval is about the
exploratory segment only and is labeled as such.

## 9. Multiple-testing corrections

The question family is fixed before any label is read. Adding a level, a
horizon, or a split after seeing counts increases the family. The correction
uses the larger of the preregistered family and the number of attempts, which
is the rule already implemented for preregistered comparisons. Abandoned
variants count. A deterministic fixture does not receive a significance claim.

Phase 1 registers one synthetic identifier and runs no historical test, so
there is nothing to correct yet. A later exploratory family must name its
comparisons in the approval that authorizes the run.

## 10. Chronological validation

Development sessions precede validation sessions in calendar order. The split
is chosen from the eligible dates before labels exist. A random split that
places a later session in the development set is not acceptable. Purge any
session whose level availability or label horizon crosses the boundary.

The holdout, if a confirmatory study is ever approved, stays behind an
explicit date and is not used to choose the question, the control rule, or
the family size. Phase 1 does not designate or read that holdout.

## 11. When an exploratory finding may enter a confirmatory study

An exploratory count can become a confirmatory hypothesis only when every
item below is true. None of them is true for the archive today.

1. The finding is a stated sentence, written before the confirmatory sample
   is touched, with the level, the event, the horizon, and the direction.
2. The development sessions that produced it are excluded, including the
   purge window.
3. The contract rule, clock, and calendar are the ones the confirmatory claim
   needs. A retrospective proxy cannot confirm the original selector.
4. The exposure register has a signed disposition for every confirmatory date.
5. The family, controls, and session-block procedure are frozen.
6. Certification, holdout custody, and the evidence registry are unchanged
   and still fail closed. This proposal does not weaken them.
7. A person who did not design the exploratory pass accepts the protocol.

Until that list is complete, exploratory output stays in the exploratory lane
and is not cited as evidence for a trading decision.

## 12. Genuinely unseen future observations

The current archive is not unseen. It has been hashed, counted, and reviewed.
A confirmatory observation has to be acquired after the confirmatory protocol
is frozen, from a window that the protocol, the designers, and the exposure
register do not already cover.

Acquisition has to keep the original receipt clock, the contract roster as of
that clock, and the revision trail. A fresh download of the same history is
not a new observation. Phase 2C authorized scoping of that evidence only.
Paid retrieval, historical execution, and admission remain outside this
proposal.

## What Phase 1 already did, and what it refused

Phase 1 added the level snapshot, the constructed-session event and label
split, the `LIE-001` registry, and a descriptive terminal panel. It did not
run this protocol. Strict eligibility, production certification, the empty
evidence registry, and the H1–H10 family stay as they were.
