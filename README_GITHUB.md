# Hosting on GitHub (private repo + Pages)

Research/observation only. No trades, no recommendations.

## Steps (Windows, ~10 minutes)
1. Install Git for Windows and create a **private** repo on github.com (empty, no README).
2. Unzip the project, open Command Prompt in the folder, then:
   ```
   git init -b main
   git add .
   git commit -m "initial"
   git remote add origin https://github.com/YOUR-NAME/YOUR-REPO.git
   git push -u origin main
   ```
3. Add your Twelve Data key: repo **Settings > Secrets and variables > Actions > New repository secret**, name `TWELVE_DATA_KEY`. Never paste the key into a file or chat.
4. Repo **Settings > Pages > Source: GitHub Actions**.
5. **Actions** tab > "track-and-publish" > Run workflow. First run backfills 120 days of prices.

## Honest limits
- **Private Pages needs a paid GitHub plan** (Pro/Team/Enterprise). On the free plan, Pages from a private repo is not available; a public repo would show all signals and results to anyone. Alternatives: keep the repo private and read the dashboard from the Actions run's artifact, or run the Windows tasks locally.
- **GitHub's scheduler is best-effort.** "Every 10 minutes" often runs late or skips. Predictions logged late are marked unofficial and excluded from scores, so some events will be lost. The Windows PC with a 5-minute task is more reliable.
- **State lives on a `state` branch that is overwritten each run**, so the hash-chained ledgers lose git history (the chain inside the files stays intact). Do not run both the PC tracker and GitHub tracker; keep one source of truth.
- Twelve Data fetch is untested against the live service. Free plan ~800 credits/day, so the workflow rests during closed-market hours and two quiet spells. The kill switch halts predictions if the feed is more than ~15 minutes behind, and only you can resume it.
- The nightly report starting the 90-day clocks happens on the first scheduled run after 23:00 UTC.
