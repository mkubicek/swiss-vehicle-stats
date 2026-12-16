"""Tests for validate.py — plausibility checks for processed ASTRA data."""

import pandas as pd
import yaml

import validate


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _monthly_df(rows):
    """Build a minimal monthly_totals DataFrame from list of (year, month, count)."""
    return pd.DataFrame(rows, columns=["year", "month", "count"])


def _write_csv(path, df):
    df.to_csv(path, index=False)


def _write_yaml(path, data):
    with open(path, "w") as f:
        yaml.dump(data, f)


# ---------------------------------------------------------------------------
# load_reference
# ---------------------------------------------------------------------------


class TestLoadReference:
    def test_file_exists(self, tmp_path, monkeypatch):
        ref_file = tmp_path / "reference.yaml"
        _write_yaml(ref_file, {2023: {"total": 100000}})
        monkeypatch.setattr(validate, "REFERENCE_FILE", ref_file)
        result = validate.load_reference()
        assert result == {2023: {"total": 100000}}

    def test_file_does_not_exist(self, tmp_path, monkeypatch):
        monkeypatch.setattr(validate, "REFERENCE_FILE", tmp_path / "nonexistent.yaml")
        result = validate.load_reference()
        assert result == {}

    def test_empty_yaml_returns_empty_dict(self, tmp_path, monkeypatch):
        ref_file = tmp_path / "reference.yaml"
        ref_file.write_text("")  # yaml.safe_load returns None
        monkeypatch.setattr(validate, "REFERENCE_FILE", ref_file)
        result = validate.load_reference()
        assert result == {}


# ---------------------------------------------------------------------------
# check_yearly_totals
# ---------------------------------------------------------------------------


def test_annual_reference():
    assert validate.load_reference()[2021]["total"] == 238481
    months = _monthly_df([(2021, m, 1000) for m in range(1, 13)])
    fuel = pd.DataFrame(
        [
            (2021, "BEV", 120),
            (2021, "PHEV", 100),
            (2021, "Diesel PHEV", 20),
            (2021, "Hybrid (Petrol)", 900),
        ],
        columns=["year", "fuel_type", "count"],
    )
    ref = {2021: dict(total=12000, bev=120, phev=120, hev=900)}
    assert not validate.check_annual_reference(months, fuel, ref)
    assert "reference missing" in validate.check_annual_reference(months, fuel, {})[0]
    assert not validate.check_annual_reference(months.iloc[:-1], fuel, {})
    ref[2021]["phev"] = 130
    assert "phev" in validate.check_annual_reference(months, fuel, ref)[0]


class TestCheckMonthlyRange:
    def test_within_range(self):
        monthly = _monthly_df([(2023, 1, 20000)])
        warnings = validate.check_monthly_range(monthly)
        assert warnings == []

    def test_below_minimum(self):
        monthly = _monthly_df([(2023, 1, 3000)])
        warnings = validate.check_monthly_range(monthly)
        assert len(warnings) == 1
        assert "below minimum" in warnings[0]

    def test_above_maximum(self):
        monthly = _monthly_df([(2023, 1, 50000)])
        warnings = validate.check_monthly_range(monthly)
        assert len(warnings) == 1
        assert "above maximum" in warnings[0]


# ---------------------------------------------------------------------------
# check_complete_years
# ---------------------------------------------------------------------------


