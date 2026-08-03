"""Generates ml/notebooks/01_eda.ipynb programmatically (kept reproducible /
scriptable rather than hand-edited) and exports key figures to docs/figures/.
Run: python ml/notebooks/build_eda.py
"""

import pathlib

import nbformat as nbf

nb = nbf.v4.new_notebook()
cells = []

cells.append(
    nbf.v4.new_markdown_cell(
        "# EDA: International Football Results\n\n"
        "Explores match volume, goal distributions, home advantage, and the "
        "independent-Poisson draw-rate gap that motivates the Dixon-Coles "
        "correction used in the model."
    )
)

cells.append(
    nbf.v4.new_code_cell(
        """import sys
sys.path.insert(0, "../..")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import poisson

from ml.data.ingest import load_or_build

plt.rcParams["figure.figsize"] = (9, 5)
matches = load_or_build()
print(f"{len(matches):,} matches, {matches.date.min().date()} to {matches.date.max().date()}")
matches.head()"""
    )
)

cells.append(nbf.v4.new_markdown_cell("## Match volume per decade"))
cells.append(
    nbf.v4.new_code_cell(
        """matches["decade"] = (matches.date.dt.year // 10) * 10
by_decade = matches.groupby("decade").size()
ax = by_decade.plot(kind="bar", color="#1b4332")
ax.set_title("International matches per decade")
ax.set_ylabel("matches")
plt.tight_layout()
plt.savefig("../../docs/figures/matches_per_decade.png", dpi=150)
plt.show()"""
    )
)

cells.append(
    nbf.v4.new_markdown_cell(
        "## Goal distribution vs independent Poisson\n\n"
        "This is the key chart: it compares the empirical distribution of home "
        "and away goals against a Poisson distribution fit to the same means, "
        "and shows where an *independent* Poisson model over- or under-predicts "
        "specific scorelines -- particularly draws and 0-0, which it "
        "under-predicts. This gap is exactly what the Dixon-Coles tau "
        "correction (ml/models/dixon_coles.py) is built to fix."
    )
)
cells.append(
    nbf.v4.new_code_cell(
        """home_mean = matches.home_score.mean()
away_mean = matches.away_score.mean()

max_goals = 8
x = np.arange(0, max_goals + 1)

fig, axes = plt.subplots(1, 2, figsize=(12, 5))
for ax, col, mean, label in [
    (axes[0], "home_score", home_mean, "Home"),
    (axes[1], "away_score", away_mean, "Away"),
]:
    empirical = matches[col].clip(upper=max_goals).value_counts(normalize=True).sort_index()
    empirical = empirical.reindex(x, fill_value=0)
    fitted = poisson.pmf(x, mean)
    width = 0.4
    ax.bar(x - width/2, empirical, width, label="Empirical", color="#1b4332")
    ax.bar(x + width/2, fitted, width, label=f"Poisson(mean={mean:.2f})", color="#95d5b2")
    ax.set_title(f"{label} goals: empirical vs Poisson")
    ax.set_xlabel("goals")
    ax.legend()
plt.tight_layout()
plt.savefig("../../docs/figures/goals_vs_poisson.png", dpi=150)
plt.show()"""
    )
)

cells.append(
    nbf.v4.new_code_cell(
        """# Draw rate: empirical vs what INDEPENDENT Poisson(home_mean) x Poisson(away_mean)
# would imply. This is the number that justifies Dixon-Coles.
empirical_draw_rate = (matches.home_score == matches.away_score).mean()

home_pmf = poisson.pmf(x, home_mean)
away_pmf = poisson.pmf(x, away_mean)
implied_draw_rate = sum(home_pmf[i] * away_pmf[i] for i in range(len(x)))

empirical_00_rate = ((matches.home_score == 0) & (matches.away_score == 0)).mean()
implied_00_rate = home_pmf[0] * away_pmf[0]

print(f"Empirical draw rate:        {empirical_draw_rate:.4f}")
print(f"Independent-Poisson implied: {implied_draw_rate:.4f}")
print(f"Gap: {empirical_draw_rate - implied_draw_rate:+.4f}\\n")
print(f"Empirical 0-0 rate:          {empirical_00_rate:.4f}")
print(f"Independent-Poisson implied: {implied_00_rate:.4f}")
print(f"Gap: {empirical_00_rate - implied_00_rate:+.4f}")"""
    )
)

cells.append(nbf.v4.new_markdown_cell("## Home advantage over time"))
cells.append(
    nbf.v4.new_code_cell(
        """non_neutral = matches[~matches.is_neutral].copy()
non_neutral["goal_diff"] = non_neutral.home_score - non_neutral.away_score
non_neutral["decade"] = (non_neutral.date.dt.year // 10) * 10

home_adv = non_neutral.groupby("decade").goal_diff.mean()
ax = home_adv.plot(marker="o", color="#1b4332")
ax.axhline(0, color="gray", linewidth=0.8)
ax.set_title("Mean home goal difference by decade (non-neutral venues)")
ax.set_ylabel("home goals - away goals")
plt.tight_layout()
plt.savefig("../../docs/figures/home_advantage_over_time.png", dpi=150)
plt.show()

print("Neutral venue matches:", matches.is_neutral.sum())
print("Non-neutral mean goal diff:", non_neutral.goal_diff.mean().round(3))
neutral_diff = (matches[matches.is_neutral].home_score - matches[matches.is_neutral].away_score).mean()
print("Neutral mean goal diff:    ", round(neutral_diff, 3))"""
    )
)

cells.append(nbf.v4.new_markdown_cell("## Friendly vs competitive: outcome variance"))
cells.append(
    nbf.v4.new_code_cell(
        """matches["goal_diff_abs"] = (matches.home_score - matches.away_score).abs()
variance_by_tier = matches.groupby("tier").goal_diff_abs.agg(["mean", "std", "count"])
variance_by_tier"""
    )
)

nb["cells"] = cells
nb["metadata"] = {
    "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
    "language_info": {"name": "python", "version": "3.10"},
}

out = pathlib.Path(__file__).parent / "01_eda.ipynb"
nbf.write(nb, out)
print(f"wrote {out}")
