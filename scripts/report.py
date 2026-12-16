#!/usr/bin/env python3
"""Generate monthly delta report (MoM + YoY + YTD).

Publish the same briefing in Markdown and dashboard JSON.
"""

import json
import pandas as pd
from pathlib import Path
from metrics import shares, latest_complete_month, rank_brands, SCOPE
from hybrids import UNKNOWN
from chart import (
    display_brand,
    china_bev_share_series,
    _t12m_matrix,
    POWERTRAIN_COLLAPSE,
)
from process import load_mappings, bloc, is_china_branded, BLOC_CHINA_OWNED

ROOT = Path(__file__).parent.parent
DATA_DIR = ROOT / "data" / "processed"
REPORT_DIR = ROOT / "reports"


def load_metadata() -> dict:
    """Load metadata.json if available."""
    path = DATA_DIR / "metadata.json"
    if path.exists():
        with open(path) as f:
            return json.load(f)
    return {}


MONTH_NAMES = {
    1: "January",
    2: "February",
    3: "March",
    4: "April",
    5: "May",
    6: "June",
    7: "July",
    8: "August",
    9: "September",
    10: "October",
    11: "November",
    12: "December",
}


def china_owned_share_line(year: int, month: int, prev_year: int, prev_month: int):
    """One Headlines bullet: China-owned BEV share (T12M) + MoM delta in pp.

    Returns the markdown line, or None if brand BEV data is unavailable or the
    trailing window does not cover the target month (e.g. pre-2019 reports).
    """
    path = DATA_DIR / "brand_bev_by_month.csv"
    if not path.exists():
        return None
    df = pd.read_csv(path)
    mappings = load_mappings()
    shares = china_bev_share_series(df, mappings)
    age = year * 12 + month - df.year * 12 - df.month
    window = df[age.between(0, 11)]
    jv = window[window.brand.isin(mappings.get("brand_joint_venture", {}))].bev_count.sum()
    extra = (
        f". Smart (Mercedes–Geely joint venture) accounts for a separate {jv / window.bev_count.sum():.1%}."
        if jv
        else ""
    )
    cur = shares[(shares["year"] == year) & (shares["month"] == month)]
    if cur.empty:
        return None
    cur_owned = float(cur["owned"].iloc[0]) * 100
    prev = shares[(shares["year"] == prev_year) & (shares["month"] == prev_month)]
    if prev.empty:
        return f"- China-owned BEV share (trailing 12 months): **{cur_owned:.1f}%**{extra}"
    delta = cur_owned - float(prev["owned"].iloc[0]) * 100
    return f"- China-owned BEV share (trailing 12 months): **{cur_owned:.1f}%** ({delta:+.1f}pp MoM){extra}"


def china_bloc_rank_line(year: int, month: int):
    """One Headlines bullet: where China-owned ranks among the eight manufacturer
    blocs (T12M share), naming the current leader. Mirrors the manufacturer-bloc
    strip inside charts/china_bev_share.png. Returns None if brand BEV data is
    unavailable or the trailing window does not cover the target month.
    """
    path = DATA_DIR / "brand_bev_by_month.csv"
    if not path.exists():
        return None
    df = pd.read_csv(path)
    mappings = load_mappings()
    records = [
        (r.year, r.month, bloc(r.brand, mappings), int(r.bev_count)) for r in df.itertuples(index=False)
    ]
    months, keys, series = _t12m_matrix(records, start=(2019, 1))
    if (year, month) not in months:
        return None
    i = months.index((year, month))
    total = sum(series[k][i] for k in keys)
    if total == 0:
        return None
    if BLOC_CHINA_OWNED not in keys:
        return None
    ranked = sorted(((series[k][i] / total * 100, k) for k in keys), reverse=True)
    rank = next(n for n, (_, k) in enumerate(ranked, 1) if k == BLOC_CHINA_OWNED)
    china_share = next(s for s, k in ranked if k == BLOC_CHINA_OWNED)
    ordinal = {1: "largest", 2: "2nd-largest", 3: "3rd-largest"}.get(rank, f"{rank}th-largest")
    if rank == 1:
        return (
            f"- China-owned brands are the **largest** BEV manufacturer bloc "
            f"(**{china_share:.1f}%** of trailing-12-month registrations)"
        )
    ahead = " and ".join(f"{k} ({s:.1f}%)" for s, k in ranked[: rank - 1])
    return (
        f"- China-owned brands are the {ordinal} BEV manufacturer bloc "
        f"(**{china_share:.1f}%**), behind {ahead}"
    )


