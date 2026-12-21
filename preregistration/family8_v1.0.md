# Family 8 v1.0 LOCKED - scaled trend-pullback, DIRECTION test (zero costs)
User approved 2026-12-18 and said costs and trade size do not matter: only whether price goes the called way.
Rules: as family8_v0.1_DRAFT.md (H4 bias / H1 leg / M15 trigger, relaxed trigger, windows NY 20-24, 02-05, 07-09, 10-12, news filter, 8h max hold), data 2020-01..2026-12-11, run once.
Metric (mid prices, no costs/slippage): for each setup the stop distance = |entry - (pullback extreme -/+ 0.25 ATR(H1))| (skip if > 2.5 ATR). Win = price touches +2R before -1R; loss = stop first or same minute; timeout = neither in 8h.
Primary: pooled win rate (wins/(wins+losses)) at 2R vs 1,000 random-direction draws on the same setups and stops (coin flip per setup between the called direction and the opposite with identical stop geometry). PASS = observed win rate above the 95th percentile of the random draws (p<0.05) AND observed > opposite-direction win rate AND above-null in >= 2 of 3 pairs. Needs >= 300 setups else underpowered.
Also reported, not judged: 1R-vs--1R version, per pair, window, year, long/short.
Not run (deferred): variants, forecast overlay, strict trigger, original swing version.
Disclosure: data after 2025-06-30 already opened once (Family 7); no tuning here.
