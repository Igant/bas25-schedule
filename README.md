# BAS-25 schedule

Starter for a GitHub Actions workflow that checks the public Telegram channel https://t.me/s/unitech_mo every 5 minutes, downloads the newest photo post and runs Russian OCR.

## Setup
1. Create a public GitHub repository named `bas25-schedule`.
2. Upload the contents of this folder to the repository root.
3. In Settings → Pages, choose Deploy from a branch, `main`, `/(root)`.
4. In Actions, allow workflows if prompted, then run `Update BAS-25 schedule` manually.
5. Check `schedule.json` and the Actions log.

## Important limitation
This starter fetches the latest photo and saves OCR text. It does NOT yet reliably split a timetable image into individual BAS-25 lesson cells. The first run is a diagnostic step; inspect OCR output before using it as a live timetable. No Telegram login, password or bot token is required for the public channel.
