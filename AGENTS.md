# AGENTS.md — Swiss Vehicle Stats

## Project Overview

Automated analytics dashboard for new passenger car registrations in Switzerland and Liechtenstein from ASTRA/IVZ Open Data.

Pipeline: `download.py` → `process.py` → `validate.py` → `project.py` → `chart.py` → `report.py`

## Data Scope

All definitions, classifications, and assumptions are documented in **[METHODOLOGY.md](METHODOLOGY.md)** (single source of truth). Key points:

- Select ordinary Personenwagen (passenger cars) by Fahrzeugart_Code 001. Use the exact description only when the code column is absent.
- Include Switzerland and Liechtenstein in market totals. Use the 26 Swiss cantons for regional comparisons.
- Use scripts/metrics.py for fully electric (BEV), plug-in (BEV plus petrol and diesel PHEV including range extenders) and broad EV (plug-in plus hydrogen) measures.
- Use scripts/hybrids.py for hybrid evidence and keep unresolved hybrids visible. Inspect hybrid_resolution.csv and model_names_audit.csv when reviewing mappings.
- Use settled_through from metadata.json. A month settles on the 16th of the following month.
- Source files: ~100MB TSV each, 2016–present

## Chart Styleguide

All charts must follow these rules for visual consistency.

### Colors

Fixed brand color palette — bright, high-contrast for dark backgrounds:

```
Tesla:       #f72585
BMW:         #4cc9f0
VW:          #4ade80
Mercedes:    #a78bfa
Audi:        #fb923c
Volvo:       #22d3ee
Hyundai:     #f87171
Kia:         #34d399
Porsche:     #e879f9
Polestar:    #fbbf24
Renault:     #facc15
Skoda:       #4ade80
BYD:         #ff6b6b
MG:          #fcd34d
Cupra:       #2dd4bf
Dacia:       #60a5fa
Peugeot:     #818cf8
Citroen:     #fb7185
Fiat:        #f9a8d4
Opel:        #fde047
Ford:        #7dd3fc
Toyota:      #f87171
Mini:        #86efac
Smart:       #fdba74
NIO:         #67e8f9
Nissan:      #fca5a5
```

### Typography

- **Font:** Use a single consistent font family across all charts (default: system sans-serif via matplotlib)
- **Brand names:** Title case, never ALL CAPS (Tesla, not TESLA; Mitsubishi, not MITSUBISHI). Use `display_brand()` which handles overrides (BMW, BYD, VW, MG, NIO stay uppercase).
- **ASTRA terms:** When using German terminology (e.g. "Personenwagen"), always annotate with English equivalent or note "(ASTRA terminology)" on first use

### Titles & Labels

Every chart has a bold **title** (Title Case) and a SUBTLE (`#94a3b8`) **subtitle** directly beneath it. New charts must match the existing set — same vocabulary, same shape.

- **Name the metric, not a vibe.** The title states what is measured (the quantity and the cut), not a theme. Good: "New Passenger Car Registrations in Switzerland", "Top 10 BEV Brands — Trailing 12-Month Registrations", "Fastest-Growing & Declining Car Models in Switzerland". Avoid evocative labels that imply mechanics the chart doesn't show — "Movers" / "Race" / "Climbers" suggest rank/position movement, but these charts plot registration **counts** and their **changes**, not ranking position. Internal function names (`chart_model_race`) may stay playful; the on-chart title may not.
- **Geography is market, never origin.** The data is vehicles *registered in Switzerland*, overwhelmingly foreign brands. Frame as "in Switzerland", "Swiss ... registrations", or "by Canton". Never phrase a title so it reads as Swiss-made (e.g. "Swiss Car Models" implies the models themselves are Swiss).
- **Title form:** Title Case. Use " — " (em dash) for a "Subject — Qualifier" split. Use "&" only for paired opposites ("Gains & Losses", "Growing & Declining"). Use "Top N" for ranked subsets. No ALL CAPS, no trailing punctuation.
- **Subtitle = scope + method**, one line in SUBTLE. State the population and any methodology, with a `|` separating a secondary qualifier or the source. Pattern: `<scope> Personenwagen (passenger cars) ... | <qualifier or "Source: ASTRA/IVZ Open Data">`.
- **Gloss every term in the title block:** "Personenwagen (passenger cars)" and "BEV" → "Fully electric (BEV)" on first use (matches the Language rules below).
- **Reuse the house metric vocabulary** so charts read as a set: "New ... registrations" (counts), "Trailing 12-month" (rolling window), "Year-over-year" (YoY change), "... Share of ..." (percentages), "Location Quotient (LQ)" (over/under-representation), "Top N ... Over Time" (rankings).

### Layout

- **Dark theme:** Background `#0d1117`, text white/light gray
- **Attribution line:** Always bottom-right, single line combining repo link + data source + dates:
  `{repo_url} | Data: ASTRA/IVZ Open Data (as of {data_date}) | Generated {today}`
  Data date comes from `data/processed/metadata.json` (extracted from ASTRA `Datenstand` column). Repo URL is detected at runtime from `GITHUB_REPOSITORY` env var or `git remote`.
  Use fontsize 8 for static charts, 11 for GIF frames (rendered at lower DPI).
