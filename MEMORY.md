# Memory Log

## 2026-12-11 — Standardized index columns carry the scale
`get_standard_index` now names the sum and index columns `<varfield>_acc_<scale>` and `<index_name>_<scale>` (e.g. `ppt_acc_3`, `spi_3`), through the new `get_standard_index_fields(scale)`. The figure filename uses the same suffix (`_spi_3`). Reason: the scale is part of the method and was lost once the table left the series; a suffix travels with each column and lets tables of several scales be merged. Rejected: a repeated `scale` column (lost on column selection, collides on merge) and `df.attrs` (dropped by pandas and CSV). The separator is always `_`, so `rsplit("_", 1)` gives the scale. The low-level `plans.stochastic.indices` keeps generic names. Breaks the T11–T14 column names (unpushed).

## 2026-12-10 — Tutorial `timeseries_14_anomalies` for thresholds, anomalies and SPI/SRI
New notebook in `docs/tutorials/` (stored executed, like the others), listed in `docs/examples.rst` after `timeseries_13_synthetic`. Covers highlights (solid, one side, gradient), `get_anomaly`/`view_anomaly`, `get_spi`/`view_spi`, saving and loading fits with `refit=False`, and `to_streamflow` then `view_sri`. Fits are saved to a temp folder, so the docs build leaves no files behind.

## 2026-12-10 — Standardized indices (SPI, SRI) on water balance series (handoff 2, T11–T16)
- New module `plans/stochastic/indices.py` (decided in the handoff, against the usual "no new module" rule): record intervals (timestamp is the start), monthly totals split by time with `min_coverage`, per-month fits (`gamma`, `lognormal`, `pearson3`, zeros apart), index clipped to +/-5, discharge to depth.
- `WaterBalanceSeries`: class attributes `index_name`/`index_distribution` (rain `spi`/gamma, streamflow `sri`/lognormal, others `std_index`/gamma); `get_standard_index(scale, distribution, min_coverage, refit)`, `get_standard_index_params()`, `save_index_params()`/`load_index_params()` (JSON, NaN as null), `view_standard_index()`, and `get_spi`/`view_spi`, `get_sri`/`view_sri` wrappers. Fits live in `index_params` (table) and `index_fits` (metadata by scale).
- `DischargeSeries.to_streamflow()` needs `upstream_area` (km2).
- Shared builder `TimeSeries._get_anomaly_style_series()` serves anomaly and index views.
- Not in this round: stock series (soil moisture), SPEI, SPI rasters.