def china_branded_phev_share_line(year: int, month: int, prev_year: int, prev_month: int):
    """One Headlines bullet: PHEV share of China-branded registrations (T12M) —
    the 'second wave' indicator behind charts/china_powertrain_mix.png. Returns
    None if the powertrain file is missing (it lags the other outputs by a month
    right after release) or the window does not cover the target month.
    """
    path = DATA_DIR / "brand_powertrain_by_month.csv"
    if not path.exists():
        return None
    df = pd.read_csv(path)
    mappings = load_mappings()
    records = [
        (r.year, r.month, POWERTRAIN_COLLAPSE.get(r.powertrain, "Other"), int(r.count))
        for r in df.itertuples(index=False)
        if is_china_branded(r.brand, mappings)
    ]
    if not records:
        return None
    months, keys, series = _t12m_matrix(records, start=(2019, 1))
    if (year, month) not in months:
        return None
    i = months.index((year, month))
    total = sum(series[k][i] for k in keys)
    if total == 0:
        return None
    cur = series.get("PHEV", [0] * len(months))[i] / total * 100
    line = f"- PHEV share of China-branded registrations (trailing 12 months): **{cur:.0f}%**"
    if (prev_year, prev_month) in months:
        j = months.index((prev_year, prev_month))
        prev_total = sum(series[k][j] for k in keys)
        if prev_total:
            delta = cur - series.get("PHEV", [0] * len(months))[j] / prev_total * 100
            line += f" ({delta:+.1f}pp MoM)"
    return line


def pct_change(new: float, old: float) -> str:
    """Calculate percentage change with arrow."""
    if old == 0:
        return "N/A"
    change = (new - old) / old * 100
    arrow = "+" if change >= 0 else ""
    return f"{arrow}{change:.1f}%"


def delta_str(new: float, old: float) -> str:
    """Format absolute + percentage change."""
    diff = new - old
    pct = pct_change(new, old)
    sign = "+" if diff >= 0 else ""
    return f"{sign}{diff:,.0f} ({pct})"


def change(current, prior):
    return (current - prior) / prior if prior else None


def pct(value):
    return f"{value:.1%}" if value is not None else "N/A"


def share_text(now, old):
    if now is None:
        return "N/A"
    if old is None:
        return pct(now)
    points = (now - old) * 100
    label = "unchanged" if abs(points) < 0.05 else f"{points:+.1f} percentage points"
    return f"{pct(now)} ({label})"


def ranked_rows(current, prior):
    ranks = rank_brands(current)
    old = rank_brands(prior).set_index("brand")["rank"].to_dict()
    return [
        dict(
            brand=display_brand(row.brand),
            count=int(row.count),
            rank=int(row.rank),
            tied=bool(row.tied),
            share=float(row.share),
            previous=old.get(row.brand),
        )
        for row in ranks.itertuples()
        if row.rank <= 10
    ]


def leaders(rows):
    return [r["brand"] for r in rows if r["rank"] == 1]


def swings(deltas, group):
    labels = (
        {
            "BEV": "Fully electric cars (BEVs)",
            "PHEV": "Plug-in hybrids (PHEVs)",
            "Petrol": "Petrol cars",
            "Diesel": "Diesel cars",
            "Other": "Other fuels",
            UNKNOWN: "Hybrids of unknown plug-in status",
        }
        if group == "powertrain"
        else {}
    )
    category = "powertrain group" if group == "powertrain" else "brand"

    def side(up):
        value = (max if up else min)(deltas.values())
        if (up and value <= 0) or (not up and value >= 0):
            return f"No {category} {'gained' if up else 'lost'} registrations."
        names = [labels.get(k, k) for k, v in sorted(deltas.items()) if v == value]
        noun, direction = ("gain", "up") if up else ("decline", "down")
        plural, each = ("s", " each") if len(names) > 1 else ("", "")
        return (
            f"{' and '.join(names)} recorded the largest {noun}{plural}, {direction} {abs(value):,}{each}."
        )

    return side(True) + " " + side(False)


