"""Seasonal forecasts are tested against independent historical examples."""

import pandas as pd
import pytest
import project


def history():
    return pd.DataFrame(
        [
            (year, month, (20 if month == 12 and year == 2017 else 10))
            for year in range(2016, 2026)
            for month in range(1, 13)
        ],
        columns=["year", "month", "count"],
    )


def test_walk_forward():
    df = history()
    errors = project.backtest(df, 11)
    assert errors[2017] == pytest.approx(120 / 130 - 1)
    assert 2020 not in errors and 2021 not in errors
    df.loc[df.year >= 2018, "count"] *= 30
    assert project.backtest(df, 11)[2017] == errors[2017]


def test_cutoff_and_range():
    rows = history()
    result = project.forecast(rows, {"data_date": "2025-12-16"})
    assert result["complete_months"] == 11
    assert result["ytd_actual"] == 110
    assert result["max_error"] == pytest.approx(10 / 130)
    assert max(map(int, result["errors"])) == 2024
    rows.loc[(rows.year == 2025) & (rows.month == 12), "count"] = 777
    assert project.forecast(rows, {"data_date": "2025-12-16"}) == result


@pytest.mark.parametrize("source", ["2025-01-01", "2025-02-16", "2019-09-16"])
def test_insufficient_history(source):
    assert project.forecast(history(), {"data_date": source})["projection"] is None


def test_gap():
    assert project.forecast(history().drop(index=108), {"data_date": "2025-12-16"})["projection"] is None
