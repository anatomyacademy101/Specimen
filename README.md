# Specimen

A daily anatomy puzzle by @AnatomyAcademy101. Name the structure in 6 guesses.

Live: https://anatomyacademy101.github.io/specimen/

- Daily puzzle: https://anatomyacademy101.github.io/specimen/#daily
- Practice (unlimited): https://anatomyacademy101.github.io/specimen/#practice
- Owner tools (Story image maker): open the link with `#owner` once on your device; `#owner-off` hides them.

Settings live in the `CONFIG` block near the top of the script in `index.html`.

## Automatic daily Instagram Story (via Buffer)

`.github/workflows/daily-story.yml` runs every morning. It makes that day's Story image
("Play free · link in bio" version) and schedules it as an Instagram Story in Buffer for 7:00 AM Chicago time.

One-time setup:
1. Instagram account is a Professional account, connected to Buffer.
2. In Buffer, create an API key (Settings → API).
3. In this repo: Settings → Secrets and variables → Actions → New repository secret,
   name `BUFFER_API_KEY`, paste the key.
4. Optional variables (same page, Variables tab): `POST_TIME` (e.g. `08:30`),
   `BUFFER_CHANNEL_ID` (only if you have more than one Instagram channel in Buffer).

Until the secret is added, the daily run only makes the image and posts nothing.
Test any time: Actions → Daily Specimen Story → Run workflow (untick "dry run" to really post).
