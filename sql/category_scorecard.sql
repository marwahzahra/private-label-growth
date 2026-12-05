-- One row per product category: spend, private-label share, repeat behavior and price gap.
WITH lines AS (
    SELECT t.household_id, t.basket_id, t.product_id, t.quantity, t.sales_value,
           t.transaction_timestamp AS ts, p.department, p.product_category, p.product_type, p.brand
    FROM transactions t
    JOIN products p USING (product_id)
    WHERE p.department IN ('GROCERY', 'PRODUCE', 'MEAT', 'MEAT-PCKGD', 'DELI', 'PASTRY',
                           'SEAFOOD-PCKGD', 'SEAFOOD', 'DRUG GM', 'NUTRITION')
      AND p.product_category IS NOT NULL
      AND t.quantity > 0 AND t.sales_value > 0
),
-- One row per household, category, brand type and basket, so multiple units in a trip count once.
trips AS (
    SELECT household_id, department, product_category, brand, basket_id, MIN(ts) AS ts
    FROM lines
    GROUP BY ALL
),
ordered AS (
    SELECT *,
           ROW_NUMBER() OVER w AS trip_no,
           LEAD(ts) OVER w AS next_ts
    FROM trips
    WINDOW w AS (PARTITION BY household_id, department, product_category, brand ORDER BY ts, basket_id)
),
-- A trier's first purchase must leave a full 8-week follow-up before the data ends on 2018-01-01.
first_trips AS (
    SELECT department, product_category, brand,
           COUNT(*) AS triers,
           SUM(CASE WHEN next_ts <= ts + INTERVAL 56 DAY THEN 1 ELSE 0 END) AS repeaters
    FROM ordered
    WHERE trip_no = 1 AND ts < TIMESTAMP '2017-11-06'
    GROUP BY ALL
),
repeat_rates AS (
    SELECT department, product_category,
           MAX(CASE WHEN brand = 'Private' THEN triers END) AS pl_triers,
           MAX(CASE WHEN brand = 'Private' THEN repeaters * 1.0 / triers END) AS pl_repeat,
           MAX(CASE WHEN brand = 'National' THEN repeaters * 1.0 / triers END) AS nb_repeat
    FROM first_trips
    GROUP BY ALL
),
-- Price gap is compared within product type, where items are most alike, then weighted by spend.
type_prices AS (
    SELECT department, product_category, product_type,
           MEDIAN(CASE WHEN brand = 'Private' THEN sales_value / quantity END) AS pl_price,
           MEDIAN(CASE WHEN brand = 'National' THEN sales_value / quantity END) AS nb_price,
           SUM(sales_value) AS spend
    FROM lines
    WHERE product_type IS NOT NULL
    GROUP BY ALL
),
price_index AS (
    SELECT department, product_category,
           SUM(spend * pl_price / nb_price) / SUM(spend) AS pl_price_index
    FROM type_prices
    WHERE pl_price IS NOT NULL AND nb_price IS NOT NULL
    GROUP BY ALL
),
category_spend AS (
    SELECT department, product_category,
           SUM(sales_value) AS spend,
           SUM(CASE WHEN brand = 'Private' THEN sales_value ELSE 0 END) AS pl_spend,
           COUNT(DISTINCT household_id) AS households
    FROM lines
    GROUP BY ALL
)
SELECT c.department, c.product_category, c.households,
       ROUND(c.spend, 2) AS spend,
       ROUND(c.pl_spend, 2) AS pl_spend,
       ROUND(c.pl_spend / c.spend, 4) AS pl_share,
       r.pl_triers,
       ROUND(r.pl_repeat, 4) AS pl_repeat,
       ROUND(r.nb_repeat, 4) AS nb_repeat,
       ROUND(pi.pl_price_index, 3) AS pl_price_index
FROM category_spend c
LEFT JOIN repeat_rates r USING (department, product_category)
LEFT JOIN price_index pi USING (department, product_category)
ORDER BY c.spend DESC, c.department, c.product_category
