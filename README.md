# Swiss Vehicle Stats

[Dashboard](https://mkubicek.github.io/swiss-vehicle-stats/) · [Monthly briefings](reports/) · [Downloads](data/processed/) · [Methodology](METHODOLOGY.md) · [Quality log](warnings.log)

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![codecov](https://codecov.io/gh/mkubicek/swiss-vehicle-stats/graph/badge.svg)](https://codecov.io/gh/mkubicek/swiss-vehicle-stats)

Track new passenger car registrations in Switzerland and Liechtenstein from January 2016. The dashboard opens with a monthly briefing, comparable brand rankings and the latest 12 months against a year earlier. Use the slider, arrow keys, Home or End to explore a chart. Switch to a table or download the selected month's rows as CSV. Playback starts on request and pauses when hidden.

## Reading the numbers

- The shared ASTRA/IVZ register supplies ordinary passenger cars, code 001. Only the regional views restrict coverage to the 26 Swiss cantons.
- Fully electric means battery electric vehicles (BEVs). Plug-ins include BEVs and plug-in hybrids (PHEVs), including diesel variants and range extenders. The upper scenario treats every unresolved hybrid as a plug-in. The broader measure also available in JSON includes hydrogen.
- A month is published after the source date reaches the 16th of the following month. Earlier figures can change. Reports before the methodology 4.0 release retain their earlier classifications.
- Competition ranks include ties. Year-to-date comparisons use equivalent months. The projection range reflects the largest historical forecast error at the same cutoff.

## Charts

[Annual registrations and forecast](charts/yearly_registrations.png) · [Powertrain counts](charts/powertrain_absolute.png) · [Brand rankings](charts/brand_rankings.png) · [Regional BEV concentration](charts/ev_taste_lq.png) · [Ownership and heritage](charts/china_bev_share.png) · [China-branded registrations by powertrain](charts/china_powertrain_mix.png)

Each interactive view also has a standalone GIF. The site only requests a GIF when a reader selects a download.

| View | Dated frames | Animation |
|---|---|---|
| Leading BEV brands, trailing 12 months | [JSON](charts/ev_race.json) | [GIF](charts/ev_race.gif) |
| Leading BEV brands since January 2016 | [JSON](charts/brand_race.json) | [GIF](charts/brand_race.gif) |
| Year-over-year change in trailing model counts | [JSON](charts/model_race.json) | [GIF](charts/model_race.gif) |
| BEV share by canton | [JSON](charts/ev_wave.json) | [GIF](charts/ev_wave.gif) |

## Data files

All figures in [data/processed](data/processed/) stop at the last settled month. Monthly files include year and month. Omitted category rows contribute zero. Counts are registration counts. JSON shares and growth rates are fractions.

| File | Columns or content | Period | Main reader |
|---|---|---|---|
| [monthly_totals.csv](data/processed/monthly_totals.csv) | count | Monthly | Briefing, forecast |
| [fuel_by_month.csv](data/processed/fuel_by_month.csv) | fuel_type, count | Monthly | Briefing, powertrain chart |
| [hybrid_resolution.csv](data/processed/hybrid_resolution.csv) | fuel, method, count | Monthly | Classification audit |
| [brand_by_year.csv](data/processed/brand_by_year.csv) | year, brand, count | Annual, including YTD | Rank table |
| [brand_totals.csv](data/processed/brand_totals.csv) | brand, count | Full series | Download, validation |
| [brand_powertrain_by_month.csv](data/processed/brand_powertrain_by_month.csv) | brand, powertrain, count | Monthly | Rankings, brand research |
| [brand_bev_by_month.csv](data/processed/brand_bev_by_month.csv) | brand, bev_count | Monthly | BEV charts |
| [brand_canton_bev.csv](data/processed/brand_canton_bev.csv) | canton, brand, bev_count | Monthly | Regional comparison |
| [canton_ev_by_month.csv](data/processed/canton_ev_by_month.csv) | canton, total_count, bev_count, ev_count | Monthly | Canton map |
| [model_by_month.csv](data/processed/model_by_month.csv) | model_id, model, brand, segment, count | Monthly | Model comparison |
| [unnamed_by_month.csv](data/processed/unnamed_by_month.csv) | count | Months with unnamed cars | Model reconciliation |
| [model_names_audit.csv](data/processed/model_names_audit.csv) | brand, model, Typ1 (source name), count | Latest 12 months | Mapping review |
| [color_totals.csv](data/processed/color_totals.csv) | color, count | Full series | Download only |
| [drive_by_month.csv](data/processed/drive_by_month.csv) | drive, count | Monthly | Download only |
| [metadata.json](data/processed/metadata.json) | data_date, settled_through, methodology | Release | All pipeline steps after processing |
| [projection.json](data/processed/projection.json) | Forecast, bounds, years and errors or reason unavailable | Current year | Annual chart |
| [dashboard.json](data/processed/dashboard.json) | Totals, changes, measures and trend | Latest month and 12-month trend | Dashboard |
| [briefing.json](data/processed/briefing.json) | Sentences, rankings, fuels, comparisons and archive | Latest month | Dashboard and Markdown report |

**Migration to 4.0.** Use bev_count in the canton file. The identical ev_count column remains for one release. Model files include a case-independent model_id. Hybrid (plug-in unknown) is a new fuel category. Five duplicate totals can be [reconstructed](METHODOLOGY.md#reconstructing-retired-downloads). The usage table was removed because plate color does not establish private or business use.

## Run locally

Install [uv](https://docs.astral.sh/uv/). The checked-in site and tests work without downloading source data. Serve the repository on loopback and open <http://127.0.0.1:8000/>. Keep raw files local.

```sh
uv sync --frozen
uv run pytest -q
uv run python -m http.server 8000 --bind 127.0.0.1
```

To refresh all outputs, run these commands from the repository root. Downloads are incremental and need roughly 1 GB of local storage.

```sh
uv run scripts/download.py &&
uv run scripts/process.py &&
uv run scripts/validate.py &&
uv run scripts/project.py &&
uv run scripts/chart.py &&
uv run scripts/report.py
```

For a quicker preview, `uv run scripts/chart.py --skip-gifs` generates static images and chart JSON. Run the full pipeline for a release. `uv run scripts/report.py YYYY MM` regenerates only that month's Markdown using today's data and overwrites the selected file. Preserve archived reports unless intentionally restating them.

The [update workflow](.github/workflows/update.yml) runs on the 25th at 08:00 UTC and checks again on the 28th. If the preceding month is still missing on the 28th, the workflow reports a failure. Invalid inputs or inconsistent aggregates stop publication. Review the warnings and update the [annual reference](reference.yaml) each January. Keep classifications in [mappings.yaml](mappings.yaml).

## Data Attribution

Vehicle registration data provided by the Swiss Federal Roads Office (ASTRA).

> Datenquelle: Bundesamt fuer Strassen ASTRA
> Source: Federal Roads Office FEDRO

Data is published under Swiss Open Government Data (OGD) guidelines. Free to use for informational, research, and commercial purposes with attribution. The analytics and charts in this repository are for **informational purposes only** and do not constitute official statistics.

## License

Code: [MIT](LICENSE)

Data: Swiss Federal Roads Office (ASTRA) -- [OGD Terms](https://www.astra.admin.ch/)