## 2026-12-10 — Threshold highlights and anomalies in `TimeSeries` (handoff 2, T1–T9)
Built from `prompts/plans_handoff_2.md` on `main`, one commit per step; the run log with assumptions sits in that file (git-ignored).
- Views: series, histogram and CDF always share the y limits. Mean lines default to dashed `"0.35"` everywhere; comparisons and collections no longer force them to the series color. Collections got `color_mean`/`linestyle_mean` (None keeps each series' own).
- New view specs: `threshold` (number or `"mean"`), `threshold_side`, `threshold_step` (gradient bands), `color_above/below`, `cmap_above/below`, `threshold_label`, `color_by_side`. Fills end at the exact crossings, follow `steps-*` and keep gaps. Ignored in the `epochs` layout and in comparisons (`view_compare_times_series` sets `threshold` to None).
- Breaking: `get_anomaly()` uses time-of-year normals (`normal_period`, `normal_window="15D"`, `normal_window_day="1h"`) and returns `normal` and `sd`; `anomaly_rel` is now percent of the absolute normal. `get_normal()` unchanged.
- New `get_anomaly_series(kind)` (plain `TimeSeries` with presets) and `view_anomaly(kind)`.
- A period end at midnight (e.g. `"2001-01-01 00:00"`) is read as a date and includes the whole day.

## 2026-12-10 — `analysis_sav` computes the cell area from the DEM
`cell_area_m2` moved from required to optional (default `null`): `null` uses `Raster.get_cell_area()` of the loaded DEM (geographic grids use the 111111 m per degree approximation); a given value still overrides it, so old configs keep working. The value used is logged. New `TestSAVCellArea` in `test_tools` runs the tool on the toy DEM (30 m) and checks the computed area gives the same table as `cell_area_m2 = 900`.

## 2026-12-10 — CI fix: `imageio` is now a lazy import in `analysis_sav`
CI failed to import `tests/unit/test_tools.py`: `analysis_sav` imported `imageio` at module level, but `imageio` is not a declared dependency, so the tool could not even be imported on a clean install. It is now imported only inside the `make_gif` branch, with an ImportError that says how to install it. No new dependency was added; `make_gif` still defaults to true, so a run with views and no `imageio` fails at GIF export. Checked with `imageio` blocked: tool tests pass; full suite 429 OK.

## 2026-12-10 — Design handoff S1–S11 built on branch `design-handoff`
User approved running `prompts/plans_decisions.md` unattended as written, including the warned edits in `src/plans/data`. One commit per step, merged into main by the User; the run log with assumptions sits in that file (git-ignored).
- Fixes: AOI area (count of 1 cells times cell area), geographic cell area, AOI view with 0 as "Outside", `apply_aoi_mask()` keeps only 1, `load_project()` without a project file, `get_basins()` lists only folders with a map. Viridis is the default raster colormap.
- Breaking: `NDVIRasterSeries`, `AETRasterSeries`, `LULCRasterSeries`, `AETSeries` with no aliases; new `PETRasterSeries` and `PET24h`. `climate_series_lulc_*.csv` now has a `pet` column instead of `et` (same values).
- Project file is `data/project_info.toml`, written once, never rewritten; CSV loads with a DeprecationWarning; TOML wins if both exist. The toy now ships TOML (its CSV had a local path).
- Catchments: `catchments/` is the default folder (files.csv changed); `basins/` still read, never renamed; `Catchments` raster, `get_catchment_aoi()`, with silent `basin` aliases.
- Standalone tools read TOML or JSON. New test modules: `test_datasets_Area`, `test_project`, `test_tools` (toy tool runs pin DTO and LULC values). 408 tests pass.
- Pending, not in that run: `hydrology/downscaled.py` keeps its own hard-coded `basins` folders; the trees in `docs/projects.rst` still show `basins/`; the generated file docs (`files.csv` row "Project Info", `docs/includes/files_list.rst`, `docs/data/samples/project_info.csv`) still describe `project_info.csv`; `generate_dto()` and `generate_lulc_series()` ignore tool exit codes; `{basin}` placeholder, `basin.tif` and `use_basin` not renamed (proposed only); relative paths in standalone tool configs not yet tied to the config file's folder; the toy project folder still uses `basins/`.
- Pending, cosmetic: the AOI view metadata panel shows "NaN: 255" from the temporary map's nodata. `dto.tif` stores NaN inside its nodata mask, so masked min/max read as NaN.
- Environment: plain `python` lacks plans (use `.venv`); a machine-wide `PROJ_LIB` points to an old VTP install and breaks `CRS.from_epsg` locally, so tests use a fake CRS. Benchmarks in `tests/bcmk` were skipped, not run against these changes.

## 2026-11-17 — `TimeSeriesCluster.get_trend_map` uses a continuous color scheme
Seen in the GSIM maps: `Univar.get_cmap_norm` with `scheme_cmap="equal"` builds class edges over the data range, then drops those outside `specs["range"]`; with outliers only one edge survived (two flat colors). `get_trend_map` now sets `scheme_cmap="continuous"`. The classing behavior is not changed (open library issue).

## 2026-11-17 — Fix: `arma.get_trend` used an unbounded phi
GSIM run showed phi up to 1.57 (7 gauges >= 0.9), factor up to 1.5e7: the regression estimator (denominator over paired lags only) exceeds 1 with gaps or jumps.
- `get_phi(x, method="regression")` keeps `fit_params` unchanged; new `method="acf"` (denominator over all values, bounded in [-1, 1]) is what `get_trend` now uses, as in Hamed-Rao.
- New test `test_phi_bounded`. False-positive rates unchanged (0.041 / 0.067 / 0.095 at phi 0 / 0.3 / 0.6). 125 tests pass.

## 2026-11-17 — Trend and anomaly methods in `TimeSeries` and `TimeSeriesCluster` (steps 2-3 of spatial_trends)
- `stochastic.arma`: References dropdowns (Theil 1950, Sen 1968, Mann 1945, Kendall 1975, Hamed & Rao 1998), as Ipo asked.
- `TimeSeries`: `get_trend` (slopes per year; raises unless `dtres == "year"`, i.e. aggregate first, `YS-OCT` for hydrological years), `get_coverage`, `get_normal` ("reference normal period"), `get_anomaly` (columns `anomaly`, `anomaly_rel`, `zscore`); internals `_get_window`, `_get_year_step`, `_get_year_grid`.
- `TimeSeriesCluster`: `get_coverage` (fraction plus edge rule), `get_trends(names=...)`, `get_trend_map(trends, field, scale, crs)` -> `GeoUnivar` with symmetric range and `RdBu`.
- Tests: `TestTrend` in `test_datasets_TimeSeries` (8), `TestTrends` in `test_datasets_TimeSeriesCluster` (2). 124 tests pass across the three touched modules.

## 2026-11-17 — `stochastic.arma` trend tests added (step 1 of the spatial_trends plan), awaiting Ipo's soft test
New section `FUNCTIONS -- Trend tests`: `get_phi`, `sen_slope`, `mann_kendall`, `get_trend` (public) and `_get_valid`, `_get_mk_factor`.
- Plain arrays on a regular grid, NaN for gaps, slopes per step (same convention as the rest of `arma`). No `t` argument.
- Memory correction is Hamed-Rao with lag-k autocorrelation = phi^k (AR(1) variant, chosen for stability on n ~ 40-60); phi <= 0 gives no correction. phi is estimated after removing the Sen line.
- `fit_params` now calls `get_phi` for its memory; same result without gaps (existing tests pass).
- Confidence argument named `clevel`, as in `normality`. Seasonal Kendall deferred; `TimeSeries.get_trend` will raise for sub-yearly steps until then.
- `tests/unit/test_stochastic.py`: new `TestTrend` (10 tests). 47 tests pass in `.venv`. Trendless n=40, 1000 runs: false-positive rate 0.04 (phi 0), 0.29 -> 0.09 corrected (phi 0.6), 0.13 -> 0.07 (phi 0.3).

## 2026-11-09 — Probe: dense `records` with a rowid vs `WITHOUT ROWID` (no source change)
Ipo finds the dense layout weak in QGIS (DB Manager cannot read `records`). Scratchpad probe, SQLite 3.49.1 and GDAL 3.10.3, with 20 sites, hourly data for 1 year and 6 specs (about 1.05M values):
- File sizes: wide `WITHOUT ROWID` 4.79 MB, wide with `id INTEGER PRIMARY KEY` plus a unique index on `(site_id, datetime)` 8.09 MB, long layout 74.0 MB.
- Registered in `gpkg_contents`, the rowid table reads in GDAL. The `WITHOUT ROWID` table is listed but fails to read, because GDAL selects `m._rowid_`.
- Open idea: pack `(site_id, datetime)` into the `id` itself, which would keep GDAL reads without the extra index.
- Decision: Ipo keeps `WITHOUT ROWID` as it is for now; the packed-id idea is shelved, not tested.

## 2026-11-09 — `HydrologyDB` wrapped: unit tests and tutorial added
Ipo asked to go ahead without a soft test.
- `test_databases`: new `TestHydrologyDB` (14 tests, one shared database plus small ones where needed). 131 tests pass on the system Python and `.venv`.
- New `docs/tutorials/databases_05_hydrology.ipynb`, listed in `docs/examples.rst` and linked from tutorial 03. Executed with nbclient from `.venv` in the scratchpad; rendered in an isolated Sphinx build, whose one warning was a link to a page left out of it. Full site build not run.
- Error for an unknown site in `append_catchment` reworded.

## 2026-11-09 — `HydrologyDB(FieldDB)` patched, awaiting Ipo's soft test; unit tests and tutorial not yet written
Approved new data folder `src/plans/data/sql/hydrology/` with `catchments.sql` (unique index, insert and rename triggers). Existing SQL files unchanged.
- New API: optional `[catchments]` setup section (`file`, `layer`, `columns_map`, `skip_unmatched`); `append_catchment`, `insert_catchments`, `get_catchments`, `missing_catchments`.
- `SpatialDB` refactor: layer methods take `layer`; new hooks `_layer_geometry`, `_append_layer`, `_read_layer`, `_match_crs`, `_add_columns`, `_check_no_transaction`. `add_columns` is not exposed on `insert_features`.
- Choices made while coding: `append_catchment` always raises on an unknown site; no match at all raises even with `skip_unmatched`; picking reads the key column, then that one row, instead of GDAL `where`, so keys are cleaned like site names.
- Checked: 117 existing tests pass; scratchpad soft test; rules refuse direct GDAL writes (not tried through QGIS); tabs render in an isolated Sphinx build; TOML and JSON examples match.
- Known limits: a refused `overwrite=True` restores the row but its own id changes; deleting or renaming a site outside the API is not guarded; `add_columns` has no way to fill existing rows.

## 2026-11-09 — Design notes for `HydrologyDB`: sites plus an optional `catchments` polygon layer
Ipo's brief: a sites database for water body reaches, where every site exists but a catchment may be missing, and catchments can be appended later, eg `append_catchment(name="CODE002", file="path/to.gpkg")`. Under discussion; no source code changed. Probes ran in the scratchpad.
- Ipo's decision: catchments are passed in `new()` when available, as the standard path. Any missing one is fine, and is appended later (eg drawn or generated by the user).
- Ipo's decisions: `skip_unmatched=True` by default for catchments without a site; at most one catchment per site; `add_columns=False` by default; values can come from a dict, so geometry and attributes are separate on append, with missing attributes left NULL; `overwrite=True` replaces a catchment by delete and re-append.
- Awaiting Ipo: approval for a new SQL file under `src/plans/data/sql/`, and whether attributes must also be settable after the geometry is stored.
- A second layer can start empty and typed next to `sites`, with the database connected; `sites` stays intact.
- Layers made by GDAL have no foreign keys. A unique index and a plain trigger on `catchments` do work, and they also refuse bad inserts coming through GDAL.
- A chosen FID is not honored on append (values shift by position), so a catchment cannot share its site's id that way.
- Plain SQL `DELETE` works on a layer and a later append is fine. Plain SQL `UPDATE`, even of an attribute, fails with `no such function: ST_IsEmpty`.
- Plain SQL `ALTER TABLE ADD COLUMN` works on a layer: GDAL sees the column and appends to it, old rows stay NULL, and the triggers and rtree survive. This answers the 2026-11-06 question on static attributes, except that `UPDATE` is out.
- `gpd.read_file(where=...)` picks features from GeoPackage and shapefile sources; quotes need doubling; a bad column raises and no match returns 0 rows.

## 2026-11-09 — "Catchment" adopted as the term for basin and watershed; applied to the database docs only
Ipo's naming decision for the project, with a wider rollout left for later. Changed only docstrings and notes in `src/plans/databases.py`; the database tutorials had no old terms. In the shapefile example the names are `CatchmentC` and `CatchmentN`, the 10-character forms.

**Remaining rollout, assessed (not started):** lines matching `basin|watershed`, case-insensitive. The counts come from a top-25 list, so files with few matches may be missing; recount before starting.

| Where | Lines |
|---|---|
| `src/plans/qutils.py` | 118 |
| `src/plans/hydrology/downscaled.py` | 42 |
| `src/plans/geo.py` | 38 |
| `src/plans/project.py` | 29 |
| `docs/projects.rst` | 24 |
| `src/plans/hydrology/upscaled.py` | 23 |
| `src/plans/datasets/spatial.py` | 20 |
| `tests/bcmk/test_tools.py` | 16 |
| `docs/theory.rst` | 14 |
| `docs/includes/files_list.rst` | 10 |
| `src/plans/tools/core.py` | 8 |
| `src/plans/tools/analysis_soils_parameters.py`, `analysis_lulc_parameters.py`, `analysis_dto.py` | 7 each |
| `tests/bcmk/test_geo.py`, `docs/tutorials/raster_01.ipynb` | 6 each |
| `src/plans/data/fields.csv`, `docs/includes/files_abstracts.rst` | 5 each |
| `tests/unit/test_databases.py`, `src/plans/data/files.csv` | 3 each |

**Risks, to check file by file (matches were counted, not classified):**
- Matches may be function names, parameters or file conventions that users depend on, so those renames could break the API.
- `src/plans/data/*.csv` needs Ipo's approval (hard rule).
- `docs/generated/`, `docs/jupyter_execute/`, `docs/.jupyter_cache/` and `.ipynb_checkpoints/` also match; they are build output to regenerate, not edit.
- Names like `CatchmentCode` exceed the 10-character shapefile field limit, so examples with shapefile sources must use the cut form.
- `src/plans/data/catalogs/variables.csv` already uses "catchment" in places.

## 2026-11-09 — Setup examples documented with sphinx-design TOML/JSON tabs
First use of tabs in the project (`sphinx_design` was already enabled and declared). Tabs share `:sync-group: setup`.
- Docstrings: module, `DataBase.new` and `SpatialDB`, which also covers the `spatial` section and shapefiles.
- Tutorials: `databases_01` gets a markdown note; in `databases_03_spatial` the sites now come from a shapefile through a TOML setup file. New test `test_new_from_setup_files`; 117 tests pass on the system Python and `.venv`.
- Shapefile and setup behavior, probed: field names cut at 10 characters and the map must use them as read; `layer` not needed; no `.prj` means a layer without CRS; a multi-layer file without `layer` reads the first one with only a warning; TOML refuses single backslashes.
- Checked with an isolated Sphinx build (tabs render) and by parsing the docstring examples (each TOML/JSON pair matches). Full site build not run.

## 2026-11-09 — `SpatialDB` columns map wrapped: unit tests and tutorial 03 updated
Ipo skipped the soft test and asked to finish.
- `test_databases`: `TestZonesDB` moved to generated ids, new `TestSpatialColumns` (one database). 116 tests pass on the system Python (geopandas 1.1.2) and `.venv` (1.2.0).
- `databases_03_spatial`: prose and code updated, `columns_map` shown on rivers (`area_km2`) and sites (`name` from `station`, plus `operator`); executed with nbclient from `.venv` in the scratchpad. Only cells 7 and 27 changed output. Tutorial 04 needs no change. Full Sphinx site build not run.
- INMET build scripts in `prompts/outputs` left as they are: Ipo says that dataset was only a local test, so no follow-up is needed.

## 2026-11-09 — `SpatialDB` columns map patched, awaiting Ipo's soft test; unit tests not yet updated
Supersedes the recommendations in the entry below. Ipo chose agnostic physical `id`/`name` columns, so no `LabDB` layer key and no change in `src/plans/data`.
- `[spatial.columns_map]` and `insert_features(gdf, columns_map=None)` take `{layer_col: source_col}`. Named `columns_map` to match the existing parameter. Only mapped columns enter the layer; `name` defaults to a source `name` column; `id` and `geometry` are reserved. Ids are always generated.
- Names: text or integer, stripped, unique; floats, missing and blank refused.
- Append now reorders to the layer's field order and refuses unknown columns, text in numeric fields and fractions in integer fields. Field types come from `PRAGMA table_info`: pandas dtypes change with NULLs, and geopandas `rows=0` reads the whole layer, so the CRS read uses `rows=1`.
- `test_databases`: `TestZonesDB.setUpClass` errors on old ids `[10, 20]`. On a scratchpad copy with those ids changed, 3 of 108 fail, all old-id expectations (`test_wide`, `test_insert_features`, `test_layer_keeps_ids_and_columns`). Tutorials 03 and 04 code cells ran as scripts; saved outputs and prose not reviewed.
- INMET build scripts in `prompts/outputs` rely on source ids and extra columns, so they need updating before the next build.

## 2026-11-09 — Design review (not implemented): layer key and attribute columns; append bug found
Ipo's proposal: a declared unique source column becomes `site_name` (string), `site_id` is always generated, and other columns enter only through an explicit map. No source code changed; probes ran in the scratchpad only.
- **Bug confirmed in `insert_features`:** GDAL append writes attributes by position, not name. Swapped columns exchange values, a new numeric column lands in an existing one with no warning, and a gdf with `name` not first stores another column as the key after the name checks passed. A new text column in a numeric slot becomes 0.0 with only a RuntimeWarning.
- GDAL findings: no id column gives ids 1..n; `FID="site_id"` works and accepts foreign keys; a source column named like the FID is taken as the id, so it must be dropped.
- Recommended to Ipo, awaiting decisions: one `columns_map` `{db_col: source}` instead of `column_unique` plus `rename` (matches the existing direction); physical `site_id`/`site_name` columns, with a separate layer key because `LabDB._FEATURE_KEY` is `mixture_id`; accept str and int names, reject float.
- Needs approval when implemented: `sql/spatial/layer.sql`, `sql/spatial/records.sql`, `sql/lab/samples.sql`.

## 2026-11-06 — Operation session: INMET hourly SitesDB build started
`prompts/outputs/inmet_hourly/build_sitesdb.py` -> `inmet_hourly.gpkg` (564 stations, 9 specs, ~547M records, est. ~44 GB). Full dataset chosen by Ipo.
- Source `rad` overflowed its SMALLINT packing (>3276.7 kJ/m2 wraps negative); Ipo chose to load as is, so negatives get flagged suspect.
- Pressure hPa -> kPa, humidity % -> fraction; statistics: instant (ap, tas, tdp, hur, windd), sum (p, rad), maximum (windg), mean (winds).
- Loaded station by station (source fid blocks, one transaction each) to fit memory.
- Run killed by Claude Code (system low on memory) at station 76/564 after 57 min; 6 GB partial file kept. Per-station time grew ~10 s -> 60-90 s (index upkeep), so a full run as written would take many hours. Not restarted.

## 2026-11-06 — Operation session: INMET daily SitesDB built
Built `prompts/outputs/inmet_daily/inmet_daily.gpkg` (SitesDB, 135 stations, 9 specs, 20.4M records, 1.7 GB, ~8 min) with `build_sitesdb.py` in the same folder. No source code changed.
- Site `name` = INMET station code (stable key); official station name kept as `label`; site id = source `id_station`.
- Humidity converted % -> fraction to match the catalog domain `[0U1]`; all specs use scale 1, offset 0.
- Source no-data (-9999) dropped (`nan_policy="drop"`), batch flag `regular`; 1 negative Piché evaporation flagged suspect.

## 2026-11-06 — OPEN DESIGN (not implemented): static attributes of spatial features
**Current behavior:** `SpatialDB.new()` copies every source column into the layer (`id`, `name`, `geometry` plus extras such as `area_km2` and `code`). They are untyped, have no units and are undocumented. What `insert_features` does with columns new to the layer is untested.

**Agreed split (Ipo):**
- Attributes that change over time and are numeric (eg % forest cover per year) are records with a spec.
- Fixed attributes, numeric (basin area, which Ipo finds controversial but not time-varying) or descriptive (operator company, river name), are attributes, not records.
- Ipo is wary of the database carrying information beyond what querying needs, and of the burden of documenting columns.

**Proposal under discussion (Claude):**
- Keep the layer as the wide attributes table, instead of a separate `attributes` table, which would duplicate it and not show in QGIS.
- Policy: the core (queries, keys, checks) never uses attributes; they serve analysis through `get_features()` and merge.
- Optional documentation through the GeoPackage schema extension `gpkg_data_columns` (title and description per column), possibly fed from `[spatial.columns]` in the setup. Do not refuse undocumented columns.
- A possible `add_attribute(name, values, description=...)`.

**Before deciding:** test in the scratchpad that plain-SQLite `ALTER TABLE ADD COLUMN` and `UPDATE` of non-geometry columns work with the GDAL triggers, and that GDAL reads `gpkg_data_columns` back (as aliases/comments). Next step options given to Ipo: (1) run that test and propose code, or (2) only document the current behavior and policy in the `SpatialDB` docstring.

**Other pending items from this session:**
- `GeoUnivar` `edgecolor_map="none"` default hides lines; fix in `analyst.py`.
- Vault fixes to mirror: HYC100 Discharge stub; aliases RAIN, FS and SRVI.
- The water quality glossary is to become vault notes.
- Possible `static` statistic.
- LabDB loaders for the lab results tables.
- A standards/thresholds table.
- Full Sphinx site build not yet run.

## 2026-11-06 — Four database tutorials added to `docs/tutorials` and listed in `examples.rst` after `univar_03_geo`
- `databases_01`: DataBase, one station, monthly temperature and rain; void and suspect flags, long and wide queries, metadata.
- `databases_02_semispatial`: a 30-station network; external station GeoPackage joined with `merge`; GeoUnivar map; spatial selection to ids.
- `databases_03_spatial`: ZonesDB grid, PathsDB river network, SitesDB with `insert_features` from UTM, and SpatialDB with mixed geometries.
- `databases_04_lab`: LabDB with turbidity, pH (triplicate) and sodium (non-detects at LOD 0.5); a custom sources catalog; a blended mixture; unknown analysis dates; storage time.

The notebooks were generated from cell lists in the scratchpad and executed with nbclient, so they are saved with outputs. They render without warnings in an isolated myst-nb build.

**Found:** `GeoUnivar`'s default `edgecolor_map="none"` makes lines invisible (the edge color is the line color). The tutorial sets it to `None`; this is a candidate fix in `analyst.py`. Also fixed the `pH` title (had been capitalized to `PH`) in `catalogs/variables.csv`.

## 2026-11-06 — Docs: catalog pages `variables`, `statistics` and `flags`, generated from the shipped CSVs on every Sphinx build
`dev/docs.py` was left untouched (hard rule). Instead, `docs/conf.py` runs `build_catalog_pages()` at import: stdlib `csv`, since conf mocks pandas. It writes list-table includes to `docs/generated/catalogs/` (git-ignored, and added to `exclude_patterns`). Pages are `docs/variables.rst`, `statistics.rst` and `flags.rst`, published at the site root and linked from a new "Catalogs" section and toctree in `userguide.rst`. Variables get one table per discipline. A hidden RST comment in `system.rst` notes that the model variables must move to the catalog later (Ipo: leave that page as is for now). Checked with an isolated Sphinx build in the scratchpad (no warnings); the full site build was not run because it executes the notebooks.

## 2026-11-06 — `LabDB(SitesDB)` implemented; approved new data folder `sql/lab/` (`samples`, `mixtures`, `mixture_samples`, `records`)
**New `DataBase` hooks:**
- `_sql_path` follows the class hierarchy (child `SQL_DIR` first, down to `base/`), replacing the fixed base fallback.
- `_TABLES` (per-class creation order).
- `_query_source()`, `_TIME_SQL`, `_EPOCH_OUTPUT` and `_WIDE_INDEX` for query_records. `ORDER BY` now uses result-column names.
- `_check_records` became `_prepare_records(df) -> df`, run before the required-columns check. `SpatialDB` uses it to accept a name column (eg `zone_name`, `mixture_name`) in place of the key.
- `SpatialDB._KEY_TABLE` (the table records point to; the layer by default), plus generic `_name_lookup` and `_resolve_names`.

**Rule change:** `__init_subclass__` now renames only inherited hooks; hooks written in a child's body are used as written. This was needed for LabDB's `site_*` query keys. `test_extended_hook_and_grandchild` was replaced by `test_own_hook_and_grandchild`.

**LabDB:**
- `insert_samples` (`site_name` or `site_id`) and `insert_mixtures` (one row per mixture–sample link; without a `name`, each sample becomes its own mixture).
- Queries sort and filter by `sample_datetime` (latest sample of the mixture) and accept `mixture_*` and `site_*` keys. Wide format is indexed by `sample_datetime`.
- 9 tests in `TestLabDB`; 108 tests pass.

## 2026-11-06 — Statistics catalog: `instant`, `sd`, `variance`, `mode` and `count` added after `maximum` (approved data change)
`instant` (alias `inst`) covers non-aggregated values, such as a lab analysis or a station reading, because `specs.statistic_name` is required. `sd` and `variance` are sample estimates (n−1). The aliases are `sd`, `var`, `mode` and `count`. The catalog now has 32 rows; 99 tests pass.

## 2026-11-06 — Statistics catalog: 23 percentiles added to `catalogs/statistics.csv` (approved data change); schema unchanged
Levels are p000, p001, p005 to p095 in steps of 5, p099 and p100, as Ipo specified. Name and alias are both `pNNN`; the symbol is `P_{N}`; the formula is the quantile definition `\inf\{x : F(x) \geq q\}`. p000, p050 and p100 note that they equal the minimum, median and maximum. The catalog now has 27 rows; 99 tests pass.

## 2026-11-06 — Variables catalog rebuilt from the Obsidian vault (55 notes) and the climasano `glossary` layer (97 water quality parameters), 152 variables in all; approved changes to `catalogs/variables.csv` and `sql/base/variables.sql`
- **Schema:** `system` renamed to `category` (vault values: flow, level, ratio, parameter, boundary). New columns: `discipline` (top vault folder, eg Geospatial), `source` and `url`. `theme` is the vault `subject` (eg Spectral Vegetation Indices).
- **Ipo's decisions:** names are lowercased; the glossary goes straight into the CSV, and Ipo will later turn it into vault notes; water quality codes are WQP/WQM/WQB/WQE/WQG plus 3 digits; a one-off builder in the scratchpad, not a module.
- **Fixes made in the CSV only (to mirror in the vault):**
  - HYC100 Discharge left out: a stub with no units or abstract.
  - Duplicated aliases renamed: HYD100 Rainfall PPT→RAIN, HYD211 Standard Streamflow F→FS, RSV001 Simple Ratio SR→SRVI.
  - The 5 glossary parameters listed under both Physical-Chemistry and Metals are named by theme, eg `calcium (metals)` with alias `ca_met`.
- **Assumptions to review:** antibiograms are integer `[1U3]` (S/I/R); presence tests are integer `[0U1]`; daphnia and swim are `(U)` (codes unknown); all water quality rows have category `level`; glossary aliases are its lowercase `parameter`, to match the lab tables.
- `test_bad_domain_fails_creation` now targets the precipitation row by name instead of row 0. 99 tests pass.

## 2026-11-06 — Flags catalog extended; approved changes to `catalogs/flags.csv` and the `CHECK` in all three `records.sql` (base, semispatial, spatial)
- **Positive flags carry a value:** regular 1, suspect 2, raw 3, consisted 4.
- **Flags of 0 or below mean no measured value** and are the only ones allowing NULL: void 0, notanalysed -1, notapplicable -2, nondetect -3 (may hold the detection limit), notanalysed_brcast -4, notanalysed_zone -5. The common ones come first, as Ipo asked. The CHECK is now `value IS NOT NULL OR flag_value <= 0`.
- **`nan_policy` now applies only to NaN rows with a positive flag.** Rows already flagged 0 or below are kept as given; before, `drop` would have lost explicit `notanalysed`/`nondetect` rows. New test `test_no_value_flags_kept`; 99 tests pass.
- **Also decided for LabDB:** `records.datetime` is nullable (NULL = unknown analysis time); lab queries filter and sort by the sampling datetime and return both datetimes. Categorical results (P/N, S/I/R) are coded values explained by the spec, not flags. Unknown units belong to metadata, not to record flags.
- Next: the variables catalog upgrade (Ipo will explain the source), then the LabDB SQL files and class.

## 2026-11-06 — LabDB design decisions (from `prompts/new_features_ideas/plans_databases_sites.md`); `FieldDB(SitesDB)` added as an empty class
The `SitesDB` branch splits into `FieldDB` (in situ) and `LabDB` (laboratory). The LabDB chain is `sites -> samples -> mixtures -> records`.
- `mixture_samples` is a link table (many-to-many), because a mixture with `sample_id` on its own row cannot hold a blend.
- No aliquot table: Ipo's real data comes as one large results table plus the samples used, so the mixture is the abstraction for aliquots and records carry `mixture_id`.
- `LabDB` gets its own SQL files. Mixtures have no datetime: the mix is assumed to be made just before analysis.
- The flags catalog needs to be extended for the lab cases (eg, not detected). Flag set pending Ipo's approval.

## 2026-11-06 — "Feature" naming across the spatial family: `geometry_id` becomes `feature_id` in `SemiSpatialDB`; `SpatialDB` is now concrete (any geometry type, a generic `features` layer, `feature_id`/`feature_name`); approved change to `data/sql/semispatial/records.sql`
Ipo preferred `features`/`feature_id` to `geometries`/`geometry_id`: it follows the naming rules (singular `feature`) and is GeoPackage's own term.
- Renamed: `_GEOMETRY_KEY` to `_FEATURE_KEY`, `insert_geometries` to `insert_features`, `get_geometries` to `get_features`, plus the internals and the semispatial index (`idx_records_spec_feature_id_datetime`). `_GEOMETRY_TYPES` kept its name; `None` now means any type.
- The generic layer is written with `geometry_type="Unknown"` so it is declared `GEOMETRY` and not typed by the first rows (scratchpad probe: a mixed polygon/point/line layer kept correct counts).
- Breaking: old `SemiSpatialDB` files keep `geometry_id`.
- 98 unit tests pass. Benchmark timings (10 s and 15 s) looked slower than the last session, but an A/B run against `HEAD` showed the first run in a process takes about 5.4 s and later runs 8–9 s, whatever the version. This is machine noise, not a regression.

## 2026-11-06 — `SpatialDB` (abstract) with `ZonesDB`, `PathsDB` and `SitesDB`; approved new data folder `sql/spatial/` (`records.sql` and `layer.sql` templates)
Ipo chose one template over three plain copies. The `{layer}` and `{key}` placeholders are filled with `str.replace`, because base SQL comments hold LaTeX braces that `str.format` would break. New no-op hooks in `DataBase`: `_create_table`, `_prepare_file`, `_finalize_file` and `_check_records`.
- `new()` writes the source layer through geopandas first (`FID="id"`, so a source `id` column is kept). It then creates the tables, adds the unique index on `name` and registers the plain tables in `gpkg_contents`.
- The `__init_subclass__` swap also renames the `_name` key (`geometry_name` to `zone_name`).
- `insert_geometries` refuses to run inside a transaction, rejects names already taken and reprojects to the layer CRS. `get_geometries` returns `id` as the first column.
- Tests: `TestZonesDB` (one temp folder) plus `test_spatial_children`. 97 tests pass. A scratchpad check confirmed GDAL lists all tables and keeps feature counts after an append.

## 2026-11-06 — `_GEOMETRY_KEY` refactor of `SemiSpatialDB`; STRICT kept for the spatial family
`__init_subclass__` replaces the inherited key with the child's own in `_RECORD_COLUMNS`, `_QUERY_KEYS`, `_ORDER_BY` and `_WIDE_COLUMNS`. It also renames hooks the child extends from its parent, and it works for grandchildren. `_query_filters` reads the key from the class. Existing semispatial tests pass unchanged; new `TestGeometryKey` (3 tests, no files). STRICT was kept because no old-reader case was named; the limitation will go in the `SpatialDB` docstring.

## 2026-11-06 — Spatial stage scope agreed: geopandas imported at module level (already a runtime dependency in `pyproject.toml`, as in `geo.py`); one layer per database; a name-based query key (`zone_name` etc.); this session covers the `_GEOMETRY_KEY` refactor plus `SpatialDB` and `ZonesDB`
A scratchpad probe (GDAL 3.11.4, SQLite 3.49.1) checked the following. A UNIQUE index on `zones.name` is enforced when appending through geopandas: the append raises `FeatureError` and the feature count stays correct. The `records.zone_id` foreign key rejects unknown ids. A STRICT plain table registered in `gpkg_contents` is read by pyogrio. Still open: older readers, since SQLite before 3.37 cannot open a file that has STRICT tables.

## 2026-11-06 — Spatial stage decision: child classes rename `geometry_id` to `zone_id`, `path_id` and `site_id`
This closes the open point in plan section 11 and follows naming Rule 5. Unlike the semispatial key, the renamed key becomes a real foreign key to the layer table. Next step: a recap of the plan for the spatial child classes, sent for Ipo's review before any code.

## 2026-11-06 — Phase 4 implemented: void records, `suspect` flag, domain parser with unions; approved changes to both `records.sql`, `base/variables.sql`, `catalogs/flags.csv` and `catalogs/variables.csv`
`value` is nullable only with flag 0 (schema CHECK). `fill_nan` is removed from `insert_records`, `insert_record` and `load_records` (breaking, agreed), replaced by `nan_policy`; `check_domain=True` is new. Catalog domains changed from `(0U)` to `[0U)`. Domains are validated when `variables` is seeded. Databases without a `suspect` flag skip the check with a warning instead of failing every insert. Tests: `TestDomain`, `TestVoidAndSuspect`.

## 2026-11-06 — Phase 4 decisions: voids stored as NULL `value` with `flag_value = 0` (nullable column plus CHECK), opt-in through `nan_policy`; new flag `suspect` = 2 (`SUS`); domain grammar with "(" inclusive and "[" exclusive, empty side unbounded, `(U)` unbounded
The 0.0 placeholder was rejected because 0 is a real value for precipitation and raw SQL `AVG` would be wrong. The grammar gets a table with examples in the module docs. Confirmed later the same day: `nan_policy="drop"|"void"` replaces `fill_nan`; the domain check is on by default (`check_domain=False` skips it); the grammar switches to the standard convention ("[" inclusive, "(" exclusive), so the catalog's `(0U)` becomes `[0U)`; domains may be unions of intervals, eg `[-90U-60]U[60U90]`.

## 2026-11-06 — Phase 3 of the databases plan: module header docs, `new()` tests (`TestNew`), new benchmark module `tests/bcmk/test_databases.py`, and a vectorized `_to_epoch`
The header now covers naming rules, the transform in both directions, the deliberate lack of uniqueness on `records`, `transaction()` usage, and `SemiSpatialDB`. The benchmark prints timings and asserts only row counts. `_to_epoch` used a per-row `apply`; the vectorized version (nullable `Int64`) gives identical epochs and cut 1M string-date inserts from about 9 s to 7 s.

## 2026-11-06 — `SemiSpatialDB(DataBase)` added (plan Phase 2), with tests in `TestSemiSpatialDB`; approved change to `data/sql/semispatial/records.sql`
The SQL change fixes indentation and adds the index `(spec_id, geometry_id, datetime)`. The child only sets class attributes and extends `_query_filters`, a new hook split out of `query_records`. Also new: `_RECORD_COLUMNS`. The `geometry_id` filter binds ids as one JSON array through `json_each(?)` instead of the plan's temp table: one parameter, no SQLite cap, and no temp-table writes that would interact with `transaction()`. `EXPLAIN QUERY PLAN` shows the new index in use. Requires JSON1, which is built into SQLite since 3.38 (local 3.49.1).

## 2026-11-06 — `query_records` rejects unknown keys and returns rows ordered by spec then datetime, with a `spec_name` column (`spec_id` kept); new `wide`, `aggfunc` and `with_meta` keys (plan item 5.5), with tests in `TestQueryRecords`
Child-class hooks are the class attributes `_QUERY_KEYS`, `_ORDER_BY` and `_WIDE_COLUMNS`, so `SemiSpatialDB` adds `geometry_id` without rewriting the query. In wide format, columns follow spec order, not alphabetical. `with_meta` adds variable, units, statistic and source. The plan listed no statistic; it was added because mean and sum are otherwise indistinguishable. `spec_id` stays in the output because it is still public.

## 2026-11-06 — Inserts use `executemany` in 100k-row chunks inside a SQLite savepoint; new public `transaction()` context manager that nests (plan item 5.4), with tests in `TestTransactions`
Savepoints, not a depth counter with a single commit: a failed inner block rolls back only itself, and releasing the outermost savepoint commits. Works in Python 3.11 legacy transaction mode (no `autocommit` attribute). The plan's 2.4x speedup did not reproduce with pandas 3.0.5; nearly all time is SQLite writing, so speed is about the same and the gain is commit control.

## 2026-11-06 — Inserts validate before writing: unknown flags, unparseable dates, extra columns, and specs pointing to unknown catalogue entries (plan item 5.3), with tests in `TestInsertValidation`
`_to_epoch` raises on non-null inputs that fail to parse, instead of coercing them to `None`. Null `end` in specs stays valid. `drop_extra` is on `insert_rows`, `insert_row`, `insert_records`, `insert_record` and `load_records`.

## 2026-11-06 — Extra DataFrame columns raise on insert by default; `drop_extra=True` opts out (option c for plan item 5.3)
Silent dropping hid typos in specs files (`ofset` led to `offset = 0`) and merged grid cells when `geometry_id` was dropped on the base class. The opt-out keeps wide CSV loads through `load_records` to one argument.

## 2026-11-06 — Unit tests for plan item 5.2 added as `TestSpecNames` in `tests/unit/test_databases.py`
No soft tests from Ipo this session, so tests follow each patch directly.

## 2026-11-06 — Spec names are unique and uppercase; `spec_name` added to the insert and query methods, with `spec_id` kept as fallback (plan item 5.2)
Approved change to `data/sql/base/specs.sql`: `UNIQUE` plus a `CHECK` on the name format. Input names are stripped and uppercased (lenient lookup), and duplicates raise. Only `_resolve_spec_ids` maps names and ids, and child classes reuse it. `spec_id` now accepts numpy integers but rejects floats. `inspect_specs` shows the name first and the id after it.

## 2026-11-06 — New `tests/unit/test_databases.py` with unittest tests for plan item 5.1 (SQL lookup with fallback to `base/`)
Unittest style, like the other unit modules (pytest is not in the venv). One temp folder per class holds two databases, so few files are created.

## 2026-11-06 — `DataBase.new()` resolves each table's SQL in the subclass `SQL_DIR`, falling back to `base/`; a missing `.sql` path now raises `FileNotFoundError`
Plan item 5.1. Before, a subclass with a partial SQL folder (like `semispatial/`) failed because the missing path was run as SQL text. `execute_sql` and `query_sql` share a private `_read_sql`.

## 2026-11-06 — Databases plan: public spec parameter is `spec_name=` (preferred) with `spec_id=` kept as fallback, instead of replacing `spec_id` by `spec=`
Avoids a breaking change and follows Rule 5 naming (`variable_name`, `source_name`). A shared resolver maps either one to ids. Supersedes decision 4.1.3 of `prompts/new_features_ideas/plans_databases.md` on this point. Details: name always wins, and a conflicting id issues a warning saying the name was used; `spec_id` keeps its current position, `spec_name` comes after it; inserts raise if both are None, queries treat both None as all specs; a warning admonition in docstrings says ids are only stable inside one database file.

## 2026-11-03 — Map panel clears axis labels after drawing, since geopandas 1.2 adds them from the CRS and they fall off the figure
Found by CI, which installs the latest packages, while the local venv had geopandas 1.1.1. Clearing works on all versions, while `add_labels=False` fails on older ones.

## 2026-11-03 — Annotations of `GeoUnivar` and `Raster` move below the lateral panels and never pass the bottom of the map; the figure is shorter
`Univar.plot_text_columns` places columns of text in that box. `median` is dropped, since it repeats `p50`, and rasters show cell units and the EPSG code. `PROJ_LIB` and `GDAL_DATA` on this machine point to an old install, which degrades CRS reading, so `get_crs_info` reads units from the WKT as a fallback.

## 2026-11-03 — Color bar tips mark where `range` clips the data, with no spec; `edges_cbar` removed; data points take 1/3 of the panel in `GeoUnivar` and `Raster`
"Sharp edges" meant these tips, not lines between classes, so the lines and their spec are gone. No new dependency: `extend` in matplotlib, with the locator removed so tips do not shrink the bar.

## 2026-11-03 — Panels get one drawing order: background, raster, grid, plot elements, ticks and frame; grid of maps is nearly centered
An axis draws ticks and grid together, so `viewer.AxisGrid` draws the grid as its own artist, and `viewer.set_layers` runs at the end of every family `view`. Statistics, raster metadata, mean labels and area labels share one darker gray and are one point smaller (`viewer.get_annotation_specs`). Histograms always have three integer labels in percent. Data panels of rasters use a dynamic opacity by default.

## 2026-11-03 — Color bar of `GeoUnivar` and `Raster` moves in line with the side panels and holds their y axis
It shares `range`, so outer classes now reach the ends of the range. The data panel is narrower and has no axis labels, the map has 3 round ticks with a grid, and the default title of the data panel is "Data" in all of `Univar`.

## 2026-11-03 — `Raster` now inherits from `GeoUnivar`, with `.data` still a grid; its figures follow the family
Removes the duplicated `_plot`, `view` details and `get_univar`. Default colors are continuous for rasters and classes for points. Statistics are lazy, but `get_stats` and every view compute from the current grid, because `mask_nodata` edits float grids in place. Normality and Gumbel raise an error on `QualiRaster`. Confirmed old bugs fixed in the same pass, including `RasterCollection.reduce`, which failed at HEAD.

## 2026-11-03 — `GeoUnivar` gets a real color bar, a `continuous` scheme and `helper_geometry`, which replaces `layers_map`
The bar is a child axis of the map, so it follows the square panel and panel indexes do not change. In-panel strips and `colorize_map` gave way: strips stay as options, off by default. No new dependency: `BoundaryNorm` and `drawedges` in matplotlib give the sharp edges.

## 2026-11-03 — Raster plan: re-parent under `GeoUnivar` by stages, with `.data` kept as a grid; no Raster source changed
A runtime prototype ran all of `raster_01` with the same grids, using only `_get_values()`, `_plot_map()` and lazy statistics. This replaces the earlier advice to reuse without re-parenting. Plan and confirmed bugs in `testing/raster_geounivar_assessment.md`, decisions on map colors and `QualiRaster` getters still open.

## 2026-11-03 — Gaps tutorial shows all gaps first; `get_epochs` sees gaps at the end, `interpolate_gaps` stops extrapolating and flags only filled records
The small gaps were in the plotted data, but one hour was 0.05 pixels wide. `linewidth_gaps` keeps them visible in the `epochs` layout. The standard grid pads the last day, and these rows stayed in the last epoch and were extrapolated.

## 2026-11-02 — CI fixes: series legend no longer overlaps the panel title; `DejaVu Sans` is the fallback for Arial
From `prompt.md`. `_set_series_legend` compared widths and ignored the legend padding, so legends could overlap the title with any font. It now compares the legend left edge with the title right edge. Not confirmed on CI itself. `dropna(inplace=True)` warnings from pandas 3.1 left as they are. Raster assessment parked in `testing/raster_geounivar_assessment.md`.

## 2026-11-02 — Assessed moving `Raster` under `GeoUnivar`; no source changed, decision open
`Raster` extends `DataSet` and only borrows from `Univar`/`GeoUnivar`. The blocker is `self.data`: a grid in `Raster`, a dataframe in 13 `Univar`/`GeoUnivar` methods. Most of the reuse is available through the static `Univar.plot_*` without changing the parent. Found existing `Raster` family bugs, not fixed: `Zones()`, `load_metadata` and `load_tif_metadata` on tif, base `get_aoi`, `get_zonal_stats`, `cellsize` in `set_raster_metadata`.

## 2026-11-02 — All panels show tick labels: dates on every stacked panel, y values on histograms and CDFs
These are plots for inspecting data, so readable values come first. Axis labels stay on the last panel, and the data panel gave up one grid column to make room for the labels, keeping histogram and CDF at the same width. Long labels can still overflow, by the user's choice. The y axis title stays on the data panel only, except in Raster views, whose map has no y title, so the histogram keeps the one with the units.

## 2026-11-02 — Renamed `noise_sd` to `remainder_sd`, `season_shape` to `cycle_shape` and `season_component` to `cycle_component`
Requested by the user, no aliases kept since the code is new. The value was already the standard deviation of the remainder, not of the shocks.

## 2026-11-02 — TimeSeries fine tunings: `epochs` layout replaces `view_epochs()`, `n_dates=5`, `pad_x=0.05`, spec tables in `view()` docstrings, `decompose()`, new synthetic tutorial
From `prompt.md`. Trend, Cycle, Remainder (Memory and Shocks) and Shocks in tutorials; the `arma.decompose()` key `season` became `cycle`. `SeasonalEnsemble` has `pad_x=0`, since padding would repeat months at the edges. Thin `view()` overrides were added to hold the tables. Raster views and the `noise_sd` name were left as they are.

## 2026-11-02 — Series only change when asked: `dropnan=False` by default, reads work on a regular copy, specs survive `update()`, `tsc.standardize()` no longer fills gaps
User decisions. `update()` keeps specs the user changed, `get_epochs`/`interpolate_gaps(inplace=False)`/`update_epochs_stats` use `_get_standard_data()`. `get_epochs()` now sees missing timestamps. The fill in `tsc.standardize()` dated from the first commit, but only `regionalize()` and tutorial 07 used it, so `regionalize()` now fills small gaps from other series instead of interpolating or zeroing them.

## 2026-11-02 — Fixed: sums no longer invent zeros in gaps; `full`/`simple` views leave the series untouched; smaller plot fixes
`standardize()` and `aggregate()` use `min_count=1` for sums, so results change where gaps used to read as 0, including empty periods in `scale_up()` with default data. The Gantt views work on a deep copy. Also: `maxticks=7` for date ticks, legend drops columns to clear the panel title and panels lower to clear the figure title, repeated panel colors take the farthest color of the map, `Celsius` spelling.

## 2026-11-02 — New tutorial `timeseries_12_collection_views` on collection visuals; found gap bug in `standardize()`, not fixed
Tutorial is organized by the question each layout answers. `standardize()` turns all-NaN groups into 0 for `agg="sum"` series (pandas sum), reached with `dropnan=False` through the `full`/`simple` views; those views also reset member `view_specs`. Left for the user to decide, and the tutorial uses the default `dropnan=True`.

## 2026-11-02 — `stacked` layout now has histogram and CDF panels; series-only version is `stacked-simple`; two rows between panels
User decision. A lone series keeps the look of its own view, and series sharing a panel overlay in their own colors. The wider gap keeps each title closer to its own panel.

## 2026-11-02 — New `stacked` layout in `TimeSeriesCollection`, with `panels` and `panel_heights` specs
User decision. One layout, with the panel count from `panels`, rather than `stacked-2/3/4`. Series keep their own `view_specs`; mixed units in a panel raise. Inverted hyetographs and similar special cases go to dedicated classes later. Unknown collection layouts now raise instead of falling back to the Gantt view.

## 2026-11-02 — `GeoUnivar`: `set_data()`, `layers_map` and `n_classes_cmap` specs; `view()` no longer adds a column; `mini` gap closed
User decision. `zorder_map` default went from 0 to 3, so layers stay below points. `load_data` gets `input_varfield` and now renames that column to `varfield`, as in `Univar`. `n_classes_cmap` lives in `Univar`, so the colorized scatter follows it too.

## 2026-11-02 — `univar_03_geo` fine-tuning now compares the `scheme_cmap` options
User decision. Replaces the marker and grid example. Shows `equal` and `quantiles` with their bin edges, then `cmap`.

## 2026-11-02 — `GeoUnivar` map panel always square, at the top left of its cell
User decision. Geopandas shrank the panel to the map aspect, so it floated in its cell. Now the view limits widen instead (`adjustable="datalim"`), which also keeps layers added later in view. `mini` map moved to column 1, the same left side as `full`.

## 2026-11-02 — New tutorial `univar_03_geo`: `GeoUnivar` from scratch with points and a catchment
User decision. Source code untouched: the catchment is drawn on the map axes from `view(return_fig=True)`, since `GeoUnivar` has no setter or spec for extra layers.

## 2026-11-01 — Ensemble bands more solid: `color_band` `#8db4dc`, `alpha_band` 0.6
User decision. Keeping `tab:blue` at a higher alpha hid the highlight and mean lines, which share that blue, so the color got lighter too. A lighter color at 0.8 lost nested bands. Y range stays as is when background lines are hidden, also by user decision.

## 2026-11-01 — Ensemble layers fixed as background, bands, reducers, highlight; new `plot_background` view spec
User decision. Bands were already above background members, only translucent. The real fault was reducers drawn over highlights. `plot_background=False` hides background lines in the series panel only, and keeps the y range from all members so it stays aligned with the histogram.

## 2026-11-01 — Series legends always on top; `series-simple` panel to the figure side; new `viewer.clear_xticks`
User decision. Inward ticks stay, so `clear_xticks` lowers the y limit slightly when a y grid line would cross the x ticks. Applied in `TimeSeries.view`, the compare view and the collection series panel. `Univar` figures are not covered.

## 2026-11-01 — `TimeSeries.get_seasonal_ensemble()`, seasonal unit tests and tutorial `timeseries_11_seasonal`
User decision. Seasonal tests went into `test_datasets_TimeSeriesEnsemble.py` rather than a new test module. Inward ticks stay, deliberate for the `wien` style, so y grid lines can still cross x ticks near the bottom edge (matplotlib draws each axis grid and ticks together).

## 2026-11-01 — New `SeasonalEnsemble`: years of one series as ensemble members
User decision. Dates move onto a reference span holding a leap February, so the parent reducers and views work unchanged. `year_start` gives water years. Incomplete years stay in. Reducers return placeholder dates (option A), noted in the docstring. Steps that do not repeat each year raise `ValueError`, and monthly steps move to the first of the month. Unit tests and tutorial wait for the user's soft test.

## 2026-11-01 — `TimeSeries` panels share a y range; `GeoUnivar` limited to `full` and `mini`; stochastic tutorial uses `viewer` style
User decision. `TimeSeries.update()` keeps the parent range across its specs reset, so outliers show on every panel. `GeoUnivar` now has its own `layouts` and drops its `_get_fig_specs`, so other layouts raise `ValueError`. The tutorial uses the `wien` style, `FIG_SIZES` and the library's plain colors, since `viewer` has no palette.

## 2026-11-01 — `Univar` plotting goes through `view()` and layouts; new `qq` layout; `plot_qqplot` removed
User decision. `_plot` dispatches to `_plot_full` or `_plot_qq`, like `Bivar`, with a new static `plot_qq`. Unknown layouts now raise `ValueError` in `Univar` and `Bivar`, and `view()` raises without data. `data_plot` stays a separate key. `TimeSeries.view()` is left for a separate step: its panels do not share a y range, because the data panel and the histogram and CDF get different specs.

## 2026-11-01 — `make_synthetic_tsn` removed, without a deprecation release
User decision: the user deleted the method and its test was removed. Overrides the earlier plan of warning for one release; the warning never shipped, so callers of the pip package get an `AttributeError`.

## 2026-11-01 — `standardize()` docstring example and `timeseries_04` text match the whole-day grid
The grid pads to 23:00 on the last day, so the old 361 rows and the "full regular hourly range" wording were out of date.

## 2026-11-01 — `make_synthetic_tsn` deprecated (step 3); `view_compare_times_series` shares a y range
Requested by the user. `make_synthetic_tsn` warns with `DeprecationWarning`, for removal in the next release. The compare view drew the histogram and CDF on the second series' range, cutting off the first; it now covers both unless `specs` has `"range"`, so the `timeseries_05` workaround is gone.

## 2026-11-01 — All 7 notebooks moved from `make_synthetic_tsn` to `generate()` (step 2)
Notebooks now use the default parameters, so the column is `v` and axis ranges changed. `timeseries_07` uses child classes (columns `ppt`, `Q`, `tas`, `et`). `timeseries_05` changed from 1 month hourly to 4 years daily, because a month has too little season to compare. Stored outputs were cleared from `timeseries_03` and `timeseries_05`, because they would be stale. `make_synthetic_tsn` not deprecated yet.

## 2026-11-01 — Soft test script `testing/datasets_TimeSeries_generate.py`
Requested by the user, for `generate()` and `fit()`. The `testing/` folder is git-ignored.

## 2026-11-01 — `TimeSeries.generate()` and `fit()`, with defaults by child class (step 1 of replacing `make_synthetic_tsn`)
User decisions: `generate()` returns a DataFrame by default, and `inplace=True` sets the object data (overrides the brief's "never mutate"); no daily cycle at any step, since hourly series will come from downscaling a daily series. Child defaults live in `generator_specs` in physical terms (memory in days, peak day of year), because `phi`, `sigma`, `slope` and `phase` depend on the step; values are plausible for examples, not climatology. `fit()` measures the step from timestamps because `dtfreq` is a coarse label (3h data is labelled `h`), and rejects irregular data because `set_data` drops NaN rows, which otherwise fits silently wrong (tested: phase 11.88 vs 6). `fit()` stores `origin` and `freq`, so `generate()` can start on any date. `arma` now accepts a float `period` (daily is 365.2425). `make_synthetic_tsn` and the notebooks are untouched: migration and deprecation are the next steps.

## 2026-11-01 — Non-Gaussian noise rejected for now; rain-like example pruned at zero
User decision: keep additive Gaussian noise in `arma`, and handle positive variables downstream. A prototype compared gamma and lognormal noise (centered gamma did not prevent negatives; multiplicative lognormal did, with no extra parameters, but cannot represent exact zeros); nothing was added to the package. `stochastic_01_arma` keeps the rain-like limitation and prunes negatives with `np.clip` in the notebook only, reporting the shift in the mean.

## 2026-11-01 — `stochastic_01_arma`: autoregression scatter, y axis from zero, third phi
Requested by the user. Series plots start the y axis at zero, except the rain-like plot, where that would hide the negative values the section is about. Non-Gaussian noise is under discussion only; no package code yet.

## 2026-11-01 — New tutorial `stochastic_01_arma`
Simple showcase of `plans.stochastic.arma` with plain arrays and matplotlib, no `TimeSeries`, registered after `bivar_02_models` in `docs/examples.rst`. Includes the positive-variable limitation (rain-like series below zero) instead of claiming it stays positive, as the brief's step 6 did. Seed chosen on purpose: seed 1 gave the lowest `phi` of 300 seeds (0.325 vs true 0.5, mean 0.481), so the notebook uses a typical seed and shows the spread across seeds.

## 2026-11-01 — Golden test tolerance for curve fits (CI failure)
`test_golden` failed on CI for `fit_Power` by 6e-8 while passing locally. Not a regression: `curve_fit` stops at its solver tolerance, and locally changing only solver settings moves `Bias` by up to 8e-6. Fit cases now use `TOL_FIT` (1e-4), other golden cases keep `TOL_EXACT` (1e-8). Also noted: CI installs unpinned dependencies on Python 3.11 and already warns that pandas will remove `inplace` (PDEP-8); not changed.

## 2026-11-01 — Sphinx math added across `plans.stochastic` (except `bayes`)
Requested by the user; `bayes` left out on purpose, since that part is still pending. Added to `metrics`, `frequency`, `binning`, `descriptive`, `sampling`, `curves`, `normality`, with symbols defined in module docstrings. Docstrings only: code compared equal to the commit by AST, and formulas evaluated against the functions. Noted, not changed: `get_cdf_gumbel` passes `np.std` (n in the denominator) as the "sample standard deviation" of `gumbel_se`.

## 2026-11-01 — Sphinx math added to `stochastic.arma` docstrings
Requested by the user. Model, components, fit estimators, decomposition, baseline and topline, and conversions, using `.. math::` and `:math:`; those docstrings are now raw strings. Only `arma` for now; other `stochastic` modules (Gumbel, metrics) have no math yet.

## 2026-11-01 — `plans.stochastic.arma`: trend, season and AR(1) library (stage 3)
Array-only library: `fit_params`, `decompose`, `build`, `describe`, `make_params`, components and conversions. No `TimeSeries` changes; tutorial and wrappers come later. Departures from the brief: `simulate_ar1` has no `burn` (first shock scaled to the stationary variance, because `burn=100` is short at high `phi` and a `phi`-dependent burn-in breaks common random numbers); new `draw_shocks` keeps shock generation separate; only the upper `power` bound (10) warns, since `power=1` is the right answer for temperature; no "large offset" test, since the fitted `start` already centers the remainder.

Known limits, measured: Gaussian noise is additive, so a rain-like series with a positive floor still went negative in 3.25% of steps (floor 6.25, 1200 steps); `describe(positive=True)` only checks the deterministic floor. Pure noise fits a spurious sharp season (`power` at 10), where the bound warning is the only signal.

## 2026-11-01 — `plans.stochastic` completed; `analyst` purged of pure computation (stage 2)
New modules: `frequency`, `normality`, `binning`, `descriptive`, `sampling`, `curves`, `bayes`. `Univar` statics are thin delegates kept for backward compatibility; `plans` source calls `stochastic` directly. Computation also left instance methods (`get_normality`, `get_frequency`, `get_basic_stats`, `get_cdf_weibull`, `get_cdf_gumbel`, `Bivar.fit`, `Bayes.conditionalize`). `geo.normalize` is now a re-export of `stochastic.sampling.normalize`. Outputs recorded before the refactor match at full precision (50 cases).

Bugs fixed: `get_nbins_by_rule` and `get_histogram(rule=...)` raised `TypeError`; `quantiles_classify` raised `NameError` (returned a name that only existed in a dead string); `Bayes.conditionalize` raised `ValueError` under pandas 3 (wrote into read-only `.values`). The Bayes reference comes from the old code with only that accumulation loop patched, since the original could not run.

Behavior changes in `sample_gamma` (brief tier 1): new `rng`; seeded global-state results unchanged; invalid inputs and constant samples raise `ValueError` (constant samples used to return NaN, unknown `shape_mode` used to raise `KeyError`); warns when `scale` is set with both bounds. `classify` docstring corrected to match the code: a value on an edge goes to the class above. Tier 2 (`mode="theoretical"`) postponed.

## 2026-11-01 — Source callers use `plans.stochastic.metrics` directly, not `Bivar` wrappers
User decision: other modules call `stochastic` directly; `Bivar` statics remain only for backward compatibility. Changed `TimeSeriesCluster.get_correlation` (dropped its local `Bivar` import), `LinearStorage.evaluate` and `Bivar.update_model`. Imported as `_metrics` so `from .core import *` does not leak the name. This also fixes `LinearStorage.evaluate`, which raised `NameError` because `upscaled.py` never imported `Bivar`.

## 2026-11-01 — `plans.stochastic.metrics` extracted from `Bivar` (stage 2)
`pearson`, `spearman`, `rsq`, `rmse`, `mae`, `bias`, `get_metrics` are now plain functions; `Bivar` statics keep their signatures and delegate. Module list approved by the user: metrics, frequency, normality, binning, descriptive, sampling, curves, bayes (no `regression.py`, its targets no longer exist). Modules declare `__all__` to keep the package top clean. New `tests/unit/test_stochastic.py` holds golden values recorded from the original code and a source-scan independence test.

## 2026-11-01 — `plans.stochastic` package skeleton created (stage 2, step B)
Requested by the user. Empty package with docstring only, plus `docs/api_stochastic.rst` registered in `docs/api.rst`. Independence from `plans.datasets`, `plans.viewer` and `plans.geo` holds at runtime, but `plans/__init__.py` always loads `plans.project` and `plans.root`, so the brief's runtime criterion for `plans.root` cannot hold; the source-scan rule still can.

## 2026-11-01 — `plans.analyst` moved to `plans.datasets.analyst` (stage 1 of stochastic refactor)
Whole file moved, explicitly requested by the user as first stage (next: `plans.stochastic` package and purge of pure computations, then `arma`). `plans/analyst.py` is now a deprecation shim (star import plus `DeprecationWarning`), so old imports and pickles still resolve to the same classes; its removal date is still undecided. `datasets/__init__.py` imports `.analyst` before `.core`; this adds `Bayes`, `Bivar`, `linear`, `power`, `power_zero` and `pprint` to the `plans.datasets` namespace. References updated in src, tests, API docs and 7 notebooks (literal replace, stored outputs included). No logic changed.

## 2026-10-30 — TimeSeriesEnsemble: reducers fixed, reducer highlight view, tutorial `timeseries_10_ensemble`
Series-view machinery moved from `TimeSeriesCluster` up to `TimeSeriesCollection` (specs, `series`/`series-simple` axes and dispatch, `_get_labels`, `_plot_series`), so Cluster and Ensemble share it; subclasses opt in with `_set_series_layouts()` (mixed collections don't, since different variables can't share axes). `_plot_series` gained `extra` (foreground non-member series) and `force_background`; foreground zorder 3, bands 2, background 1; legend factored into `_set_series_legend`. Ensemble: fixed `rng` (np.r crash), `percentile` column (was "max"), `percentiles` naming ("p050" -> "p50", "p05"; non-integers "p2.5"), `stats` (std used np.max; `basic` ignored); all reducers NaN-aware (`np.nan*`); new `median()`, `get_reducer_series(name)` (returns base-type series; mean/median/min/max/pNN). Default ensemble view: `series` layout, members background, `view_specs["reducers"]` (["mean"]) as colored foreground series across all 3 panels, `view_specs["bands"]` ([[5, 95]]) shaded on the series panel; `highlight` still selects members. New `tests/unit/test_datasets_TimeSeriesEnsemble.py` (5 tests). Tutorial covers reducers, custom reducer (hot-day probability), reducers as series, views; notes the mean's narrow distribution (averaging cancels weather; mean is a summary, not a realization). Cluster tutorials 08/09 re-run OK.

## 2026-10-30 — Univar default y range gets a 5% margin
Default `view_specs["range"]` in `Univar.update` was exactly [min, max]: the 0 tick of near-zero data fell just outside the axis (min 0.143), and the extreme values sat on the panel edges. Now [min - 5% span, max + 5% span], same convention as the cluster series view. Inherited by `GeoUnivar` and `TimeSeries` default views (user-set `range` untouched). Removed the now-wrong edge note from `univar_02_plots` and rebuilt it (one-sentence diff).

## 2026-10-30 — Bivar `model` layout: 3-row gaps between stacked panels
Titles of the error and variance panels sat level with the x label of the panel above (2-row gaps had to hold ticks, x label and title). Model panel now `gs[2:9]`, error `gs[12:16]`, variance `gs[19:23]`; measured title clearance ~30 px below each x label at 150 dpi, bottom x label inside the figure. `bivar_02_models` outputs refreshed.

## 2026-10-30 — Bivar `model` layout restacked
Left column stacked with shared x: model (top), error, variance (bottom, same size as error); error histogram and Q-Q beside the error row. Model layout now square (120 x 120 mm). Model panel gained x tick labels and x label. Error y ticks use an explicit sign (`FuncFormatter`: "+2", "0", "-2"), also shown on the histogram and Q-Q y axes (labels previously hidden). Panel order in `_build_axes` kept, so `_plot_model` unpacking is unchanged. `bivar_02_models` outputs refreshed (sources unchanged).

## 2026-10-30 — New tutorial `univar_02_plots`; plots moved out of `univar_01`
`univar_02_plots`: skewed in-memory sample (`set_array`), standard view, layouts, data panel scatter vs boxplot (`data_plot`, `box_showfliers`, `plot_mean_data`; mean above median for skewed data), colorized scatter (`scheme_cmap` equal/quantiles), fine-tuning (notes default range edge clipping), saving via `view_specs` + `view(show=False)`. `univar_01`: removed fine-tuning and layout cells (moved), kept one standard `.view()` plus a seealso pointer. Edited `univar_01` as raw JSON (`json.dumps(indent=1, ensure_ascii=False)` + newline reproduces PyCharm's format byte-for-byte; `nbformat.write` reformats the whole file). Registered after `univar_01` in `docs/examples.rst`.

## 2026-10-30 — Univar boxplot option for the data panel
New `view_specs["data_plot"]` ("scatter" default | "boxplot") and static `Univar.plot_boxplot(data, ax, specs, formatter)` (sibling of `plot_scatter`; same y range/labels/color/mean line; specs `subtitle_box`, `box_width`, `box_showfliers`). Applies to `Univar` and `GeoUnivar`; `TimeSeries` replaces the data panel so is unaffected. Added `tests/unit/test_analyst_Univar.py` (both options). Noted, not changed: default `range` = [min, max] puts the extreme value on the axis edge.

## 2026-10-30 — Large-collection view modes + `timeseries_09_cluster_large`
Single threshold `view_specs["n_series_max"]` (10, set on `TimeSeriesCollection`, shared by cluster views; matches tab10's 10 distinct colors). Collection availability view: Gantt line width now fits row height (`min(gantt_linewidth, 0.7 * row height in pt)`), so many series become thin lines; above the threshold, Gantt/prevalence labels hidden ("n series" axis label). Prevalence: bars now aligned to Gantt rows; % values moved from bar tips to tick labels (percent only -- names read across from the Gantt; "name (pct)" labels collided with the Gantt). Cluster `series` layouts: new `highlight` list (colored + legend + means, drawn on top); above threshold without highlight, all series in background style (`color_background`, thin, `alpha_hist_background` 0.1 so stacked histograms shade density), no legend/means. Correlation: annotations and tick labels hidden above threshold; new `range_corr` spec (default [-1, 1]). New test `test_view_large`. New tutorial `timeseries_09_cluster_large` (40 stations, in-memory `set_data`+`append`, weather-center anomalies decaying with distance; correlation-vs-distance plot). 07/08 re-run OK; 08 outputs refreshed.

## 2026-10-30 — Cluster `series` histograms back to filled bars (user preference)
Default `histtype="bar"`, `alpha_hist=0.4`; `"step"` remains available via `view_specs["histtype"]`. Tutorial `timeseries_08_cluster` outputs refreshed. Open issue found (not fixed, awaiting decision): with many series the legend breaks -- `series` legend (6 cols, anchored above the panel) grows upward over the title and off the left edge from ~12 series; `series-simple` single-column legend runs off the figure bottom (30 series: 16 shown); `tab10` gives only 10 distinct colors, so lines repeat colors beyond 10 series.

## 2026-10-30 — Cluster `series` layout: overlaid series, histograms and CDFs
`TimeSeriesCluster` `series` layout now mirrors the single `TimeSeries` mini view (3 panels) for all stations at once, generalizing `view_compare_times_series` by looping the existing static plotters (`TimeSeries.plot_series`, `Univar.plot_histh`, `Univar.plot_cdf`) with per-station specs copied from each series' `view_specs`. Common y range across panels, common histogram bin edges (comparable bars), tab10 colors, unlabeled dashed mean lines, legend above the series panel. Old overlay-only view renamed `series-simple`. Two backward-compatible plotter options via `specs.get`: `linewidth` in `TimeSeries.plot_series`, `histtype` in `Univar.plot_histh` (cluster uses `"step"`; filled overlaid bars were unreadable). Tests and `timeseries_08_cluster` updated (notes S4's higher mean from its shorter record).

## 2026-10-30 — Fixed `TimeSeries.standardize` trailing NaN + `get_epochs` last-row off-by-one
`standardize` grid used `date_range(start, end.normalize() + 1 day)` inclusive, spilling one slot into the next day (daily: +1 NaN row; sub-daily: next day 00:00; MS/YS unaffected); repeated standardizing compounded it (collection tutorial showed series ending 2 days late). Now `inclusive="left"`, keeping the intended whole-day padding for sub-daily series. Fixing it exposed a masked bug: `get_epochs` assigned the last row's epoch to the second-to-last row, leaving the last row in epoch 0, so `interpolate_gaps` blanked the last real value (the spurious NaN row used to absorb this). Fixed with `epoch_v[-1]`; also no longer breaks on 1-row data. Added `tests/unit/test_datasets_TimeSeries.py` (grid ends for D/h/MS; edges kept by `interpolate_gaps`). Old-vs-new tutorial runs (old code copied to scratchpad): only printed outputs of `timeseries_03/04/07` change; no prose quotes affected numbers; 05/06/08 unchanged; 01/02 diffs are unseeded randomness. Supersedes the "known, not fixed" note in the Cluster entry.

## 2026-10-30 — Time series family: Cluster developed, Samples -> Ensemble
Reason: one inheritance chain mixed two concepts (multi-site cluster vs same-site ensemble), with the spatial tool below the ensemble reducers. New structure: `TimeSeriesCluster(TimeSeriesCollection)` and `TimeSeriesEnsemble(TimeSeriesCollection)` as siblings; `TimeSeriesSpatialSamples` removed (content moved to Cluster). chrono: `RainSeriesSamples` -> `RainSeriesCluster`, `TemperatureSeriesSamples` -> `TemperatureSeriesCluster` (no usages existed). Cluster: repaired `regionalize` (stale catalog keys `VarField`/`Name`/`Alias` made it raise KeyError; merged-grid values were written without datetime alignment; weights and sources used different orderings), `get_weights_by_name` moved/fixed, new `get_correlation(method, min_overlap)` (uses `Bivar.pearson/spearman` on overlapping steps), new view layouts `series` (tab10 per station) and `correlation` (heatmap); default `full`/`simple` availability views inherited. Ensemble reducer bugs (`rng` np.r, `percentile` key, `percentiles` naming, `stats` std) intentionally left for the Ensemble phase. Added `tests/unit/test_datasets_TimeSeriesCluster.py` (6 tests, in-memory) and tutorial `timeseries_08_cluster` (5-station synthetic network; IDW vs average gap filling checked against kept truth). Known, not fixed: `TimeSeries.standardize()` grid ends at `end.normalize() + 1 day` inclusive, adding a trailing NaN step to every standardized series. Stochastic module postponed by user.

## 2026-10-30 — `bivar_02_models`: stages skewed to low values
Replaced uniform `np.linspace(0.3, 3.0)` stages with `0.3 + rng.gamma(shape=1.5, scale=0.4)` (median 0.82 m, 68% below 1 m, tail to ~3.5 m), mimicking a gauging record dominated by low flows. Model story unchanged: Power recovers offset (c0 = -0.185), Power_zero exponent inflates to 1.87, Linear worst (R2 0.927). Only this notebook re-executed; `bivar_01` unchanged.

## 2026-10-30 — `viewer.FIG_DPI = 150` applied in `build_fig`
Inline/window figures were small (mm-based print sizes at matplotlib's default 100 dpi; e.g. `S` layout ~320 px wide). `build_fig` now sets `rcParams["figure.dpi"] = FIG_DPI` (150). Saving unaffected: all 14 `savefig` calls in `src/plans` pass an explicit dpi (`ship_fig` uses `specs["dpi"]` = 300); verified saved PNG pixel size unchanged. Only figures built via `viewer.build_fig` are affected.

## 2026-10-30 — `bivar_02_models` title: "- models" -> "- Models"
Title and the `{doc}` link text in `bivar_01`, matching the "- Basics" convention.

## 2026-10-30 — Tutorial titles: "- the basics" -> "- Basics"
Applied to all tutorial titles (bivar_01, univar_01, timeseries_01, visuals_01, raster_01; project_01 "basics" -> "Basics") and to the `{doc}` cross-reference link texts. Raw text replacement, notebooks not re-executed.

## 2026-10-30 — Enabled MyST `dollarmath` in `docs/conf.py`
`$...$` math in notebook markdown rendered as literal text: neither myst-parser 4.0.1 nor myst-nb 1.4.0 enables `dollarmath` by default. Added `myst_enable_extensions = ["dollarmath"]` (keeps notebooks portable to Jupyter/Colab, unlike `{math}` roles). Also fixes `timeseries_06_downscale`. No `.md` docs sources contain literal `$`. Verified via a minimal Sphinx build (0 -> 9 math nodes in `bivar_01`).

## 2026-10-30 — `Bivar.pearson`/`spearman` take `(x, y)`; x-hist mean line
Correlations are symmetric and apply to any two variables, so they take `x`/`y`; agreement metrics (`rsq`, `rmse`, `mae`, `bias`) keep `(observed, predicted)`. `get_metrics` maps observed->x, predicted->y for r/rho. Also fixed `_plot_full`: x marginal histogram (inline `ax.hist`) ignored `plot_mean` while y one (`Univar.plot_histh`) drew it; added `axvline` + `todo [DRY]` for a future `Univar.plot_histv`. Tests and both Bivar tutorials updated.

## 2026-10-30 — Split Bivar tutorial into `bivar_01` (basics) and `bivar_02_models`
`bivar_01`: observed vs simulated discharge dataset; object, loading, `full` layout plotting, static metrics, and an association-vs-agreement table (doubled series: r = rho = 1 but R2 < 0). `bivar_02_models`: synthetic rating curve with stage offset h0 = 0.2 so each model tells a story (Linear misses curvature, Power_zero inflates exponent, Power recovers offset via c0); one section per model (fit, Setup, Metrics, model panel), then comparison table, Linear R2 = r^2 check, error normality for all models, and `update_model`. Both listed in `docs/examples.rst`.

## 2026-10-30 — `Bivar` metrics: all static with `(observed, predicted)`, model-level only
All six metrics (`pearson`, `spearman`, `rsq`, `rmse`, `mae`, `bias`) now take `observed` and `predicted` (was `pred`/`obs` and `x`/`y`); new static `get_metrics(observed, predicted)` returns a dict of plain floats (r, rho, R2, RMSE, MAE, Bias). Models store it in `models[...]["Metrics"]`, replacing the `"RMSE"`/`"R2"` keys. Removed data-level `.r`/`.rho` from `update()`: user stated metrics are only for assessing model fits. Updated callers in `hydrology/upscaled.py`, unit tests and `bivar_01` tutorial. Supersedes the previous entry's data-level r/rho design.

## 2026-10-30 — Split `Bivar` association metrics: Pearson r, Spearman rho, R2
New statics `Bivar.pearson(x, y)` and `Bivar.spearman(x, y)` (Pearson of `scipy.stats.rankdata` ranks, ties averaged). Data-level attributes `.r` and `.rho` computed in `update()`, replacing `.corr` and `get_correlation()` (removed). Model-level `R2` (`rsq`, 1 - SS_res/SS_tot) now stored in `models[...]["R2"]` beside `RMSE`. Kept `rsq` name since `hydrology/upscaled.py` uses it. Reason for split: r/rho describe the data, R2 describes a fit; they coincide (R2 = r^2) only for the least-squares linear model. Tutorial `bivar_01` and unit tests updated.

## 2026-10-30 — Added `docs/tutorials/bivar_01.ipynb` tutorial
Basics of the refactored `Bivar`: attributes/labels, `load_data`, computed attributes, `full` and `model` layouts, fitting and comparing models, `update_model`, error normality and static metrics. Mirrors `univar_01` structure; executed with outputs stored. Listed in `docs/examples.rst` right after `univar_01`.

## 2026-10-30 — Added `testing/analyst_Bivar_views.py` view script
User asked for it under `scripts/`, which is off-limits by CLAUDE.md hard rules; placed in `testing/` next to `analyst_Univar_views.py` instead.

## 2026-10-30 — Refactored `analyst.Bivar` as a `DataSet` child (breaking)
Mirrors `Univar`: `Bivar(name, alias)` + `load_data`/`set_data(x, y)`, `update()`, `_set_fields`/`get_metadata` (xunits/yunits), and the `view_specs`/`layouts`/`_get_fig_specs`/`_build_axes`/`_plot`/`view(show, return_fig)` pipeline. `view_model` folded into `view_specs["layout"] = "model"` + `view_specs["model_type"]`. Renamed `updata_model_data` → `_update_model_data`, `correlation` → `get_correlation`, `assess_error_normality` → `get_error_normality`. Model parameter names now `c0, c1, ...` to match function args, so models are evaluated with explicit kwargs. Fixed RMSE (was squared MSE). Removed broken `prediction_bands` (todo kept). Static metrics `bias/rmse/mae/rsq` unchanged (used by `hydrology/upscaled.py`). Added `tests/unit/test_analyst_Bivar.py` (9 tests, one temp CSV, figures not written to disk).

## 2026-09-15 — Added `query_sql(sql, params=None)` to `DataBase`
Accepts SQL text or `.sql` file path; returns a `pandas.DataFrame` via `pd.read_sql`. Complements `execute_sql` (write-only) with a read path for arbitrary SELECT queries. No epoch conversion applied — callers handle datetime via SQLite native functions (e.g. `datetime(col, 'unixepoch')`).

## 2026-09-15 — Added NOT NULL constraint to `records.value`
`value REAL NOT NULL` in `records.sql`. Users must fill or drop nulls and assign a flag before inserting. Only affects newly created databases.

## 2026-09-15 — Added `query_records(query_dict)` to `DataBase`
Single dict interface for extensibility; keys: start, end, flag_value, spec_id, transform_values. JOIN on specs for inverse transform; `datetime` returned as UTC-aware pandas Timestamps.

## 2026-09-15 — Added `insert_row(row_dict, on_table, columns_map=None)` to `DataBase`
Dict convenience wrapper around `insert_rows`; handles epoch conversion automatically for tables in `_EPOCH_COLS` (e.g. `specs.start/end`). Placed between `insert_rows` and `insert_records`.

## 2026-09-15 — Changed `columns_map` convention in `databases.py`
Keys are now DB column names, values are CSV column name (str) or column index (int, 0-based). Private helper `_apply_columns_map` centralises the resolution. Updated `insert_rows`, `insert_records`, and all related docstrings.

## 2026-09-15 — Added `load_records(files, spec_id, sep=None, ...)` to `DataBase`
Bulk CSV loader; reads and concatenates all files, delegates to `insert_records` with the same parameter set (spec_id, flag, columns_map, transform_values).

## 2026-09-15 — Fixed silent NaN insert bug in `databases.py:insert_records`
Added required-column validation after `columns_map` rename; raises `ValueError` with sorted list of missing columns (`datetime`, `value`, `flag_value` when `flag=None`) instead of silently inserting NULLs.

## 2026-09-15 — Finalised `databases.py` inspect methods, insert API, and large-table hardening
Renamed all inspect methods consistently: `inspect_schema`, `inspect_specs`, `inspect_records`. All three accept `quiet=False` and always return the formatted string. `inspect_schema` accepts optional `table=` filter (single table prints linearly; no arg uses 3-col layout). `inspect_records` shows human-readable timestamps via `_fmt_records`; tail query uses `DESC LIMIT` subquery instead of `OFFSET` to avoid full-table scans. `flag=None` parameter added to `insert_records`/`insert_record` to broadcast a constant `flag_value`. `insert_record` is a single-row dict convenience wrapper. Added two indexes to `records.sql`: composite `(spec_id, datetime)` and standalone `datetime`.

## 2026-09-15 — Extended `databases.py` with inspection, insert variants, and design refinements
Added `close()`, `inspect_schema()` (3-col fixed-order layout), `inspect_specs()` (card-per-spec with epoch→date display), `insert_record()` (single-row dict wrapper).
Key design decisions: `spec_id` is a parameter of `insert_records`/`insert_record`, not a DataFrame column; records seeding removed from `new()` — workflow is now two-step: `new()` creates structure + seeds catalogues/specs, then `insert_records()` for data. `new()` wraps all creation in try/except and deletes the partial file on any error. Text timestamps auto-converted to epoch via `_to_epoch` for `specs.start/end` and `records.datetime`. `overwrite=False` added to `new()`. `file_csv_sep` from `MbaE` used throughout.

## 2026-09-15 — Implemented foundational `databases.py` and populated all catalogue CSVs
Implemented `connect`, `execute_sql`, `parse_setup`, `new`, `_seed_catalog`, `insert_rows`, `insert_records` in `DataBase`.
Added `theme` column to `variables.csv`; wrote dummy `statistics.csv` (mean/sum/min/max) and `sources.csv` (CHIRPS/INMET/ANA); fixed `specs.sql` comment (formula: `stored = actual * scale + offset`).


## 2026-09-15 — Addressed all `# todo [docstring]` in `datasets/core.py`
Added docstrings to: `TimeSeries` class, `get_range_datetime`, `_build_axes`, `plot_series`, `add_hour`, `export_data` (TimeSeriesCollection), `reducer`, `mean/rng/std/min/max/percentile/percentiles/stats` (TimeSeriesSamples), `get_weights_by_name` (TimeSeriesSpatialSamples), `Raster._get_fig_specs`, `SciRaster`. Also replaced/improved class-level docstrings for `TimeSeriesSamples` and `TimeSeriesSpatialSamples`.
Note: `rng()` uses `np.r` which appears to be a bug (np.r is an array concatenator, not a range/ptp function) — flagged but not fixed.


## 2026-09-15 — Harmonised all module-level docstrings across the project
Replaced all placeholder/Lorem ipsum content with concise one-sentence goal descriptions. Policy: API modules (datasets, hydrology, parsers, tools/core, etc.) get a single descriptive sentence; standalone tool scripts (analysis_sav, analysis_spatial_normals, template) may keep fuller docstrings with usage and config details.
