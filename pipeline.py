"""Score grocery categories for private-label growth using 84.51° Complete Journey transactions."""
import argparse
import hashlib
import json
import urllib.request
from pathlib import Path

import duckdb
import pyreadr

ROOT = Path(__file__).resolve().parent
COMMIT = "5b5d06192b9856edd04e4d405787af2f2e4a1fef"
BASE = f"https://raw.githubusercontent.com/bradleyboehmke/completejourney/{COMMIT}/data/"
FILES = {
    "transactions.rds": "1fa0700033f1e5d9bb6b09e2be063d8d68474d346e95c50f2833e09d083e0007",
    "products.rda": "a80c6df33623b4af296ae9f317a6647e369db7e8ce7e7baed0e1bf44b9d979e5",
}
MIN_HOUSEHOLDS = 1000
MIN_PL_TRIERS = 100
MIN_REPEAT_RATIO = 0.85


def download(raw):
    raw.mkdir(parents=True, exist_ok=True)
    for name, checksum in FILES.items():
        path = raw / name
        if not path.exists():
            urllib.request.urlretrieve(BASE + name, path)
        if hashlib.sha256(path.read_bytes()).hexdigest() != checksum:
            raise ValueError(f"Checksum mismatch for {name}")


def to_parquet(raw, curated):
    curated.mkdir(parents=True, exist_ok=True)
    transactions = pyreadr.read_r(raw / "transactions.rds")[None]
    products = pyreadr.read_r(raw / "products.rda")["products"]
    products["brand"] = products["brand"].astype(str)
    if len(transactions) != 1_469_307 or products["product_id"].duplicated().any():
        raise ValueError("Unexpected source shape")
    transactions.to_parquet(curated / "transactions.parquet", index=False)
    products.to_parquet(curated / "products.parquet", index=False)


def score(curated, results):
    results.mkdir(exist_ok=True)
    con = duckdb.connect()
    for table in ("transactions", "products"):
        con.execute(f"CREATE VIEW {table} AS SELECT * FROM read_parquet('{curated / table}.parquet')")
    card = con.execute((ROOT / "sql/category_scorecard.sql").read_text()).df()
    overall_share = card["pl_spend"].sum() / card["spend"].sum()
    card["repeat_ratio"] = (card["pl_repeat"] / card["nb_repeat"]).round(4)
    card["screened"] = ((card["households"] >= MIN_HOUSEHOLDS)
                        & (card["pl_triers"] >= MIN_PL_TRIERS)).fillna(False).astype(bool)
    card["flagged"] = (card["screened"] & (card["pl_share"] < overall_share)
                       & (card["repeat_ratio"] >= MIN_REPEAT_RATIO)).fillna(False).astype(bool)
    card.to_csv(results / "category_scorecard.csv", index=False)
    card[card["flagged"]].to_csv(results / "opportunities.csv", index=False)

    screened = card[card["screened"]]
    rank_corr = screened["pl_share"].rank().corr(screened["repeat_ratio"].rank())
    audit = dict(
        source_commit=COMMIT,
        categories=len(card),
        screened_categories=int(card["screened"].sum()),
        flagged_categories=int(card["flagged"].sum()),
        spend_in_scope=round(float(card["spend"].sum()), 2),
        overall_pl_share=round(float(overall_share), 4),
        share_vs_repeat_ratio_rank_corr=round(float(rank_corr), 3),
        rules=dict(min_households=MIN_HOUSEHOLDS, min_pl_triers=MIN_PL_TRIERS,
                   pl_share_below="overall", min_repeat_ratio=MIN_REPEAT_RATIO),
    )
    (results / "audit.json").write_text(json.dumps(audit, indent=2) + "\n")
    print(json.dumps(audit, indent=2))
    return card


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=ROOT / "data")
    args = parser.parse_args()
    download(args.data / "raw")
    to_parquet(args.data / "raw", args.data / "curated")
    score(args.data / "curated", ROOT / "results")
