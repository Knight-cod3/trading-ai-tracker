# How to use the window odds tool (option 2)
What it tells you: for each window (Asian-to-London 3-8, London 2-5, NY 7-9, London close 10-12) and pair, whether the move is likely to be QUIET, NORMAL or BIG, and the chance of 20+ pips up, 20+ pips down, or staying inside +/-20.
What it does not tell you: direction. Up and down are about equally likely in every tier (about 50.5% up on big days, confirmed again in Family 9x).
Use: BIG forecast = worth watching for your own setups; QUIET = stand down. Direction comes from your own read.
Caveat: in Jul 2025-Dec 2026 big moves were about 10 points rarer than the long-run table, so read the 'recent' column too.
Run: python3 scripts/daily_odds.py --date YYYY-MM-DD (needs 1-minute files up to just before the window).

## Reversal tilt (added 19 Dec 2026)
The sheet now ends with a short 'reversal tilt' note. Only the London 4 PM fix qualifies (about 53%; unstable by year). Live check: python3 scripts/fix_tilt_now.py --date YYYY-MM-DD --data "/path/*{pair}_1m_20*.csv" at the fix time.
Other times of day show no tilt: the general reversal after a big 30-minute move was 54% in 2020-23 but 51% in 2024-26.
Caution: 17:00-18:00 NY (rollover) shows 60-68% reversal, but spreads widen there and the mid price bounces; treat as an artifact, and it is outside your windows.

## Pip-reach goal tiers (26 Dec 2026)
Goal is now 10 / 25 / 50 pips or more. The odds sheet ends with base rates for how often each window ends, or touches, 10/25/50 pips from its start (results/base_rates_10_25_50.md has the regime split). The tracker dashboard has a 'Pip reach' table: for official scored events, how often the called direction went 10+/25+/50+ with and against the call.
