"""Resolve hybrid drive types and retain the deciding evidence for audit."""

import pandas as pd

UNKNOWN = "Hybrid (plug-in unknown)"
HYBRIDS = {"_petrol_hybrid", "_diesel_hybrid", "PHEV"}


def _field(rows, key):
    return rows.get(key, pd.Series("", index=rows.index)).astype(str).str.strip()


def evidence(rows, mappings):
    """Independent evidence for approval peers. Never vote from an inferred approval."""
    co2 = pd.Series(float("nan"), index=rows.index)
    limit = co2.copy()
    for column in ("CO2-WLTP", "CO2_WLTP", "CO2"):
        if column in rows:
            values = pd.to_numeric(rows[column], errors="coerce")
            use = co2.isna() & values.gt(0)
            co2.loc[use] = values[use]
            limit.loc[use] = mappings["phev_co2_cutoff"]["NEFZ" if column == "CO2" else "WLTP"]
    el = pd.to_numeric(_field(rows, "El-Verbrauch"), errors="coerce").gt(0)
    name = _field(rows, "Typ1").str.upper().str.contains("|".join(mappings["plug_in_name_patterns"]))
    approval = _field(rows, "Typengenehmigungs-Nr").str.upper()
    approval = approval.mask(approval.isin(["", "IVI", "X", "N/A", "NAN", "-"]))
    plug = el | name | co2.le(50)
    return pd.DataFrame(
        dict(
            approval=approval,
            plug=plug,
            known=plug | co2.ge(90),
            electric=el,
            name=name,
            co2=co2,
            limit=limit,
        )
    )


def approval_votes(ev):
    return ev.groupby("approval")[["plug", "known"]].sum()


def resolve_hybrids(rows, mappings, votes=None):
    fuels = rows["Treibstoff"].str.strip().map(mappings["fuel_types"])
    rex = fuels.eq("PHEV")
    ev = evidence(rows, mappings)
    if votes is None:
        votes = approval_votes(ev[~rex])
    peers = ev.approval.map(votes.known).fillna(0) - ev.known.astype(int)
    positive = ev.approval.map(votes.plug).fillna(0) - ev.plug.astype(int)
    yes = positive * 10 >= peers * 9
    no = positive * 10 <= peers
    code = _field(rows, "Hybridcode")
    method = pd.Series("unknown", index=rows.index)
    phev = pd.Series(False, index=rows.index)

    def decide(key, eligible, value):
        use = method.eq("unknown") & eligible
        method.loc[use] = key
        phev.loc[use] = value.loc[use] if isinstance(value, pd.Series) else value

    decide("rex", rex, True)
    decide("code", code.isin(["OVC-HEV", "NOVC-HEV", "NOVC-FCHV"]), code.eq("OVC-HEV"))
    decide("electric", ev.electric, True)
    decide("name", ev["name"], True)
    decide("approval", peers.ge(3) & (yes | no), yes)
    decide("co2", ev.co2.notna(), ev.co2.le(ev.limit))
    diesel = fuels.eq("_diesel_hybrid")
    result = diesel.map({True: "Hybrid (Diesel)", False: "Hybrid (Petrol)"})
    result.loc[phev] = diesel[phev].map({True: "Diesel PHEV", False: "PHEV"})
    return result.mask(method.eq("unknown"), UNKNOWN), method
