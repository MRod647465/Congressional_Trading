# Congress Stock Trades Aggregator

A starting point for collecting, normalizing, and browsing the periodic transaction reports that members of the U.S. House and Senate file under the STOCK Act (2012).

> Not investment advice. Disclosures can be late (up to 45 days after a trade, and sometimes later), amounts are reported in ranges rather than exact values, and filings can contain errors. Always check the original filing.

## Primary sources (official)

| Chamber | Where filings live | Notes |
|---|---|---|
| House | Clerk of the House, Financial Disclosure portal (disclosures-clerk.house.gov) | Periodic Transaction Reports (PTRs) are PDFs, so they need text extraction or manual entry. |
| Senate | Senate Office of Public Records, electronic Financial Disclosure search (efdsearch.senate.gov) | Requires accepting the site's terms; scraping is restricted by its terms, so check before automating. |

## Secondary aggregators (check their terms before scraping)

- Capitol Trades, Quiver Quantitative, Unusual Whales, and similar commercial sites that parse the official filings and add search, alerts, and charts.
- Community-run trackers (e.g., House Stock Watcher and Senate Stock Watcher). These have changed hosting and availability over time, so verify they are live before depending on them.

## Project layout

```
data/raw/        # Downloaded source files, untouched (gitignored)
data/trades.csv  # Normalized, merged output
src/normalize.py # Schema + merge logic, one adapter per source
```

## Normalized schema

| Column | Meaning |
|---|---|
| `member` | Name as filed |
| `chamber` | `House` or `Senate` |
| `party` / `state` | If the source provides them |
| `transaction_date` | Date of the trade |
| `disclosure_date` | Date the report was filed |
| `ticker` | Ticker symbol, if given |
| `asset_name` | Asset description as filed |
| `type` | `Purchase`, `Sale`, `Sale (partial)`, `Exchange`, etc. |
| `amount_range` | Reported range, kept as text (e.g., `$1,001 - $15,000`) |
| `source` | Which adapter produced the row |
| `source_url` | Link to the original filing |

## Quick start

```bash
python3 src/normalize.py
```

Drop raw exports into `data/raw/` and add an adapter in `src/normalize.py` for each source.

## Roadmap

- [ ] Adapter for House Clerk PTR PDFs
- [ ] Adapter for Senate eFD filings
- [ ] Adapter for one or more aggregator exports (if their terms allow)
- [ ] De-duplication across sources
- [ ] Simple static dashboard (filter by member, ticker, date)

## License

Choose one before publishing (MIT is a common default). Filing data itself is public record, but aggregator data may carry its own terms.
