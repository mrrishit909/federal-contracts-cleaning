"""Step 1: ask USAspending for every FY2025 contract transaction in IT services (NAICS 5415xx), then fetch the file.

    ./venv/bin/python download.py    -> data/raw/Contracts_PrimeTransactions_*.csv (not committed), results/pull.json

The full FY2025 contracts archive is 1.9 GB and downloaded at about 430 KB/s; a filtered custom download is built by
USAspending on request (it took about 17 minutes) and is 25 MB zipped.
"""
import io
import json
import time
import urllib.request
import zipfile
from pathlib import Path

HERE = Path(__file__).parent
RAW = HERE / "data" / "raw"
API = "https://api.usaspending.gov/api/v2/download/"
FILTERS = {"award_type_codes": ["A", "B", "C", "D"], "naics_codes": {"require": ["5415"]},
           "time_period": [{"start_date": "2024-10-01", "end_date": "2025-09-30"}]}


def post(url, body):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(req, timeout=120).read())


def main():
    job = post(API + "transactions/", {"filters": FILTERS, "file_format": "csv"})
    while True:
        st = json.loads(urllib.request.urlopen(API + "status?file_name=" + job["file_name"], timeout=60).read())
        if st["status"] in ("finished", "failed"):
            break
        time.sleep(15)
    assert st["status"] == "finished", st
    RAW.mkdir(parents=True, exist_ok=True)
    zipfile.ZipFile(io.BytesIO(urllib.request.urlopen(job["file_url"], timeout=3600).read())).extractall(RAW)
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "pull.json").write_text(json.dumps({"source": "USAspending custom transaction download", "filters": FILTERS,
                                                            "rows": st["total_rows"], "file": job["file_name"]}, indent=2) + "\n")


if __name__ == "__main__":
    main()
