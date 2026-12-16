# Methodology

This is the source of truth for Swiss Vehicle Stats. See the [pipeline and downloads](README.md), [classification tables](mappings.yaml), [annual references](reference.yaml) and [chart guide](AGENTS.md). Version 4.0 applies to the entire series in the 16 December 2026 release. Older reports are snapshots under the rules and data available at publication.

## Source and statistical population

The Swiss Federal Roads Office supplies [ASTRA/IVZ new registration data](https://opendata.astra.admin.ch/ivzod/1000-Fahrzeuge_IVZ/1200-Neuzulassungen/1210-Datensaetze_monatlich/). We read one annual tab-separated archive from 2016 onward and the current file, NEUZU.txt. The unit is a new registration. A registration need not represent a retail purchase, a resident's choice or the location of use. Fleet registrations and direct imports can affect comparisons.

Keep ordinary passenger cars, ASTRA Fahrzeugart (vehicle type) code **001**. Trim and zero-pad codes. Only when the entire code column is absent, match Personenwagen (passenger car) exactly after trimming and case folding. Report disagreements and use the code. Heavy passenger cars have a separate classification. The change from a substring match removed 674 records including 50 fully electric cars in the audit through September 2026. Keep code 001 records above 3,500 kg gross weight and flag them for review. Two such records remain in the December extract.

### Geographic scope

The market covers **Switzerland and Liechtenstein** in the shared register. It includes every registration code, including unrecognized codes, which trigger a warning. Nationwide totals include 2,879,858 registrations through November 2026. The canton map and regional brand comparison use only the 26 Swiss cantons. The map's market comparison uses all codes.

| Outside the 26 cantons | Registrations since January 2016 | Interpretation |
|---|---:|---|
| FL | 19,232 | Liechtenstein |
| M | 3,360 | Likely military, inferred from fleet and plate patterns |
| A | 94 | Possibly federal administration, unconfirmed |
| P | 9 | Unknown |
| BA | 7 | Unknown |

The last four codes do not establish foreign origin. Their interpretation has no effect on the filters.

### Publication calendar

Use ASTRA Datenstand (source date) from the current file. A month settles on the **16th of the following month**. For example, 1–15 January includes data through November and 16 January includes December. Record the date, last settled month and methodology version in metadata.json. Exclude later records from every aggregate and from the type-approval evidence. The job runs on the 25th at 08:00 UTC and checks again on the 28th. If the preceding month is still missing on the 28th, the workflow reports a failure. A scheduled run with no newer settled month stops before publication.

In the earlier audit population, November 2026 rose from 20,511 on 1 December to 20,914 on 16 December. The code 001 filter brings the latter count to 20,905. Waiting avoids the most recent partial extract. Revisions remain possible, including the 0.67% January 2026 drop observed in June. A change of at least 0.5% in either direction to a previously settled monthly total raises a warning. The archived reports retain their original figures. Archive cards on the site use recomputed totals.

## Powertrain classification

Map Treibstoff (fuel) in mappings.yaml. Resolve petrol and diesel hybrid rows in [hybrids.py](scripts/hybrids.py) using the first applicable rule. Each record has one final fuel. The monthly [evidence table](data/processed/hybrid_resolution.csv) records the deciding method.

| Method | Decision |
|---|---|
| rex | Electric with range extender counts once as a plug-in hybrid (PHEV). |
| code | OVC-HEV means plug-in. NOVC-HEV and NOVC-FCHV mean non-plug-in. |
| electric | Positive El-Verbrauch (electricity consumption) indicates a plug-in. |
| name | A reviewed plug-in expression in Typ1 (model description) indicates a plug-in. |
| approval | At least three other informative hybrids with the same type approval must agree by at least 90% on either outcome. |
| co2 | For positive emissions, classify as plug-in at or below 50 g/km under NEFZ through 2021 or 80 g/km under WLTP from 2022. Higher values imply non-plug-in. |
| unknown | Keep Hybrid (plug-in unknown) as a separate category. Missing and zero emissions supply no evidence. |

For approval votes, use all settled years, exclude range extenders and remove the target's own vote. Ignore blank and placeholder numbers such as IVI and X. Positive electric use, a reviewed name or positive CO₂ at most 50 g/km gives a plug-in vote. Otherwise CO₂ of at least 90 gives a non-plug-in vote. Other rows abstain. Inferred approvals never vote. New data can revise older classifications.

**Cross-check.** Among 124,313 hybrids in 2016–21 with clear emissions, approval peers supplied a verdict for 121,668 and disagreed in 15 cases with the target's own emissions withheld. The name rules flagged 41 high-emissions rows as plug-ins. Emissions are an imperfect proxy. The following comparison uses the previous published series and the rebuilt ordinary-car population. Both include diesel plug-ins and range extenders.

| Year | Previous PHEVs | Revised PHEVs | Unresolved hybrids |
|---|---:|---:|---:|
| 2016 | 2,244 | 3,096 | 31 |
| 2017 | 2,493 | 3,488 | 31 |
| 2018 | 2,462 | 3,692 | 32 |
| 2019 | 2,360 | 3,356 | 48 |
| 2020 | 12,379 | 13,905 | 68 |
| 2021 | 10,970 | 21,344 | 3,318 |
| 2022 | 16,337 | 18,641 | 262 |
| 2023 | 21,728 | 23,276 | 327 |
| 2024 | 20,064 | 20,781 | 164 |
| 2025 | 25,455 | 26,108 | 325 |

### Aggregate categories

[metrics.py](scripts/metrics.py) divides each count by all registrations in the same population and period. A zero denominator yields null. The report and site use the same unrounded values. Share changes are percentage points. Absolute changes and growth rates compare counts.

| Measure | Included fuels |
|---|---|
| Fully electric (bev) | BEV |
| Plug-in (plugin) | BEV, PHEV including range extenders, Diesel PHEV |
| Plug-in and hydrogen (ev_broad) | All plug-ins plus Hydrogen |

All three exclude conventional and unresolved hybrids. The plug-in upper scenario counts every unresolved hybrid as a plug-in. This quantifies missing information only. In 2021 the plug-in share was 22.3%, rising to 23.7% under that scenario. Hydrogen, gas and residual fuels remain separate rows in the detailed report.

## Brand and corporate classification

Use three separate dimensions in mappings.yaml. Brand origin follows the project's heritage assignments. The corporate group groups marques for manufacturer comparisons. Owner country records the controlling shareholder's country where classified. Manufacturing location is independent. A missing mapping falls back to Other for that dimension. The original brand stays in brand totals.

- **China-branded** requires Chinese heritage. Lynk & Co is assigned to China. MG and Maxus retain British heritage.
- **China-owned** requires explicit Chinese control. This includes Volvo, Polestar and Lotus under Geely, and MG and Maxus under SAIC. Leapmotor remains in this group. The project's ownership rule distinguishes a minority stake and an export sales venture with Stellantis from control of the marque.
- **Joint venture** takes priority over ownership. Smart is a Mercedes-Benz–Geely joint venture. Keep it in the Mercedes-Benz corporate group, separate from Chinese control and Geely totals. The dashed comparison includes Smart once. Current assignments apply to all years, including Smart registrations before the venture. This convention supports consistent comparisons over time and cannot reconstruct ownership on the registration date.

The eight manufacturer blocs are mutually exclusive. Assign joint ventures and Chinese control first, then Tesla, Volkswagen Group, other European, Korean, Japanese or Other according to [bloc()](scripts/process.py). Divide by all fully electric registrations over the same trailing 12 months. For the separate China-branded fuel chart, combine petrol and diesel plug-ins, combine non-plug-in hybrids and keep unresolved hybrids separate. The window starts when rolling volume reaches 5% of its peak. Market entry markers require 300 cumulative BEVs and a month with at least five followed by activity within the next three available months. A qualifying final month is provisional.

### Model Normalization

Apply reviewed model_splits expressions first to the upper-case model description with whitespace removed. Examples include BYD Atto 2 and 3, Seal U and Seal 6, Hyundai Ioniq 5, 6 and 9, Ford Transit Custom and VW ID.Cross. On Mercedes-Benz van descriptions, a leading three-digit designation starting with 1 maps to Vito and 2–5 to Sprinter. These are heuristics. Review the 12-month raw-name audit when a new description and second token reach 20 registrations in their first month. Keep the uppercase model_id for case-independent joins. Reconcile missing names separately in unnamed_by_month.csv.

For remaining model-level analytics (`chart_model_race`), ASTRA's `Marke` + `Typ1` columns are normalized into a stable model key by `process.normalize_model()`:

1. **Override match (longest-prefix wins)** — `mappings.yaml > model_overrides` provides operator-curated splits (e.g. `Toyota Yaris Cross` is distinct from `Toyota Yaris`) and merges (e.g. `MITSUBISHI SPACE STAR` reunites a two-token nameplate that the auto-rule would split as `MITSUBISHI SPACE`). Override values are the proper-cased display label.
2. **Duplicate brand cleanup** — some ASTRA `Typ1` values repeat the brand before the model (`AUDI RS6`, `POLESTAR 2`, `HONDA E`). The repeated brand prefix is stripped before parsing, except for DS where `DS` is part of the model name (`DS 7`, `DS7CRB`).
3. **Auto-rule (default)** — brand + first `Typ1` token, with regex specials for marques whose `Typ1` ASTRA writes inconsistently or at the wrong grain:
   - **Tesla:** `MODEL Y` / `MODELY` / `MODEL3` all collapse to `TESLA MODEL <X>`
   - **VW ID family:** `ID.3 PRO 150 KW` / `ID.3PROS150KW` / `ID4` all collapse to `VW ID.<N>`; `ID. BUZZ GTX` → `VW ID.BUZZ`
   - **BMW series:** the trim digits are engine codes, so `320D` / `M340I` / `118I` collapse to `BMW 3/3/1 Series`; full M cars fold too (`M3` / `M3COMPETITION` → 3 Series). X SUVs, `i`/`iX` electrics and `Z4` stay distinct (`X1XDRIVE20D` → X1, `i3s` → `i3`).
   - **Mercedes-Benz:** model names are class letters or letter groups and the digits are always engine displacement, so the model is the leading alphabetic run (`GLA200` → GLA, `C 220 d` → C, `V250d` → V). **AMG folds into the base** — the class after `AMG` decides it (`AMG C 63` → C-Class, `AMG GLC 43` → GLC); the standalone `AMG GT` keeps its own line. `MERCEDES-AMG` (a separate `Marke`) is treated as Mercedes-Benz.
   - **Audi RS/S:** performance trims fold into the base A/Q line (`RS 3`/`S3` → A3, `RS Q8`/`SQ7` → Q8/Q7, `TTS` → TT). `R8` and the `e-tron GT` sport sedan stay standalone (the GT is kept distinct from the `e-tron` SUV).
   - **Mini:** body-style/trim-first names collapse to nameplates (`3DOOR COOPER S`, `5DOOR ONE`, `COOPER S` → Mini Cooper; `COOPER S CLUBMAN` → Clubman; `COUNTRYMAN SE` → Countryman).
   - **Porsche:** concatenated trim/body suffixes fold back to the base nameplate (`911CARRERA` → 911, `TAYCAN4S` → Taycan, `CAYENNET` → Cayenne).
   - **Cupra:** concatenated trims/batteries fold to the nameplate (`FORMENTORE-HYBRID` → Cupra Formentor, `BORN170KW...` → Cupra Born, `LEONSP` → Cupra Leon). The proper-case label matches the SEAT-era `model_overrides`, so Marke=CUPRA and historical Marke=SEAT rows land on one key.
   - **Lexus:** 2–3 letter names, digits are hybrid trim — leading letters win (`RX450H` → RX, `NX450H+` → NX).
   - **Land Rover:** the `RR ...` / `RANGE ROVER ...` family spans three segments, so it's split by sub-model — Evoque (Compact SUV), Velar (Mid), Range Rover Sport + full-size Range Rover (Large). Discovery / Defender are separate keys.
4. **Empty / NaN guard** — rows with missing brand or `Typ1` (including pandas-stringified `"nan"`) appear in the separate unnamed count.
5. **Key merge (`mappings.yaml > model_merges`)** — a final pass collapses normalized keys that are the same nameplate split by ASTRA spelling (`SKODA OCTAVIAC` → Skoda Octavia, `VW PASSATV` → VW Passat, `HYUNDAI SANTA`/`SANTAFE` → Hyundai Santa Fe) and applies proper-case display labels (`MERCEDES-BENZ C` → Mercedes-Benz C-Class). This layer exists because `model_overrides` matches the raw `Marke Typ1` by space-prefix and can't reach the body/trim suffix ASTRA concatenates onto the model token with no space. Only merge genuinely identical nameplates — not distinct models (Fiat 500 vs 500X) or engine/trim variants.

Refresh `model_overrides` and `model_merges` every couple of months as new spellings appear.

### Market Segment

Each canonical model is tagged with a market segment (`mappings.yaml > model_segments`, emitted as the `segment` column of `model_by_month.csv`) for cross-maker comparison — BMW 3 Series, Mercedes C-Class and Audi A4 all map to **Compact Executive**. The map is scoped to premium/luxury makers; everything else is `Other`. The brand-fold rules above are the prerequisite: AMG/RS/M variants inherit their **base model's segment** (M3 sits with the 3 Series), and because they're folded into the base, the segment volume is complete — no separate "performance" bucket that would be lopsided across makers (ASTRA records AMG/RS differently than BMW M).

For a segment-by-maker comparison, the `brand` column on `model_by_month.csv` rolls `MERCEDES-AMG` (a separate ASTRA `Marke`) into Mercedes-Benz so a maker isn't split in two. This rollup is scoped to the model data — the global `_brand` and the brand-level charts are unchanged, and `chart_model_race` groups by model and ignores brand.

Historical `SEAT CUPRA ...` rows are normalized to Cupra model labels and rebranded to `CUPRA` in `model_by_month.csv`; this model-level rebrand is also scoped away from global ASTRA brand totals.

`mappings.yaml > model_mapping_warnings` defines a watched-brand list and count threshold. During processing, any watched brand with a high-volume model key still assigned to segment `Other` is written to `warnings.log` as `model_segment:<brand>:<model>:<count>`. This is the maintenance signal for new models, changed ASTRA spelling, or a normalization artifact that should be added to `model_overrides`, `model_merges`, or `model_segments`.

**Known aggregation artifacts:** a bare fallback `TOYOTA GR` key is filtered from `chart_model_race` via `MODEL_ARTIFACTS` in `scripts/chart.py`; current GR Yaris / GR86 / GR Corolla rows are split by `model_overrides`. A small tail of unparseable `Typ1` junk falls to segment `Other` and is excluded from segment charts.

---

## Ranks, trends and regional comparisons

Rank the full market by registrations before selecting ranks 1–10. Equal counts share a rank, marked with =, and skip the next position. Include all brands tied at the boundary. Shares always use the full market. Show complete calendar years and compare a partial year only to the same months a year earlier. Entries and exits refer to the preceding comparable top ten. Monthly tables compare with the same month a year earlier. The briefing's changes by group use absolute year-over-year differences in registrations.

Rolling brand and canton series start in January 2016 with the available history until 12 months accumulate. Cumulative brand totals start at the same date. The model comparison starts in January 2020 and subtracts the previous 12 months from the latest 12. JSON and GIF versions use the same dated frames.

**Location quotient (LQ).** Over the latest 36 settled months, divide each brand's share of all BEVs in a canton by its share of all BEVs across the 26 cantons. Calculate both denominators before displaying the six largest brands. A quotient of 2 means twice the reference share. Show ≈ when the reference share lies within p ± 1.96 × √(p × (1 − p) / n), where p is local share and n is the canton's BEV count. Show a dash for missing denominators. This approximate screen treats the reference as fixed and cannot establish buyer preference or adjust for fleet concentration.

## Year-end projection

Multiply settled year-to-date registrations by the mean of earlier full-year to same-period ratios. Exclude 2020 and 2021 from both training and scoring. Require at least two settled months in the source year and three prior test years. For each eligible year from 2017, train on earlier years only. Use the target's final total only to calculate (forecast / actual) − 1. Multiply the current forecast by the largest absolute error at this cutoff to obtain the half-width. The chart rounds to thousands. The range describes past misses and carries no guaranteed coverage.

Each cutoff below has seven tests covering 2017–19 and 2022–25, using revised historical data available on 16 December 2026. A real-time forecast would have used earlier versions of those records.

| Last month included | Mean absolute error | Largest absolute error |
|---|---:|---:|
| February | 3.57% | 9.38% |
| March | 2.52% | 5.45% |
| April | 2.83% | 4.59% |
| May | 2.96% | 4.97% |
| June | 2.65% | 4.97% |
| July | 2.68% | 6.09% |
| August | 2.45% | 4.90% |
| September | 1.40% | 2.34% |
| October | 1.17% | 2.24% |
| November | 0.83% | 1.49% |

## Validation and maintenance

**Publication failures.** Require the expected raw files, readable rows, supported schemas, valid registration periods and a valid source date. Build in a clean temporary directory. [Integrity checks](scripts/integrity.py) verify the settled calendar, nonnegative integers, unique keys and cross-table totals, including named plus unnamed models, hybrid evidence, brands, cantons, color and BEV counts. Reject regressions in source or publication dates. Only validated files replace the processed tables. A failing workflow cannot reach the commit step.

**Review warnings.** Inspect [warnings.log](warnings.log) for mapping gaps, unexpected codes, revisions, monthly totals outside 5,000–45,000 and changes over 50% from the previous month outside 2020–21. Review missing ownership for brands with at least 20 BEVs in the latest 12 months. Special treatment of joint ventures is intentional.

**Independent annual comparison.** Each January, transcribe total, BEV, PHEV and non-plug-in hybrid counts from the December cumulative column I of the auto.swiss MOFIS passenger car workbook into reference.yaml. Record workbook, sheet, scope and MOFIS date. Use null for an unavailable split, as before 2020. The 2021 cumulative total is 238,481. Monthly snapshots can contain revisions, so summing them gives a different answer. Compare complete years only. Warn on missing years or absolute differences above 0.5% for totals and BEVs or 2% for either hybrid category. ASTRA remains the published series. The December 2026 build flags 2020 PHEVs and 2021 PHEVs and non-plug-in hybrids.

## Reconstructing retired downloads

Sum count over all settled periods for the following groupings. Use the mappings from the same release and retain Other for unknown values.

| Retired file | Grouping |
|---|---|
| fuel_totals.csv | Group fuel_by_month by fuel_type. |
| drive_totals.csv | Group drive_by_month by drive. |
| origin_totals.csv | Map brand_by_year brands through brand_origin and group by country. |
| continent_totals.csv | Map each origin country through country_continent and group by continent. |
| group_totals.csv | Map brand_by_year brands through brand_group and group by corporate group. |

Retire usage_totals.csv entirely. Plate color alone cannot distinguish private and commercial use.

## Methodology Changelog

| Date | Version | Change |
|------|---------|--------|
| 2025-03 | 1.0 | Initial classification: all "Benzin/Elektrisch" mapped to PHEV |
| 2025-03 | 2.0 | **PR #4:** Split "Benzin/Elektrisch" into PHEV vs HEV using Hybridcode + CO2 fallback. Added HEV(Petrol) and HEV(Diesel) categories. REX reclassified from BEV to PHEV. |
| 2026-07 | 3.0 | **Chinese BEV brands:** Added the `owner_country` ownership dimension (China-owned vs China-branded blocs) and two dashboard charts. `china_bev_share` overlays the T12M China-owned / China-branded / Tesla share lines (with a Geely-concentration callout and a China-owned-passes-Tesla marker) on a compressed 100%-stacked manufacturer-bloc strip (`process.bloc()`, 7-bloc partition). `china_powertrain_mix` shows the China-branded powertrain collapse + PHEV-share "second wave" panel with per-brand market-entry ▲ markers (`ENTRY_MIN_MONTHLY = 5`, brands ≥300 cumulative; new `brand_powertrain_by_month.csv` output). MG and Maxus `origin` corrected China → United Kingdom (heritage); Chinese ownership carried by `owner_country`. Report gains China-owned-share, bloc-rank, and China-branded-PHEV-share Headlines. |
| 2026-12 | 4.0 | Ordinary passenger car code 001, CH and FL scope, hybrid evidence and upper scenario, separate hydrogen, settled calendar, model splits, joint ventures, updated ranking and regional comparisons, annual checks and forecast backtests. |
