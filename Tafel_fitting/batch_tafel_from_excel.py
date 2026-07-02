#!/usr/bin/env python3
"""Batch-process LSV sheets and generate Tafel slope outputs."""

from __future__ import annotations

import argparse
import math
import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.font_manager as font_manager
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.ticker import AutoMinorLocator


DEFAULT_INPUT = "Tafel_fitting.xlsx"
DEFAULT_OUTPUT = "results"
WINDOW = 5
STEP = 3
MAX_PLATFORM_WINDOWS = 10
FIT_POINTS = 12
MIN_FIT_POINTS = 10
MAX_FIT_POINTS = 15
MIN_ACCEPTABLE_R2 = 0.90
R2_TOLERANCE = 0.01
VAR_THRESHOLD = 1e-6
DOI_PATTERN = re.compile(r"10\.\d{4,9}/\S+", flags=re.IGNORECASE)


def configure_plot_style() -> None:
    font_names = {font.name for font in font_manager.fontManager.ttflist}
    sans_serif = ["Arial", "DejaVu Sans"] if "Arial" in font_names else ["DejaVu Sans"]
    plt.rcParams.update(
        {
            "font.family": "sans-serif",
            "font.sans-serif": sans_serif,
            "axes.unicode_minus": False,
            "axes.linewidth": 1.1,
            "axes.labelsize": 10,
            "xtick.labelsize": 8.5,
            "ytick.labelsize": 8.5,
            "legend.fontsize": 7.5,
            "xtick.direction": "in",
            "ytick.direction": "in",
            "xtick.top": True,
            "ytick.right": True,
            "figure.dpi": 150,
            "savefig.dpi": 600,
        }
    )


def safe_filename(name: str) -> str:
    clean = re.sub(r"[^A-Za-z0-9_.-]+", "_", name).strip("._")
    return clean or "sheet"


def numeric_limits(values: np.ndarray, pad_fraction: float = 0.05) -> tuple[float, float]:
    finite = np.asarray(values, dtype=float)
    finite = finite[np.isfinite(finite)]
    if finite.size == 0:
        return 0.0, 1.0
    vmin = float(np.min(finite))
    vmax = float(np.max(finite))
    if math.isclose(vmin, vmax):
        pad = abs(vmin) * pad_fraction if vmin else 1.0
    else:
        pad = (vmax - vmin) * pad_fraction
    return vmin - pad, vmax + pad


def style_axis(ax: plt.Axes) -> None:
    ax.tick_params(axis="both", which="major", length=4.5, width=1.0)
    ax.tick_params(axis="both", which="minor", length=2.5, width=0.9)
    ax.xaxis.set_minor_locator(AutoMinorLocator(2))
    ax.yaxis.set_minor_locator(AutoMinorLocator(2))
    for spine in ax.spines.values():
        spine.set_linewidth(1.1)
        spine.set_visible(True)
    ax.grid(False)


def clean_sheet(raw_df: pd.DataFrame) -> pd.DataFrame:
    if raw_df.shape[1] < 2:
        return pd.DataFrame(columns=["E_V", "J_mAcm2"])

    df = raw_df.iloc[:, :2].copy()
    df.columns = ["E_V", "J_mAcm2"]
    df["E_V"] = pd.to_numeric(df["E_V"], errors="coerce")
    df["J_mAcm2"] = pd.to_numeric(df["J_mAcm2"], errors="coerce")
    return df.dropna(subset=["E_V", "J_mAcm2"]).reset_index(drop=True)


def extract_doi(raw_df: pd.DataFrame) -> str:
    candidates = [str(column) for column in raw_df.columns]
    if not raw_df.empty:
        candidates.extend(raw_df.head(10).astype(str).stack().tolist())

    for candidate in candidates:
        match = DOI_PATTERN.search(candidate)
        if match:
            return match.group(0).rstrip(".,;)")
    return ""


