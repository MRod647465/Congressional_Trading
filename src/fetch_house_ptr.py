"""Download House Periodic Transaction Report PDFs listed in the 2026 index.

Index: data/house/2026FD.txt (tab-separated; FilingType "P" = periodic transaction report).
PDFs go to data/raw/house/<DocID>.pdf (git-ignored). Existing files are skipped.
"""
import csv
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INDEX = ROOT / "data" / "house" / "2026FD.txt"
OUT = ROOT / "data" / "raw" / "house"
URL = "https://disclosures-clerk.house.gov/public_disc/ptr-pdfs/2026/{}.pdf"


def ptr_doc_ids():
    with open(INDEX, newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            if (row.get("FilingType") or "").strip() == "P":
                yield row["DocID"].strip()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    ok = failed = skipped = 0
    for doc_id in ptr_doc_ids():
        dest = OUT / f"{doc_id}.pdf"
        if dest.exists():
            skipped += 1
            continue
        try:
            req = urllib.request.Request(URL.format(doc_id), headers={"User-Agent": "congress-trades-aggregator"})
            with urllib.request.urlopen(req, timeout=60) as r:
                dest.write_bytes(r.read())
            ok += 1
        except Exception as e:
            failed += 1
            print(f"FAILED {doc_id}: {e}")
        time.sleep(1)  # be polite to the server
    print(f"Downloaded {ok}, skipped {skipped} (already present), failed {failed}")


if __name__ == "__main__":
    main()
