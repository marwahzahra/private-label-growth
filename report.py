"""Render the README chart and the Excel scenario workbook from the scorecard."""
import json
from pathlib import Path

import matplotlib
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"
card = pd.read_csv(RESULTS / "category_scorecard.csv")
audit = json.loads((RESULTS / "audit.json").read_text())
screened = card[card["screened"]]
flagged = card[card["flagged"]]


def chart():
    fig, ax = plt.subplots(figsize=(9, 5.5), dpi=150)
    rest = screened[~screened["flagged"]]
    ax.scatter(rest["pl_share"] * 100, rest["repeat_ratio"], s=rest["spend"] / 600,
               color="#9aa5b1", alpha=0.6, label="Other categories bought by 1,000+ households")
    ax.scatter(flagged["pl_share"] * 100, flagged["repeat_ratio"], s=flagged["spend"] / 600,
               color="#c2410c", label="Growth candidates")
    # Candidates sit close together; fan labels out around them.
    offsets = {"FRZN BREAKFAST FOODS": (-60, 28), "FROZEN PIE/DESSERTS": (-70, -28),
               "BATH TISSUES": (40, -45), "MISC. DAIRY": (35, 30)}
    for _, row in flagged.iterrows():
        dx, dy = offsets.get(row["product_category"], (0, 25))
        ax.annotate(row["product_category"].title(), (row["pl_share"] * 100, row["repeat_ratio"]),
                    xytext=(dx, dy), textcoords="offset points", fontsize=8, color="#7c2d12",
                    ha="center", arrowprops=dict(arrowstyle="-", color="#c2410c", lw=0.6),
                    bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="none", alpha=0.85))
    ax.axvline(audit["overall_pl_share"] * 100, color="#334155", lw=0.8, ls="--")
    ax.axhline(audit["rules"]["min_repeat_ratio"], color="#334155", lw=0.8, ls="--")
    ax.set_xlabel("Private-label share of category spend (%)")
    ax.set_ylabel("Private-label repeat rate ÷ national-brand repeat rate")
    ax.set_title("Private label holds share where shoppers come back to it", loc="left", fontsize=12)
    legend = ax.legend(loc="upper left", fontsize=8, frameon=False)
    for handle in legend.legend_handles:
        handle.set_sizes([30])
    ax.text(0.99, 0.02, "Dot size = category spend. Dashed lines: overall private-label share and the 0.85 repeat cutoff.",
            transform=ax.transAxes, ha="right", fontsize=7, color="#475569")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(RESULTS / "share-vs-repeat.png")


def workbook():
    wb = Workbook()
    bold = Font(bold=True)
    entry = PatternFill("solid", fgColor="FFF2CC")

    ws = wb.active
    ws.title = "Scenario"
    ws["A1"] = "Private-label share gain scenario (Complete Journey households, one year)"
    ws["A1"].font = Font(bold=True, size=12)
    ws["A3"] = "Share-point gain (edit)"
    ws["B3"] = 0.05
    ws["B3"].number_format = "0.0%"
    ws["B3"].fill = entry
    headers = ["Category", "Spend ($)", "Private-label spend ($)", "Current share",
               "New share", "Spend moved to private label ($)", "Private-label price index"]
    for col, name in enumerate(headers, 1):
        ws.cell(row=5, column=col, value=name).font = bold
    first = 6
    for i, (_, row) in enumerate(flagged.iterrows()):
        r = first + i
        ws.cell(row=r, column=1, value=row["product_category"].title())
        ws.cell(row=r, column=2, value=row["spend"]).number_format = "#,##0"
        ws.cell(row=r, column=3, value=row["pl_spend"]).number_format = "#,##0"
        ws.cell(row=r, column=4, value=f"=C{r}/B{r}").number_format = "0.0%"
        ws.cell(row=r, column=5, value=f"=MIN(1,D{r}+$B$3)").number_format = "0.0%"
        ws.cell(row=r, column=6, value=f"=(E{r}-D{r})*B{r}").number_format = "#,##0"
        ws.cell(row=r, column=7, value=row["pl_price_index"]).number_format = "0.00"
    last = first + len(flagged) - 1
    total = last + 1
    ws.cell(row=total, column=1, value="Total").font = bold
    for col in (2, 3, 6):
        letter = get_column_letter(col)
        cell = ws.cell(row=total, column=col, value=f"=SUM({letter}{first}:{letter}{last})")
        cell.number_format = "#,##0"
        cell.font = bold
    ws.cell(row=total, column=4, value=f"=C{total}/B{total}").number_format = "0.0%"
    ws.cell(row=total + 2, column=1,
            value="Spend is in-sample for the study's 2,469 households; it is not scaled to a store or chain. "
                  "The scenario moves spend between brands at current prices and does not estimate margin.")
    for col, width in zip("ABCDEFG", (26, 12, 22, 14, 12, 30, 24)):
        ws.column_dimensions[col].width = width

    sc = wb.create_sheet("Scorecard")
    cols = ["department", "product_category", "households", "spend", "pl_share", "pl_triers",
            "pl_repeat", "nb_repeat", "repeat_ratio", "pl_price_index", "flagged"]
    for col, name in enumerate(cols, 1):
        sc.cell(row=1, column=col, value=name).font = bold
    for r, row in enumerate(screened[cols].itertuples(index=False), 2):
        for col, value in enumerate(row, 1):
            sc.cell(row=r, column=col, value=bool(value) if cols[col - 1] == "flagged" else value)
    sc.auto_filter.ref = f"A1:{get_column_letter(len(cols))}{len(screened) + 1}"
    sc.freeze_panes = "A2"
    wb.save(RESULTS / "private_label_scenario.xlsx")


if __name__ == "__main__":
    chart()
    workbook()
    print("Wrote chart and workbook to", RESULTS)
