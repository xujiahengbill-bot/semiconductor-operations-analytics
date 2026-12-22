"""Rebuild the analysis locally using only the Python standard library."""
import csv
import json
import sqlite3
from datetime import datetime
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
LIMITS = (0, 1, 5, 10, 20, 50, 75, 90, 100)


def ingest(db):
    db.executescript((ROOT / "sql/operations.sql").read_text())
    with (ROOT / "data/annual.csv").open() as file:
        source = csv.reader(file)
        if next(source) != [r[1] for r in db.execute("pragma table_info(filings)")]:
            raise ValueError("Unexpected input columns")
        db.executemany(
            "INSERT INTO filings VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            ([v if v else None for v in row] for row in source),
        )
    with ZipFile(ROOT / "data/secom.zip") as z:
        raw = [row.split() for row in z.read("secom.data").splitlines()]
        labels = z.read("secom_labels.data").decode().splitlines()
    if len(raw) != len(labels) or any(len(row) != 590 for row in raw):
        raise ValueError("Signal and label files are misaligned")
    # A timestamp may occur more than once. Preserve the physical row order of both files.
    missing = [{j for j, value in enumerate(row) if value == b"NaN"} for row in raw]
    for i, line in enumerate(labels):
        label, stamp = line.split(" ", 1)
        tested = datetime.strptime(stamp.strip('"'), "%d/%m/%Y %H:%M:%S").isoformat()
        db.execute(
            "INSERT INTO tests VALUES (?,?,?,?)",
            (i + 1, tested, {"-1": 0, "1": 1}[label], len(missing[i])),
        )
    counts = [sum(j in s for s in missing) for j in range(590)]
    scenarios = []
    for limit in LIMITS:
        use = {j for j, count in enumerate(counts) if count * 100 <= limit * len(raw)}
        keep = [(limit, len(use), i + 1) for i, m in enumerate(missing) if m.isdisjoint(use)]
        db.executemany("INSERT INTO scenario VALUES (?,?,?)", keep)
        record = db.execute("SELECT * FROM retention WHERE max_missing_pct=?", (limit,)).fetchone()
        scenarios.append(
            dict(record)
            if record
            else dict(
                max_missing_pct=limit,
                signals=len(use),
                kept=0,
                kept_fails=0,
                failure_pct=None,
                sample_retention_pct=0,
                failure_retention_pct=0,
            )
        )
    result = {
        "inventory": [
            dict(r) for r in db.execute("SELECT * FROM inventory ORDER BY end_year,ticker")
        ],
        "monthly": [dict(r) for r in db.execute("SELECT * FROM monthly ORDER BY month")],
        "retention": scenarios,
        "signals": [
            dict(signal=i + 1, missing=n, missing_pct=n * 100 / len(raw))
            for i, n in enumerate(counts)
        ],
    }
    with (ROOT / "data/cooling.csv").open(encoding="utf-8-sig") as file:
        result["cooling"] = list(csv.DictReader(file))
    db.executemany(
        "INSERT INTO configurations VALUES (:vendor,:model,:accelerator,:cooling,"
        ":source_url,:evidence,:question)",
        result["cooling"],
    )
    result["quote_review"] = [
        dict(row) for row in db.execute("SELECT * FROM quote_review ORDER BY accelerator")
    ]
    return result


def build():
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    result = ingest(db)
    db.close()
    REPORTS.mkdir(exist_ok=True)
    for name, rows in result.items():
        if name == "cooling":
            continue
        with (REPORTS / (name + ".csv")).open("w", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    view = (ROOT / "src/view.html").read_text(encoding="utf-8")
    embed = json.dumps({k: v for k, v in result.items() if k != "signals"}, ensure_ascii=False)
    page = view.replace("@@DATA@@", embed.replace("</", "<\\/"))
    # Publish just the self-contained dashboard, separate from data and source files.
    (ROOT / "docs").mkdir(exist_ok=True)
    for target in (REPORTS / "dashboard.html", ROOT / "docs/index.html"):
        target.write_text(page, encoding="utf-8")
    return result


if __name__ == "__main__":
    print({k: len(v) for k, v in build().items()})