def calculate_window_slopes(
    tafel_df: pd.DataFrame,
    window: int,
    step: int,
    var_threshold: float,
) -> pd.DataFrame:
    records: list[dict[str, float | int]] = []
    logj = tafel_df["logJ"].to_numpy(dtype=float)
    potential = tafel_df["E_V"].to_numpy(dtype=float)

    for start in range(0, len(tafel_df) - window + 1, step):
        stop = start + window
        x = logj[start:stop]
        y = potential[start:stop]
        variance = float(np.var(x))
        if variance < var_threshold:
            continue
        slope_v_dec, intercept = np.polyfit(x, y, 1)
        records.append(
            {
                "window_id": len(records),
                "start_idx": start,
                "stop_idx": stop,
                "avg_E_V": float(np.mean(y)),
                "avg_logJ": float(np.mean(x)),
                "slope_mV_dec": float(slope_v_dec * 1000.0),
                "intercept_V": float(intercept),
                "logJ_var_in_window": variance,
            }
        )

    slope_df = pd.DataFrame.from_records(records)
    if not slope_df.empty:
        slope_df["slope_diff_mV_dec"] = slope_df["slope_mV_dec"].diff().abs()
    return slope_df


def choose_platform(slope_df: pd.DataFrame, max_platform_windows: int) -> tuple[pd.DataFrame, int]:
    if slope_df.empty:
        return slope_df.copy(), 0

    platform_windows = min(max_platform_windows, len(slope_df))
    if platform_windows <= 1:
        return slope_df.iloc[[0]].copy(), platform_windows

    best_start = 0
    best_score = float("inf")
    for start in range(0, len(slope_df) - platform_windows + 1):
        local = slope_df["slope_mV_dec"].iloc[start : start + platform_windows]
        score = float(local.diff().abs().dropna().mean())
        if score < best_score:
            best_score = score
            best_start = start

    platform_df = slope_df.iloc[best_start : best_start + platform_windows].copy()
    return platform_df, platform_windows


def fit_linear_region(
    fit_df: pd.DataFrame,
    var_threshold: float,
) -> dict[str, float | int | str]:
    x = fit_df["logJ"].to_numpy(dtype=float)
    y = fit_df["E_V"].to_numpy(dtype=float)
    if len(fit_df) < 2:
        return {"status": "failed: fewer than 2 fit points"}
    if float(np.var(x)) < var_threshold:
        return {"status": "failed: logJ variance too small"}

    slope_v_dec, intercept_v = np.polyfit(x, y, 1)
    predicted = slope_v_dec * x + intercept_v
    residual = y - predicted
    ss_res = float(np.sum(residual**2))
    ss_tot = float(np.sum((y - np.mean(y)) ** 2))
    r2 = float(1.0 - ss_res / ss_tot) if ss_tot > 0 else float("nan")

    return {
        "fit_point_count": int(len(fit_df)),
        "E_min_V": float(np.min(y)),
        "E_max_V": float(np.max(y)),
        "J_min_mAcm2": float(np.min(fit_df["J_mAcm2"])),
        "J_max_mAcm2": float(np.max(fit_df["J_mAcm2"])),
        "logJ_min": float(np.min(x)),
        "logJ_max": float(np.max(x)),
        "tafel_slope_mV_dec": float(slope_v_dec * 1000.0),
        "intercept_V": float(intercept_v),
        "r2": r2,
        "fit_rmse_mV": float(np.sqrt(np.mean(residual**2)) * 1000.0),
        "fit_avg_E_V": float(np.mean(y)),
        "status": "success",
    }


def collect_fit_candidates(
    tafel_df: pd.DataFrame,
    fit_points: int,
    var_threshold: float,
) -> pd.DataFrame:
    target_points = min(fit_points, len(tafel_df))
    records: list[dict[str, float | int | str]] = []
    for start in range(0, len(tafel_df) - target_points + 1):
        stop = start + target_points
        fit_df = tafel_df.iloc[start:stop]
        metrics = fit_linear_region(fit_df, var_threshold)
        if metrics["status"] != "success":
            continue
        records.append(
            {
                "start_idx": start,
                "stop_idx": stop,
                **metrics,
            }
        )
    return pd.DataFrame.from_records(records)


def choose_low_voltage_fit_mask(
    tafel_df: pd.DataFrame,
    fit_points: int,
    var_threshold: float,
    min_acceptable_r2: float,
    r2_tolerance: float,
) -> tuple[np.ndarray, dict[str, float | int | str]]:
    fit_mask = np.zeros(len(tafel_df), dtype=bool)
    if len(tafel_df) == 0:
        return fit_mask, {"status": "failed: no positive-current data"}

    candidates = collect_fit_candidates(tafel_df, fit_points, var_threshold)
    if candidates.empty:
        return fit_mask, {"status": "failed: no valid low-voltage fit windows"}

    best_r2 = float(candidates["r2"].max())
    r2_threshold = max(min_acceptable_r2, best_r2 - r2_tolerance)
    eligible = candidates.loc[candidates["r2"] >= r2_threshold].copy()
    selection_note = "lowest voltage among high-linearity windows"
    if eligible.empty:
        r2_threshold = best_r2 - r2_tolerance
        eligible = candidates.loc[candidates["r2"] >= r2_threshold].copy()
        selection_note = "lowest voltage among best available windows"

    selected = eligible.sort_values(["fit_avg_E_V", "start_idx"], kind="mergesort").iloc[0]
    start = int(selected["start_idx"])
    stop = int(selected["stop_idx"])
    fit_mask[start:stop] = True
    return (
        fit_mask,
        {
            "fit_start_idx": start,
            "fit_stop_idx": stop,
            "best_window_r2": best_r2,
            "fit_r2_threshold": float(r2_threshold),
            "fit_selection": selection_note,
        },
    )


