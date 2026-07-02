# Tafel Analysis

This repository contains the working data and code context for a combined OER Tafel analysis project focused on IrO2/RuO2 benchmark catalysts and ink-formulation effects.

The current project plan is documented in [Agents.md](Agents.md). In brief, the workflow combines:

1. unified Tafel refitting for 98 digitized literature data sets,
2. uncertainty estimation for fitted Tafel slopes,
3. mechanism-aware interpretation using recent cautions around pre-equilibrium breakdown and cardinal Tafel slopes.

## Current Data

- `Data/Data_ink_0619.xlsx`: ink formulation, preparation, testing, performance, DOI, and paper-title metadata.
- `Data/Tafel_fitting_0702.xlsx`: 98 reordered digitized Tafel data sheets.
- `Backup/`: backup copies of earlier Excel files.

The `Literature/` PDFs and bulky archive files are intentionally not tracked in git. See `Agents.md` for the exact data reconciliation history and method notes.

## Environment

Create the modern project environment with:

```bash
conda env create -p "$PWD/.venv" -f environment.yml
conda activate "$PWD/.venv"
```

Quick check:

```bash
python -c "import tafel, pandas, pymc, scipy; print('ok')"
```

## Notes

The legacy `release-dataset-NC/julius` code is included as a method reference, but its original dependency stack is old. The planned project workflow should use the modern `.venv` environment and port/adapt useful ideas rather than forcing the old PyMC3/Theano stack into the same environment.
