# Alerts to your phone or inbox

The tracker can message you when something needs attention. Messages are observations only: never trade suggestions.

## What you get
- Kill switch on, ledger problem, price feed behind or blind
- A rule showing early evidence, or a drift alarm
- New signals from the two promising rules (change with `ALERT_SIGNALS` = `all` / `promising` / `none`)
- One "Tracker alive" message a day, so silence never means it died
The same problem is sent once, then not again for 6 hours (drift alarms 24 hours).

## Easiest: ntfy (phone push, no account)
1. Install the free **ntfy** app (Android / iPhone).
2. In the app, subscribe to a topic with a long random name, e.g. `fxtracker-k39x8q2m7vd4` (anyone who knows the name can read it, so make it unguessable and never share it).
3. GitHub: repo **Settings > Secrets and variables > Actions > New repository secret**, name `NTFY_TOPIC`, value = that topic name.
4. **Actions > track-and-publish > Run workflow**, tick "Send a test message", run. The test arrives on your phone in under a minute.
On Windows PC: `setx NTFY_TOPIC "your-topic"` and reopen the window.

## Other channels (use any, or several)
- **Telegram:** make a bot with @BotFather, send it a message, get your chat id. Secrets `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`.
- **Slack:** incoming-webhook URL as secret `SLACK_WEBHOOK_URL`.
- **Email:** secrets `SMTP_HOST`, `SMTP_USER`, `SMTP_PASS` (for Gmail use an app password, not your normal password), `ALERT_EMAIL_TO`.
Never put any of these in a file or a chat.
