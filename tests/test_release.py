import json

import pandas as pd
import pytest

import process


def test_ordinary_cars(tmp_path):
    raw = tmp_path / "sample.txt"
    raw.write_text(
        "Fahrzeugart_Code\tFahrzeugart\tErstinverkehrsetzung_Jahr\tErstinverkehrsetzung_Monat\n"
        "1\tPersonenwagen\t2020\t1\n002\tSchwerer Personenwagen\t2020\t1\n"
        "001\tUnknown\t2020\t1\n"
    )
    warnings = set()
    assert process.process_file(raw, {}, warnings)["monthly_totals"]["count"].sum() == 2
    assert any("conflict" in msg for msg in warnings)


def test_evidence_order_and_no_self_vote():
    d = pd.DataFrame(
        {
            "Treibstoff": ["Benzin / Elektrisch"] * 9 + ["Diesel / Elektrisch"],
            "Typ1": ["PHEV", "xDrive40e", "", "", "", "", "", "", "", ""],
            "Hybridcode": ["NOVC-HEV"] + [""] * 8 + ["OVC-HEV"],
            "El-Verbrauch": [2, 0, 4, 0, 0, 0, 0, 0, 0, 0],
            "CO2-WLTP": [5, 95, 0, 18, 25, 0, 0, 75, 0, 120],
            "Typengenehmigungs-Nr": ["IVI", "X", "a", "a", "a", "a", "IVI", "b", "b", "X"],
        }
    )
    fuel, method = process.resolve_hybrids(d, process.load_mappings())
    assert list(method) == [
        "code",
        "name",
        "electric",
        "co2",
        "co2",
        "approval",
        "unknown",
        "co2",
        "unknown",
        "code",
    ]
    assert list(fuel) == ["Hybrid (Petrol)"] + ["PHEV"] * 5 + [
        "Hybrid (plug-in unknown)",
        "PHEV",
        "Hybrid (plug-in unknown)",
        "Diesel PHEV",
    ]


def test_settlement_and_shares():
    from metrics import settled_month, shares

    assert str(settled_month("2026-01-01")) == "2025-11"
    assert str(settled_month("2026-01-15")) == "2025-11"
    assert str(settled_month("2026-01-16")) == "2025-12"
    m = shares(
        {
            "Hydrogen": 1,
            "BEV": 2,
            "Diesel PHEV": 3,
            "PHEV": 2,
            "Hybrid (plug-in unknown)": 1,
            "Hybrid (Diesel)": 1,
        },
        10,
    )
    assert m["plugin"]["share"] == 0.7
    assert m["ev_broad"]["count"] == 8
    assert shares({}, 0)["bev"]["share"] is None


def test_model_splits_and_jv(tmp_path):
    m = process.load_mappings()
    assert process.bloc("SMART", m) == "Joint venture"
    assert not process.is_china_owned("SMART", m)
    f = tmp_path / "models.txt"
    models = ["ATTO 2 DM-i", "ATTO 3 Evo", "SEAL", "SEAL U DM-i", "SEAL 6 DM-i", "Dolphin Surf"]
    pd.DataFrame(
        {
            "Marke": ["BYD"] * 6 + ["MERCEDES-BENZ"],
            "Typ1": models + ["519 CDI 4x4"],
            "Fahrzeugart_Code": 1,
            "Erstinverkehrsetzung_Jahr": 2025,
            "Erstinverkehrsetzung_Monat": 3,
        }
    ).to_csv(f, sep="\t", index=False)
    agg = process.process_file(f, m, set())
    assert set(agg["model_by_month"]["_model"].str.upper()) == {
        "BYD ATTO 2",
        "BYD ATTO 3",
        "BYD SEAL",
        "BYD SEAL U",
        "BYD SEAL 6",
        "BYD DOLPHIN SURF",
        "MERCEDES-BENZ SPRINTER",
    }
    assert agg["brand_totals"]["count"].max() == 6


def test_wrong_source_fails_before_publication(tmp_path, monkeypatch):
    raw = tmp_path / "raw"
    raw.mkdir()
    out = tmp_path / "processed"
    out.mkdir()
    (out / "metadata.json").write_text('{"data_date":"2025-12-16"}')
    monkeypatch.setattr(process, "RAW_DIR", raw)
    monkeypatch.setattr(process, "OUT_DIR", out)
    (raw / "NEUZU.txt").write_text("Datenstand\n16.12.2026\n")
    with pytest.raises(ValueError, match="missing"):
        process.main()
    assert json.loads((out / "metadata.json").read_text())["data_date"] == "2025-12-16"