- **Attribution positioning:** Use `ax.transAxes` coordinates (not `fig.text`) for charts saved with `bbox_inches="tight"` — figure coordinates create gaps on tall/non-standard aspect ratio charts.
- **Definition line:** Below chart title, gray text (`#94a3b8`), explains scope and methodology
- **No overlapping elements:** Ensure axes, labels, colorbars, and sparklines have clear spacing
- **Legends:** Place outside chart area (`bbox_to_anchor`) to avoid overlapping data. Use inline labels (annotations at end of lines) instead of legends when possible.
- **Year axes:** Always show every year — set explicit `xticks` to prevent matplotlib from skipping years
- **Partial years:** Exclude incomplete years (< 12 months) from annual charts to avoid misleading bars/points
- **Bar charts:** Fix axis width so bars don't jump when label lengths change — use a fixed xlim and consistent y-axis label width
- **Chart filenames:** Use descriptive names without number prefixes (e.g. `brand_rankings.png`, not `03_brand_rankings.png`)

### Animated Charts (GIFs)

- **Date label:** Consistent position, monospace font, not affected by content changes
- **Frame rate:** 300ms per frame, last frame 3000ms pause
- **Trailing windows:** Use 12-month trailing for trend stability (reduces seasonality)
- **Fixed axes:** Lock x/y limits across all frames so the chart doesn't jump

### Static Charts

- **Grid layouts:** Prefer 2×3 or vertical column over wide horizontal for small multiples
- **Colorbar:** Positioned with enough margin to not overlap adjacent elements
- **Annotation:** Canton labels on maps, value labels on bars

### Language

- English throughout, except ASTRA-specific terms
- When mixing: always explain German terms parenthetically
- Example: "Personenwagen (passenger cars, ASTRA classification)"

## Conventions

- `mappings.yaml` drives all classification — edit mappings, not code
- Unknown values → "Other" bucket + `warnings.log`
- `validate.py` cross-checks totals against `reference.yaml` (auto.swiss data)
- `warnings.log` is unified: unmapped values + plausibility checks
- Raw data not committed (~1GB), only aggregates, reports and charts
- Charts regenerated on every pipeline run via GitHub Actions
- Archive year range is derived from current date — no hardcoded end year

## CI / GitHub Actions

- **Schedule:** 25th of each month at 08:00 UTC, with a retry on the 28th. Scheduled runs skip publication when no new month has settled. A missing prior month on the 28th fails the run.
- **Cache:** Raw data (~1GB) is compressed with zstd and cached between runs. Cache key includes `github.run_id` so each run saves its progress even on timeout.
- **Incremental downloads:** `download.py` uses HTTP `If-Modified-Since` to skip unchanged files. Downloads write to `.tmp` files and atomically rename on completion — partial downloads from killed processes are cleaned up on next run.
- **Soft timeout:** `DOWNLOAD_TIMEOUT=3600` (60 min) stops starting new downloads before the 75-min job timeout, leaving headroom for cache save + processing steps.
- **Cache restore:** Uses `restore-keys` prefix matching so partial caches from earlier runs are reused. Extract condition uses `hashFiles()` (not `cache-hit`) since prefix matches don't set `cache-hit=true`.

## Data Notes

See [METHODOLOGY.md](METHODOLOGY.md) for full details on data source, ASTRA vs auto.swiss differences, validation tolerances, geographic scope, temporal rules, and known limitations.

## File Structure

```
scripts/
  download.py     # Fetch raw data from ASTRA (incremental, cached)
  process.py      # Parse + aggregate → data/processed/
  hybrids.py      # Hybrid classification and type approval votes
  metrics.py      # Publication cutoff, shares and ranks
  integrity.py    # Staged release checks
  validate.py     # Recheck integrity and compare annual auto.swiss figures
  project.py      # Year-end projection → data/processed/projection.json
  chart.py        # Generate charts → charts/
  report.py       # Monthly Markdown and briefing/dashboard JSON
data/
  raw/            # NEUZU-*.txt (gitignored, ~1GB)
  processed/      # Aggregated CSVs + metadata.json
  ch-cantons.geojson, cantons.json  # Full and simplified canton geometry
tests/
  test_utils.py   # Pure-function tests (chart, process, report)
charts/           # Generated PNGs, GIFs and interactive JSON frames
index.html, dashboard.js, dashboard.css  # Monthly briefing and interactive charts
reports/          # Monthly markdown reports (YYYY-MM.md)
mappings.yaml     # Brand origins, groups, fuel types, colors, model overrides/merges/segments + brand-overrides + mapping-warnings
reference.yaml    # auto.swiss totals for plausibility checks
warnings.log      # Unified: unmapped values + plausibility checks
METHODOLOGY.md    # Single source of truth: definitions, classifications, assumptions
.github/workflows/update.yml  # Monthly CI pipeline
.github/workflows/test.yml   # pytest + coverage on push/PR
```