class TestCheckYoySpikes:
    def test_no_spike(self):
        monthly = _monthly_df(
            [
                (2023, 1, 10000),
                (2023, 2, 10500),  # 5% change, below 50% threshold
            ]
        )
        warnings = validate.check_yoy_spikes(monthly)
        assert warnings == []

    def test_spike_detected(self):
        monthly = _monthly_df(
            [
                (2023, 1, 10000),
                (2023, 2, 20000),  # 100% change > 50% threshold
            ]
        )
        warnings = validate.check_yoy_spikes(monthly)
        assert len(warnings) == 1
        assert "plausibility:mom_spike:2023-02" in warnings[0]

    def test_covid_year_skipped(self):
        monthly = _monthly_df(
            [
                (2019, 12, 10000),
                (2020, 1, 20000),  # 100% spike but 2020 is COVID year
            ]
        )
        warnings = validate.check_yoy_spikes(monthly)
        assert warnings == []

    def test_covid_year_2021_skipped(self):
        monthly = _monthly_df(
            [
                (2020, 12, 10000),
                (2021, 1, 20000),  # 100% spike but 2021 is COVID year
            ]
        )
        warnings = validate.check_yoy_spikes(monthly)
        assert warnings == []

    def test_prev_count_is_none(self):
        """First row: prev_count is None, should not warn."""
        monthly = _monthly_df([(2023, 1, 10000)])
        warnings = validate.check_yoy_spikes(monthly)
        assert warnings == []

    def test_prev_count_is_zero(self):
        """prev_count == 0 should not trigger (guarded by prev_count > 0)."""
        monthly = _monthly_df(
            [
                (2023, 1, 0),
                (2023, 2, 10000),
            ]
        )
        warnings = validate.check_yoy_spikes(monthly)
        assert warnings == []


# ---------------------------------------------------------------------------
# check_fuel_consistency
# ---------------------------------------------------------------------------


class TestCheckOwnerCountryCompleteness:
    def _write_bev(self, data_dir, rows):
        pd.DataFrame(rows, columns=["year", "month", "brand", "bev_count"]).to_csv(
            data_dir / "brand_bev_by_month.csv", index=False
        )

    def _mappings(self, tmp_path, monkeypatch):
        import process

        mapfile = tmp_path / "mappings.yaml"
        _write_yaml(
            mapfile,
            {
                "brand_origin": {"BYD": "China"},
                "brand_owner_country": {"BYD": "China"},
            },
        )
        monkeypatch.setattr(process, "MAPPINGS_FILE", mapfile)

    def test_missing_file(self, tmp_path, monkeypatch):
        monkeypatch.setattr(validate, "DATA_DIR", tmp_path)
        assert validate.check_owner_country_completeness() == []

    def test_empty_file(self, tmp_path, monkeypatch):
        monkeypatch.setattr(validate, "DATA_DIR", tmp_path)
        self._write_bev(tmp_path, [])
        assert validate.check_owner_country_completeness() == []

    def test_flags_only_unmapped_active_brands(self, tmp_path, monkeypatch):
        self._mappings(tmp_path, monkeypatch)
        monkeypatch.setattr(validate, "DATA_DIR", tmp_path)
        rows = []
        for m in range(1, 13):
            rows.append((2024, m, "BYD", 10))  # mapped -> never flagged
            rows.append((2024, m, "FOOEV", 5))  # unmapped, T12M=60 (≥20) -> flag
            rows.append((2024, m, "TINY", 1))  # unmapped, T12M=12 (<20) -> skip
        self._write_bev(tmp_path, rows)
        warns = validate.check_owner_country_completeness()
        assert "owner_country:FOOEV:60" in warns
        assert not any(w.startswith("owner_country:BYD") for w in warns)
        assert not any(w.startswith("owner_country:TINY") for w in warns)

    def test_only_trailing_12_months_counted(self, tmp_path, monkeypatch):
        self._mappings(tmp_path, monkeypatch)
        monkeypatch.setattr(validate, "DATA_DIR", tmp_path)
        # 30 units in 2022 (outside the window), 6 units inside the last 12
        # months -> below threshold, so no warning despite a large lifetime sum.
        rows = [(2022, 1, "OLDEV", 30)]
        for m in range(1, 13):
            rows.append((2024, m, "OLDEV", 0))
        rows.append((2024, 6, "OLDEV", 6))
        self._write_bev(tmp_path, rows)
        warns = validate.check_owner_country_completeness()
        assert not any(w.startswith("owner_country:OLDEV") for w in warns)


# __name__ == "__main__" guard
# ---------------------------------------------------------------------------
