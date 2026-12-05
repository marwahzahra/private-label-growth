"""Recompute the scorecard's share, reach and repeat columns in pandas and compare them to the SQL output."""
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
DEPARTMENTS = {"GROCERY", "PRODUCE", "MEAT", "MEAT-PCKGD", "DELI", "PASTRY",
               "SEAFOOD-PCKGD", "SEAFOOD", "DRUG GM", "NUTRITION"}
KEYS = ["department", "product_category"]

t = pd.read_parquet(ROOT / "data/curated/transactions.parquet")
p = pd.read_parquet(ROOT / "data/curated/products.parquet")
lines = t.merge(p, on="product_id")
lines = lines[lines["department"].isin(DEPARTMENTS) & lines["product_category"].notna()
              & (lines["quantity"] > 0) & (lines["sales_value"] > 0)]

spend = lines.groupby(KEYS).agg(spend=("sales_value", "sum"), households=("household_id", "nunique"))
pl = lines[lines["brand"] == "Private"].groupby(KEYS)["sales_value"].sum()
spend["pl_share"] = (pl.reindex(spend.index).fillna(0) / spend["spend"]).round(4)

trips = (lines.groupby(["household_id", *KEYS, "brand", "basket_id"])["transaction_timestamp"]
         .min().rename("ts").reset_index()
         .sort_values(["household_id", *KEYS, "brand", "ts", "basket_id"]))
group = trips.groupby(["household_id", *KEYS, "brand"])
trips["next_ts"] = group["ts"].shift(-1)
first = trips[group.cumcount() == 0]
first = first[first["ts"] < pd.Timestamp("2017-11-06")]
first = first.assign(repeat=first["next_ts"] <= first["ts"] + pd.Timedelta(days=56))
rates = first.groupby([*KEYS, "brand"])["repeat"].mean().unstack("brand").round(4)
rates.columns = [f"{'pl' if c == 'Private' else 'nb'}_repeat_check" for c in rates.columns]

card = pd.read_csv(ROOT / "results/category_scorecard.csv").set_index(KEYS)
check = card.join(spend.add_suffix("_check")).join(rates)
problems = {
    "spend": (check["spend"] - check["spend_check"]).abs().gt(0.01).sum(),
    "households": (check["households"] != check["households_check"]).sum(),
    "pl_share": (check["pl_share"] - check["pl_share_check"]).abs().gt(1e-4).sum(),
    "pl_repeat": (check["pl_repeat"].fillna(-1) - check["pl_repeat_check"].fillna(-1)).abs().gt(1e-4).sum(),
    "nb_repeat": (check["nb_repeat"].fillna(-1) - check["nb_repeat_check"].fillna(-1)).abs().gt(1e-4).sum(),
}
print(f"Checked {len(check)} categories:", problems)
if any(problems.values()):
    raise SystemExit("Mismatch between SQL scorecard and pandas recomputation")
print("All columns match.")
