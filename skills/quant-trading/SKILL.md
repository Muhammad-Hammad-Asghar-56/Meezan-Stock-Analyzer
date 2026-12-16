---
name: quant-trading
description: Import Al Meezan fund emails, audit price series, analyze changes and evaluate historical strategies in the Fundscope project.
---

Use backend.server.refresh() to ingest local EML files into backend/data/reports.sqlite. Verify errors and compare prices to the emails table using the source path. Keep raw email private. Run python -m unittest discover after changes.

Group prices by fund_id and validity_date. Use one price basis per series. Calculate price change as last / first minus one. Keep distributions and spreads separate. Preserve annualization labels on reported returns. Report missing dates and archived series. Avoid inferring intraday candles, total return or personal holdings from these reports.

For strategy research, order observations by when they became available. Use chronological splits, lag signals, include costs and compare to buy and hold. Disclose sample size and data gaps. Keep simulations separate from live execution.
