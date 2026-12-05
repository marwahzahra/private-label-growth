# Where should a grocer grow its private-label range?

*Built by Marwah Al Zahra with AI coding assistance.*

**Bath tissue is the strongest candidate.** Private label holds 15.8% of bath tissue spend, below the 21.8% average across categories. Yet shoppers who try the store brand come back almost as often as national-brand buyers: 31.9% buy it again within eight weeks, against 36.5% for national brands. Within the same product types, its median price per item is about 37% of the national-brand median. Three smaller categories pass the same screen: frozen breakfast foods, miscellaneous dairy and frozen pies and desserts.

![Private-label share against relative repeat rate for 88 widely bought categories](results/share-vs-repeat.png)

Across the 88 categories bought by at least 1,000 households, private-label share and relative repeat rate move together (Spearman rank correlation 0.90). In the 23 categories where store-brand triers return more often than national-brand triers, the median private-label share is 56.7%. In the other 65, it is 17.2%. Categories with low share but near-normal repeat are where trial is most likely to stick.

[Category scorecard](results/category_scorecard.csv) · [Four candidates](results/opportunities.csv) · [Scenario workbook](results/private_label_scenario.xlsx) · [Audit](results/audit.json)

## Data

The [84.51° Complete Journey](https://www.8451.com/area51/) study records one year of grocery purchases (2017) by 2,469 households: 1,469,307 receipt lines, with each product marked as private or national brand. This project uses the CC0-licensed copy in the [completejourney](https://github.com/bradleyboehmke/completejourney) package, pinned to one commit and checked by SHA-256.

The analysis covers everyday departments: grocery, produce, meat, packaged meat, deli, pastry, seafood, drug and general merchandise, and nutrition. Fuel, coupons and miscellaneous lines are excluded, as are lines with zero quantity or sales. That leaves $4.10M of spend across 295 categories.

## Method

The scorecard is one SQL query, [`sql/category_scorecard.sql`](sql/category_scorecard.sql), run in DuckDB over Parquet files.

- **Private-label share**: private-label spend divided by category spend.
- **Repeat rate**: a household's first purchase of a brand type (private or national) in a category, if made by November 5, 2017, leaving eight weeks of follow-up. A repeat is another purchase of the same brand type in that category within 56 days. Window functions (`ROW_NUMBER`, `LEAD`) order each household's trips.
- **Relative repeat rate**: private-label repeat rate divided by national-brand repeat rate.
- **Price index**: median private-label price per item divided by the national-brand median, compared within product type and weighted by spend.

A category is a **growth candidate** if at least 1,000 households bought it, at least 100 households tried its private label, its private-label share is below the 21.8% average, and its relative repeat rate is at least 0.85. The thresholds are explicit analytical choices.

[`verify.py`](verify.py) recomputes spend, reach, share and both repeat rates for all 295 categories in pandas, without SQL. Every value matches the scorecard.

The [scenario workbook](results/private_label_scenario.xlsx) lets you enter a share-point gain for the four candidates. A five-point gain moves about $3,700 of the panel's annual spend to private label. That figure covers the study households only and does not estimate margin.

## Limits

- The relationship between share and repeat is an association. Either can drive the other.
- National-brand repeat counts a return to any national brand, which favors national brands. The 0.85 cutoff allows for this.
- The price index compares prices per item, not per ounce or sheet. Package sizes differ.
- The households are a panel from one retailer and one year. Results describe this panel, not a chain.

## Reproduce

Use Python 3.11 or newer.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python pipeline.py
python verify.py
python report.py
```

`results/category_scorecard.csv` is ready to load into Tableau.
