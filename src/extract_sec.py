"""Regenerate the compact, point-in-time SEC input with an explicitly identified client."""
import argparse
import csv
import json
import os
import time
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
CIKS = dict(
    ADI=6281,
    AMAT=6951,
    AMD=2488,
    INTC=50863,
    KLAC=319201,
    LRCX=707549,
    MCHP=827054,
    MU=723125,
    NVDA=1045810,
    ON=1097864,
    QCOM=804328,
    TXN=97476,
)
REVENUE = ("Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax", "SalesRevenueNet")
COST = ("CostOfRevenue", "CostOfGoodsAndServicesSold", "CostOfGoodsSold")
CUTOFF = "2026-12-22"


def single(rows, tags):
    pool = [(k, v) for k in tags for v in rows.get(k, [])]
    if not pool or len({(v.get("start"), v["val"]) for _, v in pool}) != 1:
        raise ValueError(f"Missing or conflicting XBRL facts for {tags}: {pool}")
    return pool[0]


def extract(symbol, doc):
    cik = CIKS[symbol]
    if int(doc["cik"]) != cik:
        raise ValueError(symbol)
    by_filing = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
    for tag in REVENUE + COST + ("GrossProfit", "InventoryNet"):
        for item in doc["facts"]["us-gaap"].get(tag, {}).get("units", {}).get("USD", []):
            if item["form"] != "10-K" or not "2020-01-01" <= item["filed"] <= CUTOFF:
                continue
            if "start" in item:
                length = (
                    date.fromisoformat(item["end"]) - date.fromisoformat(item["start"])
                ).days + 1
                if not 350 <= length <= 380:
                    continue
            by_filing[item["accn"]][item["end"]][tag].append(item)
    for acc, dates in by_filing.items():
        end = max(dates)
        if end[:4] < "2020":
            continue
        current = dates[end]
        r_tag, revenue = single(current, REVENUE)
        c_tag, cost = single(current, COST)
        if revenue["start"] != cost["start"]:
            raise ValueError(acc)
        prior = (date.fromisoformat(cost["start"]) - timedelta(days=1)).isoformat()
        opening = single(dates[prior], ("InventoryNet",))[1]["val"]
        closing = single(current, ("InventoryNet",))[1]["val"]
        gross = single(current, ("GrossProfit",))[1]["val"] if "GrossProfit" in current else ""
        if gross != "" and gross != revenue["val"] - cost["val"]:
            raise ValueError(f"Gross profit mismatch in {acc}")
        url = (
            f"https://www.sec.gov/Archives/edgar/data/{cik}/{acc.replace('-', '')}/{acc}-index.htm"
        )
        yield dict(
            ticker=symbol,
            cik=cik,
            company=doc["entityName"],
            period_start=cost["start"],
            period_end=end,
            filed=cost["filed"],
            revenue_usd=revenue["val"],
            cost_usd=cost["val"],
            opening_usd=opening,
            closing_usd=closing,
            gross_check_usd=gross,
            revenue_tag=r_tag,
            cost_tag=c_tag,
            accession=acc,
            filing=url,
        )


def main(folder):
    rows = []
    for ticker, cik in CIKS.items():
        path = folder / f"{ticker}.json"
        if not path.exists():
            identity = os.environ.get("SEC_USER_AGENT")
            if not identity:
                raise SystemExit(
                    "Set SEC_USER_AGENT to your organization and contact email to download."
                )
            request = Request(
                f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json",
                headers={"User-Agent": identity},
            )
            with urlopen(request, timeout=60) as response:
                path.write_bytes(response.read())
            time.sleep(0.6)
        rows.extend(extract(ticker, json.loads(path.read_bytes())))
    rows.sort(key=lambda r: (r["ticker"], r["period_end"]))
    if len(rows) != 80 or len({(r["ticker"], r["period_end"][:4]) for r in rows}) != 80:
        raise ValueError("Snapshot changed. Inspect coverage before replacing data.")
    with (ROOT / "data/annual.csv").open("w", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path, default=ROOT / ".cache")
    folder = parser.parse_args().cache
    folder.mkdir(exist_ok=True, parents=True)
    main(folder)