def test_location_quotients_and_ranking():
    import chart
    from metrics import rank_brands

    table = pd.DataFrame({"A": [10, 10], "B": [90, 10], "C": [0, 80]}, index=["BE", "VD"])
    lq, _ = chart.location_quotients(table)
    assert lq.loc["VD", "B"] == pytest.approx(0.2)
    assert list(lq.A) == [1, 1]
    ranks = rank_brands(pd.Series({"a": 10, "c": 6, "b": 6, "d": 3}))
    assert ranks["rank"].tolist() == [1, 2, 2, 4]
    assert ranks.share.sum() == pytest.approx(1)


@pytest.fixture
def built(tmp_path, monkeypatch):
    raw = tmp_path / "raw"
    raw.mkdir()
    out = tmp_path / "processed"
    for key, path in (("RAW_DIR", raw), ("OUT_DIR", out), ("WARNINGS_FILE", tmp_path / "warnings.log")):
        monkeypatch.setattr(process, key, path)
    monkeypatch.delenv("GITHUB_OUTPUT", raising=False)
    fields = [
        "Fahrzeugart_Code",
        "Fahrzeugart",
        "Marke",
        "Typ1",
        "Farbe",
        "Treibstoff",
        "Antrieb",
        "Erstinverkehrsetzung_Jahr",
        "Erstinverkehrsetzung_Monat",
        "Erstinverkehrsetzung_Kanton",
        "Typengenehmigungs-Nr",
        "CO2",
        "Datenstand",
    ]

    def source(year, months):
        rows = [
            [
                "001",
                "Personenwagen",
                "BMW",
                typ,
                "Weiss",
                fuel,
                "Allrad",
                year,
                m,
                canton,
                "X",
                co2,
                "16.03.2017",
            ]
            for m in months
            for typ, fuel, co2, canton in [
                ("i3", "Elektrisch", 0, "ZH"),
                ("330e", "Benzin / Elektrisch", 40, "FL"),
                ("", "Diesel", 120, "M"),
            ]
        ]
        return pd.DataFrame(rows, columns=fields)

    source(2016, range(1, 13)).to_csv(raw / "NEUZU-2016.txt", sep="\t", index=False)
    source(2017, [1, 2, 3]).to_csv(raw / "NEUZU.txt", sep="\t", index=False)
    process.main()
    return out


def test_staged_build_and_report(built, tmp_path, monkeypatch):
    from integrity import KEYS, check_release
    import report

    assert set(p.stem for p in built.glob("*.csv")) == set(KEYS)
    assert check_release(built) == set()
    months = pd.read_csv(built / "monthly_totals.csv")
    assert len(months) == 14
    assert months["count"].sum() == 42
    monkeypatch.setattr(report, "DATA_DIR", built)
    monkeypatch.setattr(report, "REPORT_DIR", tmp_path / "reports")
    path = report.generate_report()
    assert path.name == "2017-02.md"
    dashboard = json.loads((built / "dashboard.json").read_text())
    b = json.loads((built / "briefing.json").read_text())
    assert b["measures"] == dashboard["measures"]
    assert b["measures"]["plugin"]["count"] == 2
    assert all(line in path.read_text() for line in b["sentences"])
    assert sum(row["delta"] for row in b["fuels"]) == 0
    report.generate_report(2016, 1)
    assert json.loads((built / "dashboard.json").read_text()) == dashboard


@pytest.mark.parametrize(
    "problem",
    [
        "missing",
        "duplicate",
        "fraction",
        "negative",
        "too_many_bevs",
        "lost_fuel",
        "calendar",
        "model",
        "alias",
        "regression",
    ],
)
def test_integrity_errors(built, problem, tmp_path):
    from integrity import check_release

    path = built / "canton_ev_by_month.csv"
    df = pd.read_csv(path)
    previous = tmp_path / "previous"
    if problem == "duplicate":
        df = pd.concat([df, df.iloc[:1]])
    elif problem in {"fraction", "negative"}:
        df["total_count"] = 0.5 if problem == "fraction" else -1
    elif problem == "too_many_bevs":
        df["bev_count"] = df["ev_count"] = 100
    elif problem == "alias":
        df["ev_count"] = 0
    elif problem == "missing":
        df = df.iloc[1:]
    elif problem == "regression":
        previous.mkdir()
        (previous / "metadata.json").write_text('{"data_date":"2018-01-01"}')
    else:
        path = built / (
            {"calendar": "monthly_totals", "lost_fuel": "fuel_by_month", "model": "model_by_month"}[problem]
            + ".csv"
        )
        df = pd.read_csv(path)
        df = df[df.month != 1] if problem != "model" else df.iloc[1:]
    df.to_csv(path, index=False)
    with pytest.raises(ValueError):
        check_release(built, previous)


