"""Shared publication calendar, membership and ranking rules."""

from datetime import date

import pandas as pd

from hybrids import UNKNOWN

SCOPE = "Switzerland and Liechtenstein"
MEASURES = {
    "bev": {"BEV"},
    "plugin": {"BEV", "PHEV", "Diesel PHEV"},
    "ev_broad": {"BEV", "PHEV", "Diesel PHEV", "Hydrogen"},
}
LABELS = {
    "bev": "Fully electric (BEV)",
    "plugin": "Plug-in (BEV + PHEV)",
    "ev_broad": "Plug-in and hydrogen",
}


def settled_month(source):
    day = date.fromisoformat(source)
    return pd.Period(day, freq="M") - (1 if day.day >= 16 else 2)


def latest_complete_month(metadata):
    if metadata.get("settled_through"):
        return pd.Period(metadata["settled_through"], freq="M")
    if metadata.get("data_date"):
        return settled_month(metadata["data_date"])
    return None


def shares(counts, total):
    result = {}
    for name, members in MEASURES.items():
        n = int(sum(counts.get(f, 0) for f in members))
        result[name] = dict(
            label=LABELS[name], members=sorted(members), count=n, share=n / total if total else None
        )
    upper = result["plugin"]["count"] + int(counts.get(UNKNOWN, 0))
    result["plugin"]["upper"] = upper / total if total else None
    return result


def rank_brands(counts):
    table = counts.rename("count").rename_axis("brand").reset_index()
    table = table[table["count"] > 0].copy()
    table["rank"] = table["count"].rank(method="min", ascending=False).astype(int)
    table["tied"] = table["rank"].duplicated(keep=False)
    table["share"] = table["count"] / table["count"].sum()
    return table.sort_values(["rank", "brand"])
