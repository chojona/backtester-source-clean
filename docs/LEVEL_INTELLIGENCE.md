# Level Intelligence — architecture and data contracts

LIE-001 is a descriptive layer inside this repository. It reads causal level
values that already exist, records when those values may be used, and labels
constructed sessions. It does not estimate a historical probability, place an
order, or open a sealed holdout.

## Catalog

`build_catalog` streams bars through `backtester.features.FeatureEngine`.
The price of a level is that engine's `PDH`, `PDL`, `ONH`, or `ONL`.
`backtester.features.VWAP` is not called, and `quant_features.session_level`
remains the batch producer for the same windows. A developing overnight
extreme stays `incomplete` and carries no price until the overnight segment
has closed.

`LevelSnapshot` fields:

| Field | Meaning |
| --- | --- |
| `level_id`, `family` | `previous_rth_high`, `previous_rth_low`, `overnight_high`, `overnight_low`, grouped as `previous_rth` or `overnight` |
| `price` | Finite only when `completeness` is `complete` |
| `contract` | Exact outright. A contract change resets the engine |
| `source_session` | Session that formed the level |
| `producer`, `methodology_version` | `backtester.features.FeatureEngine`, `lie-catalog-v1` |
| `available_at` | Bar close at which this completeness state first held |
| `expires_at` | Close of the session allowed to consume the level |
| `completeness` | `complete`, `incomplete`, or `unavailable` |
| `coordinate_system` | `raw_unadjusted_exact_contract` |
| `cutoff` | Decision time. Bars after it are ignored |

## Interactions

`detect_events` is causal. `label_outcomes` is a second pass and does not
discover events. Both accept `ConstructedSession` values whose provenance is
`synthetic_constructed`.

A contact is a traded bar whose range includes a complete, unexpired level on
the same contract. The first such bar is `first_contact`; a later one is
`repeat_contact`. Approach is the side of the previous close. A close beyond
that side is `penetration`. A close back on the approach side, without the
level sitting strictly inside the bar, is `rejection`. A later close that
stays beyond is `continuation`. A later close back through is
`failed_breakout`. The first unambiguous contact among active levels is
`competing_first_passage`. Two levels inside one bar, or a level strictly
inside the bar, is `intrabar_ambiguous` and does not award a direction.
A missing minute or `UNKNOWN` coverage censors the episode. A finished
session with no passage is `censored`. `strip_events` drops anything after a
replay cutoff.

## Experiment identity

`config/experiments/lie.synthetic.v1.toml` registers `LIE-001` at revision
`1.0.0` for synthetic NQ only. The H1–H10 family and the H4 definition in
`config/experiments/h4.synthetic.v1.toml` are not inputs to this loader.

## Terminal

`GET /api/levels` calls the existing session snapshot and then
`terminal.levels.describe_levels`. Previous RTH prices are the snapshot's
`previous` field on an RTH display. Overnight prices, when the one-minute
prefix can support them, come from the same catalog. The panel shows name,
price, distance from the last completed close, availability, completeness,
producer, causal touch count, and a one-point proximity cluster when at least
two complete prices fall within that band. Adjusted continuous symbols stay
unavailable. The snapshot bars are not rewritten.