@pytest.mark.parametrize("corrupt", ["overlap", "truncated", "gap", "stale"])
def test_bad_input_preserves_last_release(built, corrupt):
    before = {p.name: p.read_bytes() for p in built.iterdir()}
    path = process.RAW_DIR / "NEUZU.txt"
    frame = pd.read_csv(path, sep="\t")
    if corrupt == "gap":
        frame = frame[frame.Erstinverkehrsetzung_Monat != 2]
    elif corrupt == "overlap":
        frame["Erstinverkehrsetzung_Jahr"] = 2016
    elif corrupt == "stale":
        frame["Datenstand"] = "16.02.2017"
    frame.to_csv(path, sep="\t", index=False)
    if corrupt == "truncated":
        with path.open("a") as f:
            f.write("bad\trow\n")
    with pytest.raises(ValueError):
        process.main()
    assert before == {p.name: p.read_bytes() for p in built.iterdir()}


def test_approval_rejects_divided_votes_and_placeholders():
    rows = pd.DataFrame(
        {
            "Treibstoff": ["Diesel / Elektrisch"] * 8,
            "Typengenehmigungs-Nr": ["T"] * 4 + ["IVI"] * 4,
            "CO2": [20, 20, 110, 0, 20, 20, 20, 0],
        }
    )
    fuel, method = process.resolve_hybrids(rows, process.load_mappings())
    assert method[3] == method[7] == "unknown"
    assert fuel[0] == "Diesel PHEV"
    assert fuel[2] == "Hybrid (Diesel)"


def test_model_frames_have_exact_dates():
    import chart

    df = pd.DataFrame(
        [
            (2018 + i // 12, i % 12 + 1, k, 1 if (i < 12) == (k == "A") else 2)
            for i in range(25)
            for k in ("A", "B")
        ],
        columns=["year", "month", "model", "count"],
    )
    frames = chart.model_race_frames(df)
    assert frames[0][0] == (2020, 1)
    assert frames[0][1][0] == ("A", 24, 13, 11)


def test_annual_top_ten_exits_and_reentry():
    import chart

    rows = pd.DataFrame(
        [(y, str(i), 100 - i if i != 0 or y != 2021 else 1) for y in (2020, 2021, 2022) for i in range(11)],
        columns=["year", "brand", "count"],
    )
    ranks = chart.annual_brand_ranks(rows, [2020, 2021, 2022])
    assert [int(r.set_index("brand").loc["0", "rank"]) for r in ranks.values()] == [1, 11, 1]


def test_briefing_swings_and_ties():
    from report import swings, share_text, ranked_rows

    assert swings({"VW": 2, "BMW": 2, "Fiat": 1}, "brand") == (
        "BMW and VW recorded the largest gains, up 2 each. No brand lost registrations."
    )
    assert "No powertrain group gained" in swings({"BEV": -1}, "powertrain")
    assert "unchanged" in share_text(0.1251, 0.125)
    c = pd.Series({str(i): 11 - i for i in range(10)} | {"X": 2, "Y": 1})
    rows = ranked_rows(c, c)
    assert len(rows) == 11
    assert [r["rank"] for r in rows[-2:]] == [10, 10]
    assert all(r["tied"] for r in rows[-2:])


def test_unchanged_schedule_stops(built, tmp_path, monkeypatch):
    result = tmp_path / "actions.txt"
    monkeypatch.setenv("GITHUB_OUTPUT", str(result))
    monkeypatch.setenv("GITHUB_EVENT_NAME", "schedule")
    process.main()
    assert result.read_text() == "unchanged=true\n"


def test_revision_warning(built, tmp_path):
    from integrity import check_release

    old = tmp_path / "previous"
    old.mkdir()
    (old / "metadata.json").write_bytes((built / "metadata.json").read_bytes())
    frame = pd.read_csv(built / "monthly_totals.csv")
    frame.loc[0, "count"] = 4
    frame.to_csv(old / "monthly_totals.csv", index=False)
    assert check_release(built, old) == {"revision:2016-01:-25.00%"}


def test_unbalanced_model_audit(built):
    from integrity import check_release

    path = built / "model_names_audit.csv"
    frame = pd.read_csv(path, keep_default_na=False)
    frame.loc[0, "count"] += 1
    frame.to_csv(path, index=False)
    with pytest.raises(ValueError, match="model audit"):
        check_release(built)


def test_lq_hides_only_uncertain_cells():
    from chart import location_quotients

    counts = pd.DataFrame({"A": [55, 450], "B": [45, 550]}, index=["BE", "ZH"])
    ratios, hidden = location_quotients(counts)
    assert hidden.loc["BE", "A"]
    assert ratios.loc["BE", "A"] == pytest.approx(0.55 / (505 / 1100))
    scaled_ratios, scaled_hidden = location_quotients(counts * 100)
    assert not scaled_hidden.loc["BE", "A"]
    pd.testing.assert_frame_equal(ratios, scaled_ratios)
