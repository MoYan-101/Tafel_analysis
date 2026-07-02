# Tafel_NC Project Context

Last updated: 2026-07-02

This file records the working context from the current Codex conversation so future work can continue without re-discovering the project state.

## Table of Contents

1. [Project Goal](#project-goal)
2. [Directory Map](#directory-map)
3. [Current Data State](#current-data-state)
4. [Environment State](#environment-state)
5. [Methods Under Consideration](#methods-under-consideration)
6. [Recommended Combined Workflow](#recommended-combined-workflow)
7. [Mechanistic Hypothesis and Caveats](#mechanistic-hypothesis-and-caveats)
8. [Known Checks Already Completed](#known-checks-already-completed)
9. [Suggested Next Tasks](#suggested-next-tasks)

## Project Goal

The project is intended to combine three method families for OER Tafel analysis:

1. Refit Tafel slopes for 98 literature-derived data sets under one unified standard.
2. Estimate Tafel slope uncertainty for OER.
3. Interpret Tafel slope from a mechanistic perspective.
4. Use Tafel slopes to infer possible OER kinetic regimes/mechanisms on fixed benchmark catalysts, mainly IrO2 and RuO2.
5. Test the working hypothesis that, because the catalysts are fixed, systematic differences in apparent Tafel behavior may be driven by ink formulation and film/electrode preparation variables.

Important wording: treat "ink formulation changes mechanism" as a hypothesis, not a starting conclusion. A safer framing is:

> Ink formulation may change the apparent and/or intrinsic Tafel behavior of benchmark IrO2/RuO2 OER catalysts by altering dispersion, film transport, local resistance, surface accessibility, ionomer coverage, and possibly active surface state.

## Directory Map

Project root:

```text
Tafel_NC/
├── .venv/                 # Current Python 3.11 conda environment for the combined workflow
├── Backup/                # Backup copies of older/reordered Excel files
├── Data/                  # Current input data files
├── Literature/            # Papers used for method/theory reference
├── Tafel_fitting/         # Older in-house fitting notebook/script/results
├── release-dataset-NC/    # Limaye/Zeng/Willard/Manthiram CO2 reduction Tafel dataset and julius code
└── Z-Miscellaneous/       # Miscellaneous archives
```

Current important files:

```text
Data/Data_ink_0619.xlsx
Data/Tafel_fitting_0702.xlsx
Backup/Tafel_fitting.xlsx
Backup/Tafel_fitting_0702.before_reorder.xlsx
Literature/Angew Chem Int Ed - 2026 - Razdan - Beyond the Pre‐Equilibrium Approximation  Consequences of Elementary Step  Ir.pdf
release-dataset-NC/julius/
Tafel_fitting/batch_tafel_from_excel.py
```

## Current Data State

### `Data/Data_ink_0619.xlsx`

This workbook contains the ink/preparation metadata and literature performance data.

Relevant sheets:

- `Sheet1`: original main data table.
- `Re-fitting`: records selected for refitting.
- `缺Tafel`: records missing Tafel or requiring extraction from paper figures.

Important reconciliation result:

- `Sheet1` contains original IDs `1-97`, total 97 original records.
- Original ID `42` was split into two records in `Re-fitting` as `42-1` and `42-2`.
- Therefore the expected target count is `97 + 1 = 98`.
- One record was initially missing from `Re-fitting + 缺Tafel`: original ID `16`.

Missing record that was identified:

```text
Original ID: 16
Sheet: Sheet1
Excel row: 23
DOI: 10.1016/j.apcatb.2024.124437
Title: Amorphous carbon modulated-quantum dots NiO for efficient oxygen evolution in anion exchange membrane water electrolyzer
Catalyst: RuO2
Electrolyte: 0.1M KOH
10 mA/cm2 overpotential: 410 mV
Original Tafel slope: 160.6 mV/dec
```

### `Data/Tafel_fitting_0702.xlsx`

This is the current working workbook for the 98 digitized Tafel data sets.

Current state:

- Contains exactly 98 sheets.
- Sheets are named `Sheet1` through `Sheet98`.
- The newly added missing record is now `Sheet44`.
- `Sheet44` DOI is `10.1016/j.apcatb.2024.124437`.
- It was inserted between the previous `Sheet43` and previous `Sheet44`.
- After insertion, the previous `Sheet44` became `Sheet45`.

Verified local order around insertion:

```text
Sheet42: 10.1002/adma.202311272
Sheet43: 10.1002/sstr.202300394
Sheet44: 10.1016/j.apcatb.2024.124437
Sheet45: 10.1016/j.jcis.2024.04.167
Sheet46: 10.1021/acsaem.4c00366
Sheet98: 10.1002/slct.201701952
```

The sheet order is aligned with:

1. `缺Tafel` records first.
2. `Re-fitting` records after that.
3. New original ID `16` inserted at the correct position between current `Sheet43` and `Sheet45`.

### Backup Files

Backups were kept before reorder:

```text
Backup/Tafel_fitting_0702.before_reorder.xlsx
Backup/Tafel_fitting.xlsx
```

Do not overwrite backups unless explicitly requested.

## Environment State

The current combined project environment is installed at:

```text
.venv/
```

It is a conda environment using Python 3.11, intended for the new combined workflow rather than exact reproduction of old `julius`.

Activation:

```bash
conda activate "$PWD/.venv"
```

Validation command already run successfully:

```bash
python -c "import tafel, pandas, pymc, scipy; print('ok')"
```

Observed output:

```text
ok
```

There may be an ArviZ `FutureWarning` during import. This is not an error and can be ignored for now.

The environment was created with packages including:

```text
tafel
pandas
openpyxl
numpy
scipy
scikit-learn
optuna
plotly
kaleido
matplotlib
seaborn
pymc
arviz
jupyter
tqdm
pyyaml
```

Important compatibility note:

- `kmu/tafel` requires Python `>=3.11`.
- Original `release-dataset-NC/julius` uses old dependencies such as `pymc3==3.8`, `Theano==1.0.4`, `numpy==1.18.4`, and is best reproduced with Python 3.7/3.8.
- Therefore, exact old `julius` and modern `kmu/tafel` should not be forced into the same Python environment.
- For this project, use `.venv` as the modern combined workflow environment and port/adapt useful `julius` ideas as needed.

## Methods Under Consideration

### 1. `kmu/tafel`

Repository: `https://github.com/kmu/tafel`

Role in this project:

- Best candidate for unified refitting.
- It searches continuous windows of Tafel data.
- It fits each candidate window with linear regression.
- It uses Optuna to maximize both fit quality and number of points.

Core method:

```text
x = log10(j)
y = potential or overpotential
candidate window = x[i1:i2], y[i1:i2]
fit = scipy.stats.linregress(x_window, y_window)
objective = maximize R2 and n_points
slope_mV_dec = slope_V_dec * 1000
```

Strengths:

- Simple and reproducible.
- Good for automated batch processing of 98 data sets.
- Gives fit window, slope, intercept, R2, point count, and diagnostic plots.

Limitations:

- Its "Bayesian optimization" is an optimization/search strategy, not Bayesian posterior inference.
- It does not provide credible intervals for slope by itself.
- For simple CSV input, it assumes columns named `x` and `y`; our Excel sheets need conversion/adaptation.

### 2. `release-dataset-NC/julius`

Local code path:

```text
release-dataset-NC/julius/
```

Role in this project:

- Useful as a reference for Bayesian/nonlinear Tafel fitting and uncertainty thinking.
- Not directly ideal as-is for OER IrO2/RuO2 because it was designed for a CO2 reduction literature data set.

Original project description:

- Dataset title: `CO2 Reduction Tafel Dataset for Bayesian Data Analysis`.
- Contains 344 digitized and tagged CO2RR Tafel data sets.
- Re-analyzes data with Bayesian data analysis to estimate Tafel slope and uncertainty.

Core original workflow:

```text
digitized data + metadata
TafelRecord sanitizes x/y direction, log-current, units, reversals
default model = series_resistances_model
initial nonlinear fit establishes parameter bounds
PyMC3 samples posterior
posterior alpha is transformed to mV/dec
```

Relevant local files:

```text
release-dataset-NC/julius/lib-python/julius/models.py
release-dataset-NC/julius/lib-python/julius/fits.py
release-dataset-NC/julius/lib-python/julius/records.py
release-dataset-NC/julius/lib-python/julius/visualization.py
```

Strengths:

- Provides slope uncertainty through posterior distributions.
- Encourages model-based fitting rather than only local linear regression.

Limitations:

- Old dependency stack.
- Default nonlinear model may not be physically appropriate for all OER curves.
- Requires data/metadata format conversion.
- For this project, likely better to use its uncertainty philosophy and implement modern bootstrap/Bayesian linear regression in `.venv`.

### 3. Razdan 2026 Mechanistic Framework

Paper:

```text
Literature/Angew Chem Int Ed - 2026 - Razdan - Beyond the Pre‐Equilibrium Approximation  Consequences of Elementary Step  Ir.pdf
```

Role in this project:

- Provides the mechanistic caution layer.
- It is not a curve-fitting package.
- It explains why cardinal Tafel slopes should not be overinterpreted as direct RDS assignments.

Core ideas:

- Traditional Tafel interpretation relies on the pre-equilibrium approximation (PEA).
- PEA assumes steps between resting state and RDS are equilibrated.
- At higher overpotential, elementary steps may de-equilibrate and become effectively irreversible.
- Tafel slope can shift toward about `120 mV/dec` without requiring a change in RDS or resting state.

Key descriptors:

```text
XRC,i = degree of rate control for elementary step i
Zi = r_-i / r_+i = approach to equilibrium for elementary step i
```

Interpretation:

- `Zi ≈ 1`: step is near equilibrium.
- `Zi ≈ 0`: step is effectively irreversible.
- Transfer coefficient is a weighted contribution from elementary step symmetry factors, degree of rate control, and approach-to-equilibrium.

Use in this project:

- Do not assign OER mechanism solely by seeing `40`, `60`, or `120 mV/dec`.
- Flag double Tafel behavior and non-cardinal slopes.
- Discuss whether observed slopes are consistent with PEA-valid, PEA-broken, transport-limited, or film-effect regimes.

## Recommended Combined Workflow

### Stage 1: Data Ingestion

Input:

```text
Data/Tafel_fitting_0702.xlsx
Data/Data_ink_0619.xlsx
```

For each sheet in `Tafel_fitting_0702.xlsx`:

1. Read columns:
   - `Potential`
   - `Current density`
   - DOI in the first row, seventh column/header-like field
2. Drop empty rows.
3. Remove or flag zero/negative current-density points before log transform.
4. Confirm whether `Current density` is linear current density or already log-transformed. Current working assumption: it is linear current density digitized from plots, so use `log10(j)` after filtering `j > 0`.
5. Join with `Data_ink_0619.xlsx` metadata by DOI and/or maintained sheet order.

### Stage 2: Unified Tafel Refit

Use a `kmu/tafel`-style algorithm:

1. Convert to `x = log10(j)` and `y = E` or overpotential.
2. Enumerate or optimize continuous fit windows.
3. Apply constraints:
   - minimum points threshold
   - minimum `R2`
   - optional current density range
   - optional potential/overpotential range
4. Select best window by:
   - first satisfying `R2`
   - then maximizing number of points
   - then maximizing `R2`
5. Report:
   - slope in `mV/dec`
   - intercept
   - selected point indices
   - selected current/potential range
   - `R2`
   - number of points

### Stage 3: Tafel Slope Uncertainty

Recommended initial uncertainty methods:

1. Bootstrap within the selected fit window.
2. Bayesian linear regression with modern `pymc`.
3. Optional sensitivity to window selection:
   - compare nearby valid windows
   - report window-selection uncertainty separately from regression uncertainty

Output per data set:

```text
slope_mV_dec
slope_ci_low
slope_ci_high
fit_window_start
fit_window_end
R2
n_points
warning_flags
```

### Stage 4: Mechanism-Oriented Interpretation

Use Razdan-style caution labels rather than hard RDS assignments.

Suggested labels:

```text
low-overpotential cardinal-like
high-overpotential ~120 mV/dec
double Tafel behavior
non-cardinal / Razdan caution
possible PEA breakdown
possible film/transport/iR artifact
insufficient fit quality
```

Avoid direct statements such as:

```text
RDS is definitely step X
mechanism changed because slope changed
ink formulation caused a mechanism switch
```

Prefer:

```text
The refitted slope is consistent with ...
The data do or do not support a statistically distinguishable shift ...
The trend may reflect ...
```

### Stage 5: Ink Formulation Analysis

After refitting and uncertainty estimation:

1. Join slope outputs to ink metadata:
   - catalyst type and mass
   - conductive agent type/mass
   - ionomer type/amount
   - solvent composition
   - total solvent volume
   - dispersion method/time
   - drying protocol
   - electrode type/area/loading
   - electrolyte, rpm, scan rate
2. Compare slopes by groups:
   - IrO2 vs RuO2
   - ionomer amount or ionomer/catalyst ratio
   - solvent composition
   - conductive agent presence/amount
   - catalyst loading
   - electrolyte/pH if available
3. Use uncertainty-aware comparisons, not only point estimates.

## Mechanistic Hypothesis and Caveats

Working hypothesis:

> Since catalyst identity is mostly fixed to benchmark IrO2/RuO2, systematic Tafel slope differences may reflect ink formulation and film preparation rather than fundamentally different catalyst materials.

Competing explanations that must be tracked:

- Ionomer coverage or poisoning of active sites.
- Catalyst aggregation or dispersion differences.
- Different accessible ECSA.
- Film thickness and local transport resistance.
- Local pH or electrolyte penetration effects.
- Uncompensated solution resistance and film resistance.
- Bubble removal and rotation effects.
- Scan rate effects.
- Catalyst loading normalization error.
- Literature digitization error.
- Different electrolyte/pH/reference conditions.
- Different actual oxide surface states despite same nominal catalyst.

This project is stronger than a broad CO2RR literature meta-analysis for mechanism inference because IrO2/RuO2 catalysts are more fixed. However, literature heterogeneity still remains significant and should be treated explicitly.

## Known Checks Already Completed

Data reconciliation:

- Confirmed `Data/Data_ink_0619.xlsx` original `Sheet1` has IDs `1-97`.
- Confirmed expected target count is 98 because original ID `42` is split into two records.
- Identified missing original ID `16`.
- Confirmed missing DOI `10.1016/j.apcatb.2024.124437` was absent from the older `Data/Tafel_fitting.xlsx` and `Tafel_fitting/Tafel_fitting.xlsx`.

Sheet reorder:

- User added the missing record as `Sheet98` in `Data/Tafel_fitting_0702.xlsx`.
- `Sheet98` was moved between the old `Sheet43` and old `Sheet44`.
- All sheets were renamed in order to `Sheet1` through `Sheet98`.
- Verified new `Sheet44` DOI is `10.1016/j.apcatb.2024.124437`.

Environment:

- `.venv` environment exists.
- Modern combined imports work:

```bash
python -c "import tafel, pandas, pymc, scipy; print('ok')"
```

Method review:

- Compared `kmu/tafel`, `julius`, and Razdan 2026.
- Main recommendation: use `kmu/tafel` style for unified refitting, modern Bayesian/bootstrapping for uncertainty, and Razdan 2026 for mechanism interpretation caution.

## Suggested Next Tasks

1. Create a script to read `Data/Tafel_fitting_0702.xlsx` and export a normalized long-format table.
2. Implement `kmu/tafel`-style automatic window selection for each of the 98 sheets.
3. Generate per-sheet diagnostic plots showing:
   - raw points
   - selected window
   - fitted line
   - slope and uncertainty
4. Add bootstrap uncertainty for the selected linear window.
5. Add optional Bayesian linear regression in `pymc`.
6. Join refit results with `Data/Data_ink_0619.xlsx`.
7. Produce summary tables and plots:
   - slope distribution by catalyst
   - slope vs ink formulation variables
   - uncertainty-aware comparisons
   - mechanism warning labels
8. Keep all generated results in a new directory such as:

```text
results/refit_0702/
```

Suggested future file layout:

```text
scripts/
├── load_tafel_excel.py
├── refit_tafel_windows.py
├── estimate_uncertainty.py
├── join_ink_metadata.py
└── make_summary_figures.py

results/refit_0702/
├── normalized_points.csv
├── tafel_refit_summary.csv
├── uncertainty_summary.csv
├── joined_ink_refit_summary.csv
└── figures/
```

## Practical Notes for Future Agents

- Prefer using `.venv` for new code.
- Do not destructively modify `Data/Tafel_fitting_0702.xlsx`; if changes are needed, make a backup first.
- Use `python3` if system `python` is unavailable, or activate `.venv` and then use `python`.
- Use `rg` for searching and `openpyxl/pandas` for Excel inspection.
- Keep method conclusions separate from mechanism conclusions.
- Avoid overinterpreting cardinal slopes as direct RDS assignments.