def briefing(year, month):
    period = pd.Period(year=year, month=month, freq="M")
    meta = load_metadata()
    end = latest_complete_month(meta)
    if end and period > end:
        raise ValueError(f"Report month {period} is not complete or settled")
    totals = pd.read_csv(DATA_DIR / "monthly_totals.csv").set_index(["year", "month"])["count"].to_dict()
    fuel = pd.read_csv(DATA_DIR / "fuel_by_month.csv")
    brands = pd.read_csv(DATA_DIR / "brand_powertrain_by_month.csv")

    def by(frame, y, key, ytd=False):
        months = frame.month <= month if ytd else frame.month == month
        return frame[(frame.year == y) & months].groupby(key)["count"].sum()

    def measures(y):
        return shares(by(fuel, y, "fuel_type").to_dict(), int(totals.get((y, month), 0)))

    total = int(totals[year, month])
    prior = totals.get((year - 1, month))
    yoy = change(total, prior)
    current = measures(year)
    previous = measures(year - 1)
    label = period.strftime("%B %Y")
    if yoy is None:
        comparison = "There is no comparable year-earlier rate."
    else:
        verb = (
            "grew"
            if yoy > 0.05
            else "edged up"
            if yoy > 0
            else "declined"
            if yoy < -0.05
            else "dipped slightly"
            if yoy < 0
            else "remained flat"
        )
        size = f" by {abs(yoy):.1%}" if yoy else ""
        comparison = f"The market {verb}{size} compared with {MONTH_NAMES[month]} {year - 1}."
    sentences = [f"{SCOPE} registered {total:,} new passenger cars in {label}. {comparison}"]
    now = by(fuel, year, "fuel_type")
    old = by(fuel, year - 1, "fuel_type")
    names = [
        "BEV",
        "PHEV",
        "Diesel PHEV",
        "Hybrid (Petrol)",
        "Hybrid (Diesel)",
        UNKNOWN,
        "Petrol",
        "Diesel",
        "Hydrogen",
        "CNG",
        "LPG",
        "Other",
    ]
    breakdown = []
    changes = {}
    for name in names + sorted((set(now.index) | set(old.index)) - set(names)):
        value = int(now.get(name, 0))
        base = int(old.get(name, 0))
        delta = value - base if prior is not None else None
        breakdown.append(
            dict(
                fuel=name,
                count=value,
                share=value / total if total else None,
                delta=delta,
                yoy=change(value, base),
            )
        )
        group = {
            "Diesel PHEV": "PHEV",
            "Hybrid (Diesel)": "Non-plug-in hybrids",
            "Hybrid (Petrol)": "Non-plug-in hybrids",
            "Hydrogen": "Other",
            "CNG": "Other",
            "LPG": "Other",
        }.get(name, name)
        if delta is not None:
            changes[group] = changes.get(group, 0) + delta
    if changes:
        sentences.append(swings(changes, "powertrain"))

    def describe(key):
        return share_text(current[key]["share"], previous[key]["share"])

    upper = current["plugin"]["upper"]
    bounds = (
        f" Counting all {int(now.get(UNKNOWN)):,} unresolved hybrids as plug-ins would raise "
        f"that share to {pct(upper)}."
        if now.get(UNKNOWN, 0) and total
        else ""
    )
    sentences.append(
        f"Fully electric cars (BEV) accounted for {describe('bev')} of registrations. "
        f"Plug-ins (BEVs and plug-in hybrids, including range extenders) accounted for {describe('plugin')}.{bounds}"
    )
    recent = by(brands, year, "brand")
    earlier = by(brands, year - 1, "brand")
    monthly = ranked_rows(recent, earlier)
    year_rows = ranked_rows(by(brands, year, "brand", True), by(brands, year - 1, "brand", True))
    lead = leaders(monthly)
    former = leaders(ranked_rows(earlier, earlier))
    if len(lead) == 1:
        suffix = ""
        if former:
            suffix = (
                f", as in {MONTH_NAMES[month]} {year - 1}"
                if lead[0] in former
                else ", taking first place from " + " and ".join(former)
            )
        sentences.append(f"{lead[0]} led with {monthly[0]['count']:,} registrations{suffix}.")
    for rank in sorted({r["rank"] for r in monthly if r["tied"]}):
        tied = [r for r in monthly if r["rank"] == rank]
        place = "first place" if rank == 1 else f"rank {rank}"
        sentences.append(
            " and ".join(r["brand"] for r in tied) + f" tied for {place} with {tied[0]['count']:,} each."
        )
    if not earlier.empty and not recent.empty:
        diffs = recent.subtract(earlier, fill_value=0)
        sentences.append(swings({display_brand(k): int(v) for k, v in diffs.items()}, "brand"))

    def cumulative(y):
        counts = [totals.get((y, m)) for m in range(1, month + 1)]
        return int(sum(counts)) if None not in counts else None

    ytd, ytd_prior = cumulative(year), cumulative(year - 1)
    if month > 1 and ytd is not None and ytd_prior:
        sentences.append(
            f"Year-to-date registrations reached {ytd:,}, compared with {ytd_prior:,} a year earlier ({pct_change(ytd, ytd_prior)})."
        )
    prev = period - 1
    research = [
        china_owned_share_line(year, month, prev.year, prev.month),
        china_bloc_rank_line(year, month),
        china_branded_phev_share_line(year, month, prev.year, prev.month),
    ]
    comparisons = []
    for ref, kind in [(prev, "MoM"), (period - 12, "YoY")]:
        base = totals.get((ref.year, ref.month))
        if base:
            comparisons.append(
                f"vs. {ref.strftime('%B %Y')} ({kind}) | {base:,} | {delta_str(total, base)}"
            )
    return dict(
        month=str(period),
        label=label,
        scope=SCOPE,
        data_date=meta.get("data_date"),
        total=total,
        yoy=yoy,
        measures=current,
        sentences=sentences,
        monthly=monthly,
        ytd=year_rows,
        fuels=breakdown,
        comparisons=comparisons,
        research=[line for line in research if line],
        next=(period + 1).strftime("%B %Y"),
    )


