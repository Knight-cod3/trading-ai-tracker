# Tracker control rule: away_pdhl_2100 (approved by user 2027-01-01)
Source: Family 19 (locked and run once), strategy S2 at the 21:00 NY start. Passed T1 (2003-2019, Bonferroni 0.05/72) and T2 (2020-2026: 53.3%, 3 of 3 pairs above 50%).
Its 17:00 sibling passed with only 2 of 3 pairs and is a rollover hour, so it is NOT added. The 11:00 cell failed T2.
Definition (frozen, identical to scripts/run_family19.py): weekdays at 21:00 NY with the market open; prior day = the completed 17:00-17:00 NY day, mid high/low; if the 21:00 mid open is strictly between them, call a move away from the nearer level.
Scoring: 120 minutes, mid open to mid close, net move >= 5 pips (smaller = no scored move). Claimed hit rate 0.50 (control), so it is not credited until the evidence says otherwise.
Group: exploratory (BH-corrected with the other controls). Flag needs q < 0.05 and >= 100 official scored events (about 3 per day across the 3 pairs; roughly 2 months).
Promotion to a tracked rule or removal is a human decision. Expectation stated in advance: the edge has been fading, so 50-53% is the plausible range.
Check on 1 Jan 2027: the tracker detector reproduced the study's gross pips exactly on 245 of 245 real 21:00 calls (EURUSD, GBPUSD, USDJPY, Mar-Nov 2025).