def fit_selected_region(
    tafel_df: pd.DataFrame,
    var_threshold: float,
    fit_points: int,
    min_acceptable_r2: float,
    r2_tolerance: float,
) -> tuple[dict[str, float | int | str], np.ndarray]:
    fit_mask, selection_summary = choose_low_voltage_fit_mask(
        tafel_df,
        fit_points,
        var_threshold,
        min_acceptable_r2,
        r2_tolerance,
    )
    if not np.any(fit_mask):
        return selection_summary, fit_mask

    fit_df = tafel_df.loc[fit_mask].copy()
    fit_summary = fit_linear_region(fit_df, var_threshold)
    fit_summary.update(selection_summary)
    return fit_summary, fit_mask


def analyze_sheet(
    sheet_name: str,
    raw_df: pd.DataFrame,
    window: int,
    step: int,
    max_platform_windows: int,
    var_threshold: float,
    fit_points: int,
    min_acceptable_r2: float,
    r2_tolerance: float,
) -> dict[str, object]:
    clean_df = clean_sheet(raw_df)
    tafel_df = clean_df.loc[clean_df["J_mAcm2"] > 0].copy().reset_index(drop=True)
    tafel_df["J_Acm2"] = tafel_df["J_mAcm2"] / 1000.0
    tafel_df["logJ"] = np.log10(tafel_df["J_Acm2"])

    result: dict[str, object] = {
        "sheet": sheet_name,
        "clean_df": clean_df,
        "tafel_df": tafel_df,
        "slope_df": pd.DataFrame(),
        "platform_df": pd.DataFrame(),
        "fit_mask": np.zeros(len(tafel_df), dtype=bool),
        "summary": {
            "sheet": sheet_name,
            "doi": extract_doi(raw_df),
            "n_total": int(len(clean_df)),
            "n_used_for_tafel": int(len(tafel_df)),
            "dropped_nonpositive_j": int(len(clean_df) - len(tafel_df)),
            "window": int(window),
            "step": int(step),
            "platform_windows": 0,
            "fit_point_count": 0,
            "E_min_V": np.nan,
            "E_max_V": np.nan,
            "J_min_mAcm2": np.nan,
            "J_max_mAcm2": np.nan,
            "logJ_min": np.nan,
            "logJ_max": np.nan,
            "tafel_slope_mV_dec": np.nan,
            "intercept_V": np.nan,
            "r2": np.nan,
            "fit_rmse_mV": np.nan,
            "fit_avg_E_V": np.nan,
            "fit_start_idx": np.nan,
            "fit_stop_idx": np.nan,
            "best_window_r2": np.nan,
            "fit_r2_threshold": np.nan,
            "mean_window_slope_mV_dec": np.nan,
            "std_window_slope_mV_dec": np.nan,
            "fit_selection": "",
            "status": "not processed",
        },
    }

    summary = result["summary"]
    if len(clean_df) == 0:
        summary["status"] = "failed: no numeric A/B data"
        return result
    if len(tafel_df) < window:
        summary["status"] = "failed: fewer positive-current points than window"
        return result

    slope_df = calculate_window_slopes(tafel_df, window, step, var_threshold)
    result["slope_df"] = slope_df
    if slope_df.empty:
        summary["status"] = "failed: no valid sliding windows"
        return result

    platform_df, platform_windows = choose_platform(slope_df, max_platform_windows)
    result["platform_df"] = platform_df
    summary["platform_windows"] = int(platform_windows)
    summary["mean_window_slope_mV_dec"] = float(platform_df["slope_mV_dec"].mean())
    summary["std_window_slope_mV_dec"] = float(platform_df["slope_mV_dec"].std(ddof=0))

    fit_summary, fit_mask = fit_selected_region(
        tafel_df,
        var_threshold,
        fit_points,
        min_acceptable_r2,
        r2_tolerance,
    )
    result["fit_mask"] = fit_mask
    summary.update(fit_summary)
    return result