def render_markdown(b):
    lines = [
        f"# Passenger Car Registrations — {b['label']}",
        "",
        f"*{SCOPE} | ASTRA/IVZ Open Data as of {b['data_date']}*",
        "",
        *[s + "\n" for s in b["sentences"]],
    ]
    if b["comparisons"]:
        lines.extend(
            [
                "| Comparison | Prior total | Change |",
                "|---|---:|---:|",
                *[f"| {r} |" for r in b["comparisons"]],
                "",
            ]
        )
    for key, title in (("monthly", "This Month"), ("ytd", "Year to Date")):
        if key == "ytd" and b["month"].endswith("-01"):
            continue
        lines.extend(
            [
                f"## Top 10 Brands — {title}",
                "",
                "| Rank | Brand | Registrations | Share | Prior-year rank |",
                "|---:|---|---:|---:|---:|",
            ]
        )
        for row in b[key]:
            rank = str(row["rank"]) + ("=" if row["tied"] else "")
            lines.append(
                f"| {rank} | {row['brand']} | {row['count']:,} | {pct(row['share'])} | {row['previous'] or 'Not ranked'} |"
            )
        lines.append("")
    lines.extend(
        [
            "## Powertrain Breakdown",
            "",
            "| Fuel | Count | Share | Annual change | YoY |",
            "|---|---:|---:|---:|---:|",
        ]
    )
    for r in b["fuels"]:
        delta = f"{r['delta']:+,}" if r["delta"] is not None else "N/A"
        lines.append(f"| {r['fuel']} | {r['count']:,} | {pct(r['share'])} | {delta} | {pct(r['yoy'])} |")
    if b["research"]:
        lines.extend(["", "## Brand Ownership and Heritage", "", *b["research"]])
    lines.extend(["", f"*Next report — {b['next']}*", ""])
    return "\n".join(lines)


def generate_report(target_year=None, target_month=None):
    totals = pd.read_csv(DATA_DIR / "monthly_totals.csv")
    end = latest_complete_month(load_metadata())
    if end:
        totals = totals[totals.year * 12 + totals.month <= end.year * 12 + end.month]
    if totals.empty:
        raise ValueError("No complete month available for a report")
    latest = totals.sort_values(["year", "month"]).iloc[-1]
    explicit = target_year is not None and target_month is not None
    year, month = (target_year, target_month) if explicit else (int(latest.year), int(latest.month))
    b = briefing(year, month)
    REPORT_DIR.mkdir(exist_ok=True, parents=True)
    path = REPORT_DIR / (b["month"] + ".md")
    path.write_text(render_markdown(b))
    if not explicit:
        history = sorted(f.stem for f in REPORT_DIR.glob("????-??.md") if f.stem < b["month"])
        b["archive"] = history[::-1]
        b["earlier"] = []
        counts = totals.set_index(["year", "month"])["count"].to_dict()
        fuel = pd.read_csv(DATA_DIR / "fuel_by_month.csv")
        for key in b["archive"][:4]:
            y, m = map(int, key.split("-"))
            if (y, m) not in counts:
                continue
            n = counts[y, m]
            mix = fuel[(fuel.year == y) & (fuel.month == m)].set_index("fuel_type")["count"].to_dict()
            b["earlier"].append(
                dict(
                    month=key,
                    total=n,
                    yoy=change(n, counts.get((y - 1, m))),
                    bev=shares(mix, n)["bev"]["share"],
                )
            )
        dashboard = {k: b[k] for k in ("month", "scope", "data_date", "total", "yoy", "measures")}
        dashboard["trend"] = [
            dict(month=f"{y}-{m:02d}", total=n, prior=counts.get((y - 1, m)))
            for (y, m), n in sorted(counts.items())[-12:]
        ]
        for name, payload in [("briefing", b), ("dashboard", dashboard)]:
            (DATA_DIR / f"{name}.json").write_text(
                json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
            )
    return path


def main():
    import sys

    print("=== Generating Delta Report ===\n")

    if not (DATA_DIR / "monthly_totals.csv").exists():
        raise SystemExit("No processed data. Run process.py first.")

    # Optional: specify year and month as arguments
    year = int(sys.argv[1]) if len(sys.argv) > 1 else None
    month = int(sys.argv[2]) if len(sys.argv) > 2 else None

    generate_report(year, month)
    print("\nDone.")


if __name__ == "__main__":
    main()
