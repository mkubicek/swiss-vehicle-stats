"""Publication invariants checked on a clean build before replacing any CSV."""

import json

import pandas as pd

from hybrids import UNKNOWN
from metrics import settled_month

KEYS = {
    "monthly_totals": "year month",
    "brand_by_year": "year brand",
    "brand_totals": "brand",
    "color_totals": "color",
    "drive_by_month": "year month drive",
    "fuel_by_month": "year month fuel_type",
    "model_by_month": "year month model_id brand",
    "model_names_audit": "brand model Typ1",
    "unnamed_by_month": "year month",
    "brand_powertrain_by_month": "year month brand powertrain",
    "brand_bev_by_month": "year month brand",
    "brand_canton_bev": "year month brand canton",
    "canton_ev_by_month": "year month canton",
    "hybrid_resolution": "year month fuel method",
}
YM = ["year", "month"]


def check_release(directory, previous=None):
    meta = json.loads((directory / "metadata.json").read_text())
    end = settled_month(meta["data_date"])
    if str(end) != meta["settled_through"]:
        raise ValueError("Inconsistent settlement date")
    expected = pd.period_range("2016-01", end, freq="M")
    tables = {}
    for name, key in KEYS.items():
        df = pd.read_csv(directory / f"{name}.csv", keep_default_na=False)
        if df.duplicated(key.split()).any():
            raise ValueError(f"{name}: duplicate key")
        for col in set(df) & {"count", "total_count", "bev_count", "ev_count", "year", "month"}:
            if not df.empty and (not pd.api.types.is_integer_dtype(df[col]) or (df[col] < 0).any()):
                raise ValueError(f"{name}: invalid {col}")
        if "month" in df and not df.empty:
            if not df.month.between(1, 12).all():
                raise ValueError(f"{name}: invalid month")
            periods = pd.PeriodIndex.from_fields(year=df.year, month=df.month, freq="M")
            if not periods.isin(expected).all():
                raise ValueError(f"{name}: outside publication calendar")
            if name != "unnamed_by_month" and not expected.isin(periods).all():
                raise ValueError(f"{name}: missing month")
        if df.empty and name != "unnamed_by_month":
            raise ValueError(f"{name}: empty table")
        tables[name] = df

    def compare(a, b, label):
        delta = a.subtract(b, fill_value=0)
        if delta.ne(0).any():
            raise ValueError(f"{label}: inconsistent counts {delta[delta != 0].head().to_dict()}")

    totals = tables["monthly_totals"].set_index(YM)["count"]
    for k in ("drive_by_month", "brand_powertrain_by_month", "fuel_by_month"):
        compare(totals, tables[k].groupby(YM)["count"].sum(), k)
    models = tables["model_by_month"].groupby(YM)["count"].sum()
    unnamed = tables["unnamed_by_month"].set_index(YM)["count"]
    compare(totals, models.add(unnamed, fill_value=0), "models")
    audit = tables["model_names_audit"]
    recent = tables["model_by_month"]
    cutoff = end.year * 12 + end.month - 12
    recent = recent[recent.year * 12 + recent.month > cutoff]
    # The raw-name audit retains original brands, while the model table folds
    # some brands (e.g. Mercedes-AMG). Compare the common canonical model IDs.
    by_id = audit.groupby(audit.model.str.upper())["count"].sum()
    compare(recent.groupby("model_id")["count"].sum(), by_id.drop("", errors="ignore"), "model audit")
    if by_id.get("", 0) != totals.sort_index().tail(12).sum() - recent["count"].sum():
        raise ValueError("Unnamed count differs from model audit")
    fuel = tables["fuel_by_month"].rename(columns={"fuel_type": "fuel"})
    hybrid = fuel[fuel.fuel.isin(["PHEV", "Diesel PHEV", "Hybrid (Diesel)", "Hybrid (Petrol)", UNKNOWN])]
    compare(
        hybrid.set_index(YM + ["fuel"])["count"],
        tables["hybrid_resolution"].groupby(YM + ["fuel"])["count"].sum(),
        "hybrid evidence",
    )
    brands = tables["brand_powertrain_by_month"].rename(columns={"powertrain": "fuel"})
    compare(fuel.set_index(YM + ["fuel"])["count"], brands.groupby(YM + ["fuel"])["count"].sum(), "fuels")
    for k, keys in [("brand_by_year", ["year", "brand"]), ("brand_totals", ["brand"])]:
        compare(brands.groupby(keys)["count"].sum(), tables[k].set_index(keys)["count"], k)
    canton = tables["canton_ev_by_month"]
    if (canton.bev_count > canton.total_count).any() or not canton.bev_count.equals(canton.ev_count):
        raise ValueError("Canton BEV count out of range or alias mismatch")
    compare(totals, canton.groupby(YM).total_count.sum(), "cantons")
    bc = tables["brand_canton_bev"]
    compare(
        canton.set_index(YM + ["canton"]).bev_count,
        bc.groupby(YM + ["canton"]).bev_count.sum(),
        "canton BEV",
    )
    bev = tables["brand_bev_by_month"].set_index(YM + ["brand"]).bev_count
    compare(bev, bc.groupby(YM + ["brand"]).bev_count.sum(), "brand BEV")
    compare(bev, brands[brands.fuel == "BEV"].set_index(YM + ["brand"])["count"], "BEV fuel")
    if totals.sum() != tables["color_totals"]["count"].sum():
        raise ValueError("Color totals do not reconcile")
    warnings = set()
    if previous and (previous / "metadata.json").exists():
        old = json.loads((previous / "metadata.json").read_text())
        if meta["data_date"] < old["data_date"]:
            raise ValueError("Source date regressed")
        if old.get("settled_through"):
            prior = pd.read_csv(previous / "monthly_totals.csv").set_index(YM)["count"]
            if old["settled_through"] > str(end):
                raise ValueError("Publication month regressed")
            for (y, m), delta in ((totals - prior) / prior).items():
                if abs(delta) >= 0.005:
                    warnings.add(f"revision:{y}-{m:02d}:{delta:+.2%}")
    return warnings
