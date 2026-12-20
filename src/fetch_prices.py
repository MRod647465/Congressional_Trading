"""Fetch latest quote and volume for each ticker in data/tickers.txt.

Uses Alpha Vantage GLOBAL_QUOTE. Free tier allows ~25 calls/day, so keep the
ticker list short and the schedule infrequent (see the workflow file).
"""
import json
import os
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TICKERS = ROOT / "data" / "tickers.txt"
OUT = ROOT / "data" / "prices.json"
KEY = os.environ["ALPHA_VANTAGE_API_KEY"]


def quote(symbol):
    url = (
        "https://www.alphavantage.co/query?function=GLOBAL_QUOTE"
        f"&symbol={symbol}&apikey={KEY}"
    )
    with urllib.request.urlopen(url, timeout=30) as r:
        q = json.load(r).get("Global Quote", {})
    if not q:
        return None
    return {
        "price": float(q["05. price"]),
        "volume": int(q["06. volume"]),
        "change_pct": q["10. change percent"],
        "latest_trading_day": q["07. latest trading day"],
    }


def main():
    symbols = [s.strip() for s in TICKERS.read_text().splitlines() if s.strip()]
    result = {"updated_utc": datetime.now(timezone.utc).isoformat(), "quotes": {}}
    for s in symbols:
        try:
            result["quotes"][s] = quote(s)
        except Exception as e:  # keep going if one ticker fails
            result["quotes"][s] = {"error": str(e)}
        time.sleep(13)  # stay under the 5 requests/minute free-tier cap
    OUT.write_text(json.dumps(result, indent=2))
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
