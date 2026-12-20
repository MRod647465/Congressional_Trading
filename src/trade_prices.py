"""Attach the closing price and volume on each trade date to data/trades.csv.

Disclosures don't record execution prices, so the closing price on (or the last
trading day before) the transaction date is used as an approximation.
Uses Alpha Vantage TIME_SERIES_DAILY (compact: last ~100 trading days, free tier), one call per ticker, cached in
data/daily/<TICKER>.json. Free tier is ~25 calls/day, so new tickers are
fetched gradually; tickers already cached cost nothing.
"""
import csv
import json
import os
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TRADES = ROOT / "data" / "trades.csv"
DAILY = ROOT / "data" / "daily"
OUT = ROOT / "data" / "trade_prices.csv"
KEY = os.environ["ALPHA_VANTAGE_API_KEY"]
MAX_CALLS = int(os.environ.get("MAX_CALLS", "20"))


def fetch_daily(symbol):
    url = (
        "https://www.alphavantage.co/query?function=TIME_SERIES_DAILY"
        f"&symbol={symbol}&outputsize=compact&apikey={KEY}"
    )
    with urllib.request.urlopen(url, timeout=60) as r:
        body = json.load(r)
    series = body.get("Time Series (Daily)")
    if not series:
        raise RuntimeError(body.get("Note") or body.get("Information") or "no data")
    return {d: {"close": float(v["4. close"]), "volume": int(v["5. volume"])}
            for d, v in series.items()}


def load_daily(symbol, calls_left):
    path = DAILY / f"{symbol}.json"
    if path.exists():
        return json.loads(path.read_text()), calls_left
    if calls_left <= 0:
        return None, calls_left
    series = fetch_daily(symbol)
    DAILY.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(series))
    time.sleep(13)  # free tier: 5 calls/minute
    return series, calls_left - 1


def price_on(series, date):
    """Close and volume on date, or the nearest earlier trading day."""
    for d in sorted(series, reverse=True):
        if d <= date:
            return d, series[d]
    return None, None


def main():
    with open(TRADES, newline="", encoding="utf-8") as f:
        trades = list(csv.DictReader(f))
    calls_left = MAX_CALLS
    cache = {}
    rows = []
    for t in trades:
        sym = t["ticker"].strip().upper()
        out = dict(t, price_date="", close="", volume="")
        # Options are priced from the underlying stock; the option's own price is not in the filing.
        if t.get("option_type"):
            out["price_basis"] = "underlying"
        if sym:
            if sym not in cache:
                try:
                    cache[sym], calls_left = load_daily(sym, calls_left)
                except Exception as e:  # one bad ticker should not stop the run
                    print(f"Skipping {sym}: {e}")
                    cache[sym] = None
            if cache[sym]:
                d, v = price_on(cache[sym], t["transaction_date"])
                if d:
                    out.update(price_date=d, close=v["close"], volume=v["volume"])
        rows.append(out)
    fields = list(rows[0].keys()) if rows else []
    if fields and "price_basis" not in fields:
        fields.append("price_basis")
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    print(f"Wrote {len(rows)} rows to {OUT}; API calls used this run: {MAX_CALLS - calls_left}")


if __name__ == "__main__":
    main()