def plot_main_figure(result: dict[str, object], out_path: Path) -> None:
    clean_df = result["clean_df"]
    tafel_df = result["tafel_df"]
    fit_mask = result["fit_mask"]
    summary = result["summary"]

    fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.1))
    ax_lsv, ax_tafel = axes

    ax_lsv.plot(
        clean_df["E_V"],
        clean_df["J_mAcm2"],
        color="black",
        marker="o",
        markersize=2.8,
        linewidth=1.0,
    )
    ax_lsv.set_xlabel("Potential vs. RHE (V)")
    ax_lsv.set_ylabel("Current density (mA cm$^{-2}$)")
    ax_lsv.set_xlim(*numeric_limits(clean_df["E_V"].to_numpy()))
    ax_lsv.set_ylim(*numeric_limits(clean_df["J_mAcm2"].to_numpy()))
    ax_lsv.text(-0.22, 1.04, "(a)", transform=ax_lsv.transAxes, fontsize=11, fontweight="bold")
    style_axis(ax_lsv)

    if len(tafel_df):
        ax_tafel.plot(
            tafel_df["logJ"],
            tafel_df["E_V"],
            linestyle="None",
            marker="o",
            markersize=3.0,
            markerfacecolor="white",
            markeredgecolor="0.45",
            markeredgewidth=0.8,
            label="Data",
        )
        if np.any(fit_mask):
            fit_df = tafel_df.loc[fit_mask]
            ax_tafel.plot(
                fit_df["logJ"],
                fit_df["E_V"],
                linestyle="None",
                marker="o",
                markersize=3.3,
                color="black",
                label="Fit region",
            )

        if summary["status"] == "success":
            x_fit = np.linspace(float(summary["logJ_min"]), float(summary["logJ_max"]), 120)
            y_fit = float(summary["intercept_V"]) + float(summary["tafel_slope_mV_dec"]) / 1000.0 * x_fit
            ax_tafel.plot(x_fit, y_fit, color="#b2182b", linewidth=1.2, label="Linear fit")
            label = (
                f"b = {float(summary['tafel_slope_mV_dec']):.1f} mV dec$^{{-1}}$\n"
                f"$R^2$ = {float(summary['r2']):.3f}"
            )
            ax_tafel.text(
                0.04,
                0.96,
                label,
                transform=ax_tafel.transAxes,
                ha="left",
                va="top",
                fontsize=7.5,
            )

        ax_tafel.set_xlim(*numeric_limits(tafel_df["logJ"].to_numpy()))
        ax_tafel.set_ylim(*numeric_limits(tafel_df["E_V"].to_numpy()))
        ax_tafel.legend(frameon=False, loc="lower right", handlelength=1.3, borderaxespad=0.3)
    else:
        ax_tafel.text(0.5, 0.5, "No positive-current data", ha="center", va="center")

    ax_tafel.set_xlabel("log$_{10}$(J / A cm$^{-2}$)")
    ax_tafel.set_ylabel("E vs. RHE (V)")
    ax_tafel.text(-0.22, 1.04, "(b)", transform=ax_tafel.transAxes, fontsize=11, fontweight="bold")
    style_axis(ax_tafel)

    fig.tight_layout(w_pad=1.4)
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)


def plot_diagnostic_figure(result: dict[str, object], out_path: Path) -> None:
    slope_df = result["slope_df"]
    platform_df = result["platform_df"]
    summary = result["summary"]

    fig, ax = plt.subplots(figsize=(3.7, 3.0))
    if slope_df.empty:
        ax.text(0.5, 0.5, str(summary["status"]), ha="center", va="center", transform=ax.transAxes)
    else:
        ax.plot(
            slope_df["avg_E_V"],
            slope_df["slope_mV_dec"],
            linestyle="None",
            marker="s",
            markersize=3.4,
            color="black",
            label="Sliding window",
        )
        if not platform_df.empty:
            ax.plot(
                platform_df["avg_E_V"],
                platform_df["slope_mV_dec"],
                linestyle="None",
                marker="s",
                markersize=3.8,
                color="#b2182b",
                label="Selected platform",
            )
            mean_slope = float(summary["mean_window_slope_mV_dec"])
            ax.axhline(
                mean_slope,
                linestyle="--",
                color="#b2182b",
                linewidth=1.0,
                label=f"mean = {mean_slope:.1f} mV dec$^{{-1}}$",
            )
        ax.set_xlim(*numeric_limits(slope_df["avg_E_V"].to_numpy()))
        ax.set_ylim(*numeric_limits(slope_df["slope_mV_dec"].to_numpy(), pad_fraction=0.08))
        ax.legend(frameon=False, loc="best", handlelength=1.2)

    ax.set_xlabel("E vs. RHE (V)")
    ax.set_ylabel("Tafel slope (mV dec$^{-1}$)")
    style_axis(ax)
    fig.tight_layout()
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)


