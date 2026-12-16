"""Check release integrity, then report non-blocking plausibility differences."""

from integrity import check_release
from process import BLOC_CHINA_JV, bloc
import yaml
import pandas as pd
from pathlib import Path

from process import load_mappings, owner_country_or_none

ROOT = Path(__file__).parent.parent
DATA_DIR = ROOT / "data" / "processed"
REFERENCE_FILE = ROOT / "reference.yaml"
WARNINGS_FILE = ROOT / "warnings.log"

MONTHLY_MIN = 5000
MONTHLY_MAX = 45000
MOM_SPIKE = 0.50

# Any brand contributing at least this many BEV registrations in the trailing
# 12 months must carry a brand_owner_country mapping (owner_country watch).
OWNER_COUNTRY_MIN_BEV = 20


def load_reference() -> dict:
    if not REFERENCE_FILE.exists():
        return {}
    with open(REFERENCE_FILE) as f:
        return yaml.safe_load(f) or {}


def check_annual_reference(monthly, fuel, ref):
    warnings = []
    for year, rows in monthly.groupby("year"):
        if set(rows.month) != set(range(1, 13)):
            continue
        if year not in ref:
            warnings.append(f"plausibility:{year}: reference missing")
            continue
        counts = fuel[fuel.year == year].groupby("fuel_type")["count"].sum()
        actual = {
            "total": rows["count"].sum(),
            "bev": counts.get("BEV", 0),
            "phev": counts.get("PHEV", 0) + counts.get("Diesel PHEV", 0),
            "hev": counts.get("Hybrid (Petrol)", 0) + counts.get("Hybrid (Diesel)", 0),
        }
        for key, n in actual.items():
            target = ref[year].get(key)
            if target is None and key in ref[year]:
                continue
            if not target:
                warnings.append(f"plausibility:{year}:{key}: reference missing")
                continue
            difference = (n - target) / target
            if abs(difference) > (0.005 if key in {"total", "bev"} else 0.02):
                warnings.append(
                    f"plausibility:{year}:{key}: ASTRA={n:,} vs auto.swiss={target:,} ({difference:+.2%})"
                )
    return warnings


def check_monthly_range(monthly: pd.DataFrame) -> list[str]:
    """Flag months outside expected range."""
    warnings = []
    for _, row in monthly.iterrows():
        year, month, count = int(row["year"]), int(row["month"]), int(row["count"])
        if count < MONTHLY_MIN:
            warnings.append(
                f"plausibility:monthly_range:{year}-{month:02d}: {count:,.0f} below minimum {MONTHLY_MIN:,.0f}"
            )
        elif count > MONTHLY_MAX:
            warnings.append(
                f"plausibility:monthly_range:{year}-{month:02d}: {count:,.0f} above maximum {MONTHLY_MAX:,.0f}"
            )
    return warnings


def check_yoy_spikes(monthly: pd.DataFrame) -> list[str]:
    """Flag suspicious month-over-month spikes (skip COVID years)."""
    warnings = []
    skip_years = {2020, 2021}
    monthly_sorted = monthly.sort_values(["year", "month"])
    prev_count = None
    for _, row in monthly_sorted.iterrows():
        year, month, count = int(row["year"]), int(row["month"]), int(row["count"])
        if prev_count is not None and prev_count > 0 and year not in skip_years:
            change = abs(count - prev_count) / prev_count
            if change > MOM_SPIKE:
                warnings.append(
                    f"plausibility:mom_spike:{year}-{month:02d}: {count:,.0f} vs prev {prev_count:,.0f} "
                    f"(change={change:.0%}, threshold={MOM_SPIKE:.0%})"
                )
        prev_count = count
    return warnings


def check_owner_country_completeness() -> list[str]:
    """Flag active BEV brands with no brand_owner_country mapping.

    Any brand contributing ≥ OWNER_COUNTRY_MIN_BEV BEV registrations in the
    trailing 12 months without an owner_country entry is surfaced as
    ``owner_country:<brand>:<count>`` (mirrors the model_segment watch). This is
    the maintenance signal for new market entrants — expected to be Chinese
    brands — so their ownership bloc gets classified before the charts run.
    """
    warnings = []
    path = DATA_DIR / "brand_bev_by_month.csv"
    if not path.exists():
        return warnings
    df = pd.read_csv(path)
    if df.empty:
        return warnings

    mappings = load_mappings()
    latest_year = int(df["year"].max())
    latest_month = int(df[df["year"] == latest_year]["month"].max())
    window = set()
    y, m = latest_year, latest_month
    for _ in range(12):
        window.add((y, m))
        m -= 1
        if m == 0:
            m, y = 12, y - 1

    df = df[[(int(yr), int(mo)) in window for yr, mo in zip(df["year"], df["month"])]]
    t12 = df.groupby("brand")["bev_count"].sum()
    for brand, count in t12.items():
        if (
            count >= OWNER_COUNTRY_MIN_BEV
            and owner_country_or_none(brand, mappings) is None
            and bloc(brand, mappings) != BLOC_CHINA_JV
        ):
            warnings.append(f"owner_country:{brand}:{int(count)}")
    return warnings


def main():
    check_release(DATA_DIR)
    monthly = pd.read_csv(DATA_DIR / "monthly_totals.csv")
    fuel = pd.read_csv(DATA_DIR / "fuel_by_month.csv")
    warnings = check_annual_reference(monthly, fuel, load_reference())
    warnings += check_monthly_range(monthly) + check_yoy_spikes(monthly)
    warnings += check_owner_country_completeness()
    if WARNINGS_FILE.exists():
        warnings.extend(
            line
            for line in WARNINGS_FILE.read_text().splitlines()
            if line.startswith(
                ("unmapped:", "revision:", "plausibility:over_", "plausibility:vehicle_type_")
            )
        )
    warnings = sorted(set(warnings))
    WARNINGS_FILE.write_text(
        "# Source, classification and plausibility warnings\n" + "".join(line + "\n" for line in warnings)
    )
    for message in warnings:
        print(f"::warning::{message}")
    print(f"Release integrity verified. {len(warnings)} warnings.")


if __name__ == "__main__":
    main()
