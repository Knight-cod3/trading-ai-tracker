# Daily window odds sheet
1. Export fresh 1-minute bid/ask CSVs (Dukascopy format, UTC) for EURUSD, GBPUSD, USDJPY, covering at least the last 3 months, ending before the window you want (London 02:00 NY needs data to 02:00 NY).
2. Put them in one folder and run:  python3 scripts/daily_odds.py --date YYYY-MM-DD --data "/folder/*{pair}_1m_20*.csv" --out sheet.md
3. Each window shows a forecast tier (quiet / normal / big), the chance the window is bigger than usual, the typical range in pips, and the odds of finishing 20+ pips up, 20+ pips down, or inside +/-20.
Limits: forecast of move SIZE only (confirmed on never-seen data, Jul 2025 to Dec 2026: AUC 0.67-0.75). No direction skill was found in any test. Calendar covers events through Dec 2026. Model is frozen (models/forecast_v1.sha256); do not retrain without a new pre-registration.