def build_summary_frame(results: list[dict[str, object]]) -> pd.DataFrame:
    columns = [
        "sheet",
        "doi",
        "n_total",
        "n_used_for_tafel",
        "dropped_nonpositive_j",
        "window",
        "step",
        "platform_windows",
        "fit_point_count",
        "E_min_V",
        "E_max_V",
        "J_min_mAcm2",
        "J_max_mAcm2",
        "logJ_min",
        "logJ_max",
        "tafel_slope_mV_dec",
        "intercept_V",
        "r2",
        "fit_rmse_mV",
        "fit_avg_E_V",
        "fit_start_idx",
        "fit_stop_idx",
        "best_window_r2",
        "fit_r2_threshold",
        "mean_window_slope_mV_dec",
        "std_window_slope_mV_dec",
        "fit_selection",
        "status",
    ]
    return pd.DataFrame([result["summary"] for result in results], columns=columns)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", default=DEFAULT_INPUT, help="Input Excel workbook.")
    parser.add_argument("--output", default=DEFAULT_OUTPUT, help="Output directory.")
    parser.add_argument("--window", type=int, default=WINDOW, help="Sliding window size.")
    parser.add_argument("--step", type=int, default=STEP, help="Sliding window step.")
    parser.add_argument(
        "--platform-windows",
        type=int,
        default=MAX_PLATFORM_WINDOWS,
        help="Maximum number of sliding windows in the selected platform.",
    )
    parser.add_argument(
        "--fit-points",
        type=int,
        default=FIT_POINTS,
        help="Number of original data points used for the final Tafel fit; clamped to 10-15.",
    )
    parser.add_argument(
        "--min-r2",
        type=float,
        default=MIN_ACCEPTABLE_R2,
        help="Preferred minimum R2 for low-voltage candidate windows.",
    )
    parser.add_argument(
        "--r2-tolerance",
        type=float,
        default=R2_TOLERANCE,
        help="Allow low-voltage windows within this R2 of the best candidate window.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    configure_plot_style()

    input_path = Path(args.input)
    output_dir = Path(args.output)
    diagnostics_dir = output_dir / "diagnostics"
    output_dir.mkdir(parents=True, exist_ok=True)
    diagnostics_dir.mkdir(parents=True, exist_ok=True)
    fit_points = min(MAX_FIT_POINTS, max(MIN_FIT_POINTS, args.fit_points))

    sheets = pd.read_excel(input_path, sheet_name=None, engine="openpyxl")
    results: list[dict[str, object]] = []

    for sheet_name, raw_df in sheets.items():
        result = analyze_sheet(
            sheet_name=sheet_name,
            raw_df=raw_df,
            window=args.window,
            step=args.step,
            max_platform_windows=args.platform_windows,
            var_threshold=VAR_THRESHOLD,
            fit_points=fit_points,
            min_acceptable_r2=args.min_r2,
            r2_tolerance=args.r2_tolerance,
        )
        results.append(result)
        stem = safe_filename(sheet_name)
        plot_main_figure(result, output_dir / f"{stem}_LSV_Tafel.png")
        plot_diagnostic_figure(result, diagnostics_dir / f"{stem}_slope_platform.png")

    summary_df = build_summary_frame(results)
    summary_path = output_dir / "tafel_slopes_summary.csv"
    summary_df.to_csv(summary_path, index=False, encoding="utf-8-sig")

    success_count = int((summary_df["status"] == "success").sum())
    print(f"Processed {len(summary_df)} sheets.")
    print(f"Successful fits: {success_count}/{len(summary_df)}.")
    print(f"Summary CSV: {summary_path}")
    print(f"Main figures: {output_dir}")
    print(f"Diagnostic figures: {diagnostics_dir}")


if __name__ == "__main__":
    main()
