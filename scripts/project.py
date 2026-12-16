"""Seasonal forecast with a descriptive range from earlier forecast errors."""

import json
from datetime import date
from pathlib import Path

from metrics import latest_complete_month
import pandas as pd

DATA_DIR = Path(__file__).resolve().parents[1] / "data" / "processed"
EXCLUDED_YEARS = {2020, 2021}


def factors(df, cutoff):
    years = df.pivot(index="year", columns="month", values="count")
    years = years.reindex(columns=range(1, 13)).dropna()
    years = years[~years.index.isin(EXCLUDED_YEARS)]
    ytd = years.loc[:, :cutoff].sum(axis=1)
    return (years.sum(axis=1) / ytd[ytd > 0]).dropna().sort_index()


def backtest(df, cutoff):
    """Each target's final count is used for scoring only."""
    ratios = factors(df, cutoff)
    predicted = ratios.expanding().mean().shift(1)
    return (predicted / ratios - 1).dropna().to_dict()


def forecast(df, meta):
    end = latest_complete_month(meta)
    if end is None or end.year != date.fromisoformat(meta["data_date"]).year or end.month < 2:
        return dict(projection=None, reason="Need two settled months in the source year")
    current = df[(df.year == end.year) & (df.month <= end.month)]
    if sorted(current.month) != list(range(1, end.month + 1)):
        return dict(projection=None, reason="Incomplete year-to-date series")
    prior = df[df.year < end.year]
    errors = backtest(prior, end.month)
    if len(errors) < 3:
        return dict(projection=None, reason="Need three earlier forecast errors")
    ratios = factors(prior, end.month)
    actual = int(current["count"].sum())
    prediction = actual * ratios.mean()
    width = max(map(abs, errors.values()))
    return dict(
        year=end.year,
        complete_months=end.month,
        data_date=meta["data_date"],
        ytd_actual=actual,
        reference_years=ratios.index.tolist(),
        excluded_years=sorted(EXCLUDED_YEARS),
        errors=errors,
        max_error=width,
        projection=round(float(prediction)),
        projection_low=round(float(prediction * (1 - width))),
        projection_high=round(float(prediction * (1 + width))),
    )


def main():
    monthly = pd.read_csv(DATA_DIR / "monthly_totals.csv")
    metadata = json.loads((DATA_DIR / "metadata.json").read_text())
    result = forecast(monthly, metadata)
    (DATA_DIR / "projection.json").write_text(json.dumps(result, indent=2) + "\n")
    print(result)


if __name__ == "__main__":
    main()
