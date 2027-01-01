# Raya Gift — refreshed Mini App bundle

## What's included
- `web_app.py`: rebuilt Persian Telegram Mini App home page matching the supplied neon-purple mobile reference: large hero banner, two game cards per row, spaced cards, Wheel in the final row, bottom navigation, wallet summary and loading screen.
- `raya_static/`: hero and game-card artwork cropped from the approved Raya Gift mockup, plus the animated loading GIF.
- `raya_gift_bot.py`: Telegram bot source, including 15% referral commission for paid bets handled by `execute_bet`.
- `raya_server.py`, `requirements.txt`, and `Procfile`: Railway single-service startup.

## Referral commission
For bets processed by `execute_bet`, 15% of the amount deducted from the referred player's balance is credited to the inviter. The commission is written to `referral_commissions` and `wallet_ledger`. Example: a 20-Star bet credits 3 Stars to the inviter.

## Deploy / update
1. Replace the old project files with the files in this bundle, keeping the `raya_static` folder intact.
2. Set `BOT_TOKEN` to a newly generated token. If a token was ever shared in chat or source code, revoke it with BotFather first.
3. Set `BOT_USERNAME` and `ADMIN_IDS` as needed.
4. Set `DB_PATH=/data/winner_gift.db` and mount a Railway volume at `/data` so the SQLite database persists.
5. Set `WEBAPP_URL` to the public HTTPS Railway domain and configure the Mini App domain in BotFather.
6. Deploy the service using the included Procfile.

## Important scope notes
The home page is a visual front-end and the five cards currently show a message because their full game engines are not implemented/connected in this bundle. The Mini App wallet panel reads the user's Telegram-authenticated balance and stats. Cases, TON/NFT deposits, actual NFT/gift payouts, and the complete Crash/Coin/Arena/Plinko/Wheel game flows still need separate implementation and testing. This bundle has syntax and Flask route smoke checks, not a production end-to-end test.
