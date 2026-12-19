# Fundscope

Run start.cmd from this folder and visit http://127.0.0.1:8765. If the service is already running, just open the link. The dashboard uses React, Vite, SVG, FastAPI and SQLite. The current Windows environment includes the built frontend and a Python 3.12 virtual environment.

## Project layout

Run commands from the project root. The React source lives in frontend/ and the production build lives in dist/. The Python backend serves GET /api/funds and GET /api/events. Only dist/ is mounted for static files. Use python -m backend.server to start the local API and dashboard together. Keep backend/data, the email archive and credentials private.

## Import

Save individual reports as .eml files under AI Bot Making. The server checks the folder every two seconds. The importer recognizes the subject fragment `Fund Prices and Performance-` and the two archived HTML layouts. Save attached reports individually. The parent message is archived intact. The optional owner Gmail sync runs in the Python backend.

Keep backend/data/reports.sqlite private. The emails table includes raw MIME bytes and headers. The reports table contains parsed arrays by filename. The prices view exposes each observation with its source file and JSON details. Replacing a file updates that filename's database row. Deleting a file leaves its archived copy in the database. Use distinct filenames to preserve revisions.

## Reading the charts

Select a fund in the left comparison panel. Comparisons use each fund's own available history. Ranges end on the selected fund's last validity date. A point uses the latest report for that validity date. Changes are percentages since the previous available entry. Price gain is the percentage change from the first displayed observation. The calculator scales that change by the initial amount. Published returns are copied from the latest report and use the original annualization convention. The fiscal labels match the 2026 reports. Review the importer and labels before changing report templates.

## Development

Run `npm.cmd run build` to refresh dist. Run `npm.cmd run dev` for Vite with the API running. Run `.venv\Scripts\python -m unittest backend.test_reports backend.test_nightly` and, with the service active, `node test-charts.mjs`. For a fresh environment install backend/requirements.txt under Python 3.12 and run npm install with Node 24. The local project skill is in skills/quant-trading/SKILL.md.

No broker connection, model predictions or automated trading are enabled.

## Investment tracking

In the FastAPI dashboard, open **My investments** to reach the separate sign-in (`/signin`) or sign-up (`/signup`) page. You can browse funds as a guest. After signing in, select a fund in the explorer, then save an amount and a date with a reported price. Each entry shows its value and gains on available price dates. Alternative funds use the same starting amount and must have prices on both the purchase date and the latest date shown for your investment. The calculation uses NAV or repurchase prices and excludes distributions, transaction costs and taxes.

Accounts and investments are stored in a private SQLite file alongside the reports database. With the default configuration this is `backend/data/reports.sqlite.portfolio.sqlite`. The static snapshot contains the fund explorer and public reports. Account features require the FastAPI service.

## Nightly owner mailbox sync

The FastAPI process runs nightly.py at 22:00 Asia/Karachi. Run one always-on worker with a persistent SQLite volume. For hosting, build the frontend with npm install and npm run build. Install the Python dependencies from backend/requirements.txt. Start with python -m uvicorn backend.server:app --host 0.0.0.0 --port "$PORT" --workers 1 behind the host's HTTPS endpoint. Set FUNDSCOPE_HOSTNAME to the public hostname without a scheme or port. Set FUNDSCOPE_DB to an absolute filename on a mounted private writable volume. Seed the volume with a consistent backup of backend/data/reports.sqlite if you need the current archive on the host. Never place the database, email, credentials or logs under dist. The database contains private raw email.

### One-time owner consent

1. In Google Cloud enable Gmail API. Add http://127.0.0.1:8766/callback as an authorized redirect URI on the web OAuth client. This loopback callback is only for the local setup command. Leave the existing browser origins in place. Add the owner as a test user if required. Use a rotated client secret.
2. In a private interactive terminal on the owner's PC, run .venv\Scripts\python.exe -m backend.nightly authorize. The script reads the client ID from backend/google-client-id.txt or FUNDSCOPE_GOOGLE_CLIENT_ID. Enter the secret at the hidden prompt and approve the read-only Gmail scope using the intended owner account. Copy the resulting refresh token directly into the hosting secret manager. Avoid recording terminal output or posting credentials in chat.
3. Set FUNDSCOPE_GOOGLE_CLIENT_ID, FUNDSCOPE_GOOGLE_CLIENT_SECRET and FUNDSCOPE_GOOGLE_REFRESH_TOKEN in the server environment, then restart. The server skips synchronization if any value is missing. Google external apps in Testing can require repeated consent due to short-lived refresh tokens. See https://developers.google.com/identity/protocols/oauth2#expiration.
4. Check the service logs for successful sync or retry errors. Inspect SELECT day FROM nightly_run WHERE id=1 for the last completed Pakistan schedule date. To force a manual scan run python -m backend.nightly sync from the same server environment with the same mounted database, without a concurrent scheduled scan.

The first run checks the most recently due slot immediately. It paginates matching Gmail IDs for both subjects to catch delayed mail, fetches only unseen IDs, and accepts direct or attached Fund Prices and Performance reports with the newsletter From address newsletters@almeezangroup.com. The From header is a filter, not sender authentication. Use a trusted owner inbox. Exact duplicate report data is skipped. Raw matching messages with accepted reports are stored in the private emails table. Dashboard clients receive only the chart data. The frontend has no mailbox connection or upload endpoints. Transient failures retry after 15 minutes. Missed slots are covered by a full ID scan at restart. Tests use saved fixtures and a simulated Gmail service via python -m unittest backend.test_nightly backend.test_reports.

## Netlify branch deployments

Push changes to dev to update https://dev--meezan-stock-analyzer.netlify.app. Review the preview and merge dev into master to publish https://meezan-stock-analyzer.netlify.app. The default branch is master. The legacy main branch is retained for reference.

Both deployments run npm run snapshot using published/funds.json and publish only public-build. The build reconstructs the public archive from fund fields and checks the generated email headers and bodies. Keep the raw emails, local credentials and database outside Git.

To update prices, run python -m backend.export_public locally with the project virtual environment active and the private database populated. Review the changes in published/funds.json, then run npm run snapshot. New fund labels require a privacy review before updating the allowlisted digest in backend/public_archive.py. Push the reviewed snapshot through dev and master. Forecasts expire after the snapshot date in Pakistan. FastAPI and nightly ingestion run separately.
