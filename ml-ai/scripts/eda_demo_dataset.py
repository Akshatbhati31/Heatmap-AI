"""Phase 3.2 — Dataset Inspection and Exploratory Data Analysis (EDA).

Loads `geospatial/app/data/demo_zones.json` in read-only mode, validates schema,
types, missingness, duplicates, and physical bounds, inspects distributions and
correlations, flags outliers/suspicious patterns, and writes a Markdown report,
JSON summary, and deterministic SVG plots under `ml-ai/reports/eda/`.

Explicitly synthetic demo data (`n = 6`); no model training is performed and no
statistical generalization is claimed.
"""

from __future__ import annotations

import json
import math
import sys
from html import escape
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[2]
ML_AI_ROOT = REPO_ROOT / "ml-ai"
DEMO_DATA_PATH = REPO_ROOT / "geospatial" / "app" / "data" / "demo_zones.json"
REPORT_DIR = ML_AI_ROOT / "reports" / "eda"

if str(ML_AI_ROOT) not in sys.path:
    sys.path.insert(0, str(ML_AI_ROOT))

from app.schemas.analysis import ZoneMetrics  # noqa: E402
from app.services.scoring import (  # noqa: E402
    compute_priority_score,
    priority_level_for_score,
)

METRICS: list[tuple[str, str, str, tuple[float, float]]] = [
    ("land_surface_temp_c", "LST (°C)", "°C", (-30.0, 80.0)),
    ("ndvi", "NDVI", "unitless", (-1.0, 1.0)),
    ("ndbi", "NDBI", "unitless", (-1.0, 1.0)),
    ("vegetation_pct", "Vegetation (%)", "%", (0.0, 100.0)),
    ("built_up_pct", "Built-up (%)", "%", (0.0, 100.0)),
]

PRIORITY_COLORS = {
    "critical": "#c93b2b",
    "high": "#d97706",
    "moderate": "#2563eb",
    "low": "#15803d",
}

SYNTHETIC_BANNER = "SYNTHETIC DEMO DATA (n=6) · ILLUSTRATIVE ONLY · NOT SATELLITE OBSERVED"


def _is_finite_number(val: Any) -> bool:
    return isinstance(val, (int, float)) and not isinstance(val, bool) and math.isfinite(float(val))


def validate_dataset(raw: dict[str, Any]) -> dict[str, Any]:
    """Validate structure, types, missingness, duplicates, and physical bounds."""
    required_top = {"test_area", "grid", "zones"}
    missing_top = sorted(required_top - set(raw.keys()))

    zones = raw.get("zones")
    if not isinstance(zones, list):
        raise ValueError("`zones` must be a list")

    required_zone_keys = {
        "zone_id",
        "name",
        "row",
        "col",
        "land_surface_temp_c",
        "ndvi",
        "ndbi",
        "vegetation_pct",
        "built_up_pct",
    }

    missing_values: list[dict[str, Any]] = []
    type_errors: list[dict[str, Any]] = []
    range_violations: list[dict[str, Any]] = []
    consistency_notes: list[str] = []

    seen_ids: set[str] = set()
    seen_names: set[str] = set()
    seen_coords: set[tuple[int, int]] = set()
    duplicate_ids: list[str] = []
    duplicate_names: list[str] = []
    duplicate_coords: list[tuple[int, int]] = []

    bounds_map = {col: bounds for col, _, _, bounds in METRICS}

    for idx, zone in enumerate(zones):
        if not isinstance(zone, dict):
            type_errors.append({"index": idx, "error": "Zone entry is not an object"})
            continue

        for key in sorted(required_zone_keys):
            if key not in zone or zone[key] is None:
                missing_values.append({"index": idx, "zone_id": zone.get("zone_id"), "field": key})

        zid = zone.get("zone_id")
        zname = zone.get("name")
        if isinstance(zid, str) and zid.strip():
            if zid in seen_ids:
                duplicate_ids.append(zid)
            seen_ids.add(zid)
        else:
            type_errors.append({"index": idx, "field": "zone_id", "error": "Must be non-empty string"})

        if isinstance(zname, str) and zname.strip():
            if zname in seen_names:
                duplicate_names.append(zname)
            seen_names.add(zname)
        else:
            type_errors.append({"index": idx, "field": "name", "error": "Must be non-empty string"})

        row_val, col_val = zone.get("row"), zone.get("col")
        if isinstance(row_val, int) and not isinstance(row_val, bool) and isinstance(col_val, int) and not isinstance(col_val, bool):
            coord = (row_val, col_val)
            if coord in seen_coords:
                duplicate_coords.append(coord)
            seen_coords.add(coord)
        else:
            type_errors.append({"index": idx, "field": "row/col", "error": "Must be integers"})

        for col, (lo, hi) in bounds_map.items():
            val = zone.get(col)
            if not _is_finite_number(val):
                type_errors.append({"index": idx, "zone_id": zid, "field": col, "error": f"Non-numeric or non-finite: {val!r}"})
                continue
            fval = float(val)
            if not (lo <= fval <= hi):
                range_violations.append({"zone_id": zid, "field": col, "value": fval, "bounds": [lo, hi]})

        veg = zone.get("vegetation_pct")
        built = zone.get("built_up_pct")
        if _is_finite_number(veg) and _is_finite_number(built):
            total_cover = float(veg) + float(built)
            if total_cover > 100.0:
                consistency_notes.append(
                    f"{zid}: vegetation_pct + built_up_pct = {total_cover:.1f}% (> 100%)"
                )

    return {
        "record_count": len(zones),
        "missing_top_keys": missing_top,
        "missing_values": missing_values,
        "type_errors": type_errors,
        "duplicate_ids": duplicate_ids,
        "duplicate_names": duplicate_names,
        "duplicate_coords": duplicate_coords,
        "range_violations": range_violations,
        "consistency_notes": consistency_notes,
        "is_valid": not (
            missing_top
            or missing_values
            or type_errors
            or duplicate_ids
            or duplicate_names
            or duplicate_coords
            or range_violations
        ),
    }


def build_dataframe(raw: dict[str, Any]) -> pd.DataFrame:
    df = pd.DataFrame(raw["zones"])
    scores: list[int] = []
    levels: list[str] = []
    for row in df.itertuples(index=False):
        metrics = ZoneMetrics(
            land_surface_temp_c=float(row.land_surface_temp_c),
            ndvi=float(row.ndvi),
            ndbi=float(row.ndbi),
            vegetation_pct=float(row.vegetation_pct),
            built_up_pct=float(row.built_up_pct),
        )
        score = compute_priority_score(metrics)
        scores.append(score)
        levels.append(priority_level_for_score(score))
    df["priority_score"] = scores
    df["priority_level"] = levels
    df["other_cover_pct"] = 100.0 - (df["vegetation_pct"] + df["built_up_pct"])
    df["is_synthetic"] = True
    return df


def detect_outliers(df: pd.DataFrame) -> dict[str, Any]:
    """Check IQR fences and Z-scores; note synthetic smoothness/collinearity."""
    findings: dict[str, Any] = {}
    for col, label, _, _ in METRICS:
        series = df[col].astype(float)
        q1 = float(series.quantile(0.25))
        q3 = float(series.quantile(0.75))
        iqr = q3 - q1
        lower_fence = q1 - 1.5 * iqr
        upper_fence = q3 + 1.5 * iqr
        iqr_outliers = df.loc[(series < lower_fence) | (series > upper_fence), "zone_id"].tolist()

        std = float(series.std(ddof=1))
        mean = float(series.mean())
        z_outliers = []
        if std > 0:
            z_scores = (series - mean) / std
            z_outliers = [
                {"zone_id": zid, "z": round(float(z), 3)}
                for zid, z in zip(df["zone_id"], z_scores)
                if abs(float(z)) > 2.0
            ]

        findings[col] = {
            "label": label,
            "q1": round(q1, 4),
            "q3": round(q3, 4),
            "iqr": round(iqr, 4),
            "iqr_fences": [round(lower_fence, 4), round(upper_fence, 4)],
            "iqr_outliers": iqr_outliers,
            "z_gt_2_outliers": z_outliers,
        }
    return findings


def _svg_header(width: int, height: int, title: str, subtitle: str) -> list[str]:
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" style="font-family: Inter, Segoe UI, Arial, sans-serif; background:#ffffff;">',
        f'<rect width="{width}" height="{height}" fill="#ffffff"/>',
        f'<text x="24" y="30" font-size="16" font-weight="700" fill="#111827">{escape(title)}</text>',
        f'<text x="24" y="48" font-size="11" fill="#6b7280">{escape(subtitle)}</text>',
        f'<rect x="24" y="56" width="{width - 48}" height="20" rx="4" fill="#fef3c7" stroke="#f59e0b" stroke-width="1"/>',
        f'<text x="32" y="70" font-size="10" font-weight="600" fill="#92400e">{escape(SYNTHETIC_BANNER)}</text>',
    ]


def _interp_diverging_color(r: float) -> str:
    """Map correlation r in [-1, 1] to blue -> white -> red hex."""
    r = max(-1.0, min(1.0, float(r)))
    if r >= 0:
        t = r
        red = int(248 + (185 - 248) * t)
        green = int(250 + (28 - 250) * t)
        blue = int(252 + (28 - 252) * t)
    else:
        t = -r
        red = int(248 + (29 - 248) * t)
        green = int(250 + (78 - 250) * t)
        blue = int(252 + (216 - 252) * t)
    return f"#{red:02x}{green:02x}{blue:02x}"


def plot_feature_distributions(df: pd.DataFrame, out_path: Path) -> None:
    width, height = 980, 320
    lines = _svg_header(
        width,
        height,
        "Feature Distributions (IQR Box & Individual Zone Observations)",
        "Five core metrics across 6 synthetic demo zones",
    )

    panel_w = 176
    gap = 12
    start_x = 28
    top_y = 98
    plot_h = 165

    for i, (col, label, unit, _) in enumerate(METRICS):
        px = start_x + i * (panel_w + gap)
        vals = df[col].astype(float).to_numpy()
        vmin, vmax = float(vals.min()), float(vals.max())
        pad = (vmax - vmin) * 0.15 if vmax > vmin else 1.0
        lo, hi = vmin - pad, vmax + pad

        def y_of(v: float) -> float:
            return top_y + plot_h - ((v - lo) / (hi - lo)) * plot_h

        lines.append(f'<rect x="{px}" y="{top_y}" width="{panel_w}" height="{plot_h}" rx="6" fill="#f9fafb" stroke="#e5e7eb"/>')
        lines.append(f'<text x="{px + panel_w / 2}" y="{top_y - 8}" text-anchor="middle" font-size="12" font-weight="600" fill="#1f2937">{escape(label)}</text>')

        q1, med, q3 = np.quantile(vals, [0.25, 0.5, 0.75])
        yq1, ymed, yq3 = y_of(float(q1)), y_of(float(med)), y_of(float(q3))
        ymin_p, ymax_p = y_of(vmin), y_of(vmax)
        cx = px + panel_w * 0.45

        # Whiskers + IQR box
        lines.append(f'<line x1="{cx}" y1="{ymax_p:.1f}" x2="{cx}" y2="{ymin_p:.1f}" stroke="#64748b" stroke-width="1.5"/>')
        lines.append(f'<rect x="{cx - 18:.1f}" y="{yq3:.1f}" width="36" height="{max(2.0, yq1 - yq3):.1f}" fill="#dbeafe" stroke="#2563eb" stroke-width="1.5" rx="2"/>')
        lines.append(f'<line x1="{cx - 18:.1f}" y1="{ymed:.1f}" x2="{cx + 18:.1f}" y2="{ymed:.1f}" stroke="#1e3a8a" stroke-width="2.2"/>')

        # Individual zone dots
        for j, (val, zid, lvl) in enumerate(zip(vals, df["zone_id"], df["priority_level"])):
            dx = cx + 34 + (j % 2) * 14
            dy = y_of(float(val))
            color = PRIORITY_COLORS.get(lvl, "#374151")
            lines.append(f'<circle cx="{dx:.1f}" cy="{dy:.1f}" r="4.2" fill="{color}" stroke="#ffffff" stroke-width="1"/>')
            lines.append(f'<text x="{dx + 7:.1f}" y="{dy + 3:.1f}" font-size="8.5" fill="#4b5563">{escape(zid.replace("zone_00", "Z"))}</text>')

        # Min / median / max annotations
        lines.append(f'<text x="{px + 6}" y="{top_y + 13}" font-size="9" fill="#6b7280">max {vmax:.2f}</text>')
        lines.append(f'<text x="{px + 6}" y="{top_y + plot_h - 5}" font-size="9" fill="#6b7280">min {vmin:.2f}</text>')
        lines.append(f'<text x="{px + panel_w / 2}" y="{top_y + plot_h + 18}" text-anchor="middle" font-size="10" fill="#374151">med {float(med):.2f} {escape(unit)}</text>')

    # Legend
    lx = 28
    ly = height - 16
    for lvl, col_hex in PRIORITY_COLORS.items():
        lines.append(f'<circle cx="{lx}" cy="{ly - 4}" r="4" fill="{col_hex}"/>')
        lines.append(f'<text x="{lx + 8}" y="{ly}" font-size="10" fill="#374151">{escape(lvl)}</text>')
        lx += 78

    lines.append("</svg>")
    out_path.write_text("\n".join(lines), encoding="utf-8")


def plot_correlation_heatmap(corr: pd.DataFrame, out_path: Path) -> None:
    width, height = 620, 520
    lines = _svg_header(
        width,
        height,
        "Pearson Correlation Heatmap",
        "Linear correlations across the 6 synthetic demo zones (descriptive only)",
    )

    labels = [label for _, label, _, _ in METRICS]
    cols = [col for col, _, _, _ in METRICS]
    n = len(cols)
    cell = 74
    ox, oy = 165, 105

    for i, rcol in enumerate(cols):
        lines.append(f'<text x="{ox - 10}" y="{oy + i * cell + cell / 2 + 4}" text-anchor="end" font-size="11" font-weight="600" fill="#1f2937">{escape(labels[i])}</text>')
        lines.append(f'<text x="{ox + i * cell + cell / 2}" y="{oy + n * cell + 20}" text-anchor="middle" font-size="10" font-weight="600" fill="#1f2937">{escape(labels[i])}</text>')
        for j, ccol in enumerate(cols):
            val = float(corr.loc[rcol, ccol])
            fill = _interp_diverging_color(val)
            text_color = "#ffffff" if abs(val) > 0.55 else "#111827"
            rx = ox + j * cell
            ry = oy + i * cell
            lines.append(f'<rect x="{rx}" y="{ry}" width="{cell - 2}" height="{cell - 2}" rx="4" fill="{fill}" stroke="#e5e7eb"/>')
            lines.append(f'<text x="{rx + (cell - 2) / 2}" y="{ry + (cell - 2) / 2 + 4}" text-anchor="middle" font-size="12" font-weight="700" fill="{text_color}">{val:+.3f}</text>')

    lines.append("</svg>")
    out_path.write_text("\n".join(lines), encoding="utf-8")


def plot_pairwise_matrix(df: pd.DataFrame, out_path: Path) -> None:
    width, height = 820, 820
    lines = _svg_header(
        width,
        height,
        "Pairwise Feature Relationships",
        "5×5 scatter matrix colored by rule-based priority level (n=6 synthetic)",
    )

    cols = [col for col, _, _, _ in METRICS]
    labels = [label for _, label, _, _ in METRICS]
    n = len(cols)
    cell = 132
    gap = 10
    ox, oy = 95, 98

    for i, ycol in enumerate(cols):
        lines.append(f'<text x="{ox - 8}" y="{oy + i * (cell + gap) + cell / 2}" text-anchor="end" font-size="10" font-weight="600" fill="#1f2937">{escape(labels[i])}</text>')
        for j, xcol in enumerate(cols):
            px = ox + j * (cell + gap)
            py = oy + i * (cell + gap)
            lines.append(f'<rect x="{px}" y="{py}" width="{cell}" height="{cell}" rx="4" fill="#f9fafb" stroke="#e5e7eb"/>')
            if i == n - 1:
                lines.append(f'<text x="{px + cell / 2}" y="{py + cell + 16}" text-anchor="middle" font-size="10" font-weight="600" fill="#1f2937">{escape(labels[j])}</text>')

            if i == j:
                # Mini bar histogram
                vals = df[xcol].astype(float).to_numpy()
                counts, _ = np.histogram(vals, bins=4)
                bw = (cell - 20) / 4.0
                max_c = max(1, int(counts.max()))
                for b, cnt in enumerate(counts):
                    bh = (cnt / max_c) * (cell - 32)
                    bx = px + 10 + b * bw
                    by = py + cell - 10 - bh
                    lines.append(f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bw - 2:.1f}" height="{bh:.1f}" fill="#93c5fd" stroke="#2563eb" stroke-width="0.8"/>')
            else:
                xs = df[xcol].astype(float).to_numpy()
                ys = df[ycol].astype(float).to_numpy()
                xmin, xmax = float(xs.min()), float(xs.max())
                ymin, ymax = float(ys.min()), float(ys.max())
                xpad = (xmax - xmin) * 0.12 if xmax > xmin else 1.0
                ypad = (ymax - ymin) * 0.12 if ymax > ymin else 1.0
                for xv, yv, lvl in zip(xs, ys, df["priority_level"]):
                    sx = px + 10 + ((float(xv) - (xmin - xpad)) / ((xmax + xpad) - (xmin - xpad))) * (cell - 20)
                    sy = py + cell - 10 - ((float(yv) - (ymin - ypad)) / ((ymax + ypad) - (ymin - ypad))) * (cell - 20)
                    lines.append(f'<circle cx="{sx:.1f}" cy="{sy:.1f}" r="4" fill="{PRIORITY_COLORS.get(lvl, "#374151")}" stroke="#ffffff" stroke-width="0.8"/>')

    lines.append("</svg>")
    out_path.write_text("\n".join(lines), encoding="utf-8")


def plot_bivariate_scatter(
    df: pd.DataFrame,
    x_col: str,
    x_label: str,
    title: str,
    out_path: Path,
) -> dict[str, float]:
    width, height = 720, 440
    lines = _svg_header(
        width,
        height,
        title,
        f"Zone-level {x_label} vs. Land Surface Temperature (°C) · descriptive OLS reference line only",
    )

    ox, oy = 76, 98
    pw, ph = 590, 275
    xs = df[x_col].astype(float).to_numpy()
    ys = df["land_surface_temp_c"].astype(float).to_numpy()

    xmin, xmax = float(xs.min()), float(xs.max())
    ymin, ymax = float(ys.min()), float(ys.max())
    xpad = (xmax - xmin) * 0.15 if xmax > xmin else 0.1
    ypad = (ymax - ymin) * 0.15 if ymax > ymin else 1.0
    xlo, xhi = xmin - xpad, xmax + xpad
    ylo, yhi = ymin - ypad, ymax + ypad

    def sx(v: float) -> float:
        return ox + ((v - xlo) / (xhi - xlo)) * pw

    def sy(v: float) -> float:
        return oy + ph - ((v - ylo) / (yhi - ylo)) * ph

    lines.append(f'<rect x="{ox}" y="{oy}" width="{pw}" height="{ph}" fill="#f9fafb" stroke="#d1d5db"/>')

    # Gridlines (5 ticks)
    for k in range(5):
        frac = k / 4.0
        gx = ox + frac * pw
        gy = oy + ph - frac * ph
        xv = xlo + frac * (xhi - xlo)
        yv = ylo + frac * (yhi - ylo)
        lines.append(f'<line x1="{gx:.1f}" y1="{oy}" x2="{gx:.1f}" y2="{oy + ph}" stroke="#e5e7eb" stroke-dasharray="3,3"/>')
        lines.append(f'<line x1="{ox}" y1="{gy:.1f}" x2="{ox + pw}" y2="{gy:.1f}" stroke="#e5e7eb" stroke-dasharray="3,3"/>')
        lines.append(f'<text x="{gx:.1f}" y="{oy + ph + 16}" text-anchor="middle" font-size="10" fill="#6b7280">{xv:.2f}</text>')
        lines.append(f'<text x="{ox - 8}" y="{gy + 3:.1f}" text-anchor="end" font-size="10" fill="#6b7280">{yv:.1f}</text>')

    # Descriptive OLS line
    slope, intercept = np.polyfit(xs, ys, 1)
    r = float(np.corrcoef(xs, ys)[0, 1])
    y_start = float(slope * xlo + intercept)
    y_end = float(slope * xhi + intercept)
    lines.append(f'<line x1="{sx(xlo):.1f}" y1="{sy(y_start):.1f}" x2="{sx(xhi):.1f}" y2="{sy(y_end):.1f}" stroke="#64748b" stroke-width="1.8" stroke-dasharray="6,4"/>')

    # Points
    for xv, yv, zid, lvl in zip(xs, ys, df["zone_id"], df["priority_level"]):
        cx, cy = sx(float(xv)), sy(float(yv))
        color = PRIORITY_COLORS.get(lvl, "#374151")
        lines.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="6.5" fill="{color}" stroke="#ffffff" stroke-width="1.5"/>')
        lines.append(f'<text x="{cx + 9:.1f}" y="{cy + 3:.1f}" font-size="10.5" font-weight="600" fill="#1f2937">{escape(zid)} ({yv:.1f}°C)</text>')

    lines.append(f'<text x="{ox + pw / 2}" y="{oy + ph + 38}" text-anchor="middle" font-size="12" font-weight="600" fill="#1f2937">{escape(x_label)}</text>')
    lines.append(f'<text x="20" y="{oy + ph / 2}" transform="rotate(-90 20 {oy + ph / 2})" text-anchor="middle" font-size="12" font-weight="600" fill="#1f2937">Land Surface Temperature (°C)</text>')
    lines.append(f'<text x="{ox + pw - 8}" y="{oy + 18}" text-anchor="end" font-size="11" font-weight="600" fill="#374151">r = {r:+.4f} · slope = {float(slope):+.2f} °C/unit (descriptive, n=6)</text>')

    lines.append("</svg>")
    out_path.write_text("\n".join(lines), encoding="utf-8")
    return {"pearson_r": round(r, 4), "ols_slope": round(float(slope), 4), "ols_intercept": round(float(intercept), 4)}


def main() -> None:
    if not DEMO_DATA_PATH.exists():
        raise FileNotFoundError(f"Demo dataset not found: {DEMO_DATA_PATH}")

    raw = json.loads(DEMO_DATA_PATH.read_text(encoding="utf-8"))
    validation = validate_dataset(raw)
    df = build_dataframe(raw)

    metric_cols = [col for col, _, _, _ in METRICS]
    desc = df[metric_cols].describe().T
    desc["iqr"] = desc["75%"] - desc["25%"]

    pearson_corr = df[metric_cols].corr(method="pearson")
    spearman_corr = df[metric_cols].corr(method="spearman")
    outliers = detect_outliers(df)

    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    plot_feature_distributions(df, REPORT_DIR / "feature_distributions.svg")
    plot_correlation_heatmap(pearson_corr, REPORT_DIR / "correlation_heatmap.svg")
    plot_pairwise_matrix(df, REPORT_DIR / "pairwise_relationships.svg")
    lst_ndvi_fit = plot_bivariate_scatter(
        df,
        "ndvi",
        "NDVI (unitless)",
        "LST vs. NDVI",
        REPORT_DIR / "lst_vs_ndvi.svg",
    )
    lst_ndbi_fit = plot_bivariate_scatter(
        df,
        "ndbi",
        "NDBI (unitless)",
        "LST vs. NDBI",
        REPORT_DIR / "lst_vs_ndbi.svg",
    )

    summary_payload = {
        "source_file": str(DEMO_DATA_PATH.relative_to(REPO_ROOT).as_posix()),
        "is_synthetic": True,
        "record_count": int(len(df)),
        "validation": validation,
        "descriptive_stats": desc.round(4).to_dict(orient="index"),
        "pearson_correlation": pearson_corr.round(4).to_dict(),
        "spearman_correlation": spearman_corr.round(4).to_dict(),
        "outliers": outliers,
        "bivariate_fits": {
            "lst_vs_ndvi": lst_ndvi_fit,
            "lst_vs_ndbi": lst_ndbi_fit,
        },
        "priority_distribution": df["priority_level"].value_counts().to_dict(),
    }
    (REPORT_DIR / "eda_summary.json").write_text(
        json.dumps(summary_payload, indent=2),
        encoding="utf-8",
    )

    # Build Markdown report
    zone_table_rows = "\n".join(
        f"| `{r.zone_id}` | {r.name} | ({r.row}, {r.col}) | {r.land_surface_temp_c:.1f} | {r.ndvi:.2f} | {r.ndbi:.2f} | {r.vegetation_pct:.1f} | {r.built_up_pct:.1f} | {r.other_cover_pct:.1f} | {r.priority_score} | `{r.priority_level}` |"
        for r in df.itertuples(index=False)
    )

    stats_rows = "\n".join(
        f"| `{col}` | {int(desc.loc[col, 'count'])} | {desc.loc[col, 'mean']:.3f} | {desc.loc[col, 'std']:.3f} | {desc.loc[col, 'min']:.3f} | {desc.loc[col, '25%']:.3f} | {desc.loc[col, '50%']:.3f} | {desc.loc[col, '75%']:.3f} | {desc.loc[col, 'max']:.3f} | {desc.loc[col, 'iqr']:.3f} |"
        for col in metric_cols
    )

    corr_header = "| Feature | " + " | ".join(f"`{c}`" for c in metric_cols) + " |"
    corr_sep = "| --- | " + " | ".join("---:" for _ in metric_cols) + " |"
    corr_rows = "\n".join(
        f"| `{r}` | " + " | ".join(f"{pearson_corr.loc[r, c]:+.4f}" for c in metric_cols) + " |"
        for r in metric_cols
    )

    outlier_rows = "\n".join(
        f"| `{col}` | [{info['iqr_fences'][0]}, {info['iqr_fences'][1]}] | {info['iqr_outliers'] or 'None'} | {info['z_gt_2_outliers'] or 'None'} |"
        for col, info in outliers.items()
    )

    report_md = f"""# HEATMAP AI — Phase 3.2 Exploratory Data Analysis (EDA)

> **SYNTHETIC DEMO DATA WARNING:** All **6 records** in `geospatial/app/data/demo_zones.json` are **synthetic demo observations** (`is_synthetic: true`, `acquisition_date: null`). They are **not** satellite observations, no model was trained, and **no statistical conclusions or generalization claims can be made from $n = 6$ synthetic records**.

---

## 1. Dataset Overview & Schema Validation

- **Source inspected (read-only):** `geospatial/app/data/demo_zones.json`
- **Record count:** `{validation['record_count']}` zones (`2 × 3` synthetic grid centered at `28.6139° N, 77.209° E`)
- **Schema & integrity status:** `{'PASS' if validation['is_valid'] else 'FAIL'}`
  - Missing top-level keys: `{validation['missing_top_keys']}`
  - Missing field values: `{len(validation['missing_values'])}`
  - Type / non-finite errors: `{len(validation['type_errors'])}`
  - Duplicate `zone_id` / `name` / `(row, col)`: `{len(validation['duplicate_ids'])}` / `{len(validation['duplicate_names'])}` / `{len(validation['duplicate_coords'])}`
  - Physical range violations: `{len(validation['range_violations'])}`
  - Land-cover sum (`vegetation_pct + built_up_pct > 100%`) violations: `{len(validation['consistency_notes'])}`

### Zone Inventory & Rule-Based Baseline Scores

| `zone_id` | Name | Grid `(row, col)` | LST (°C) | NDVI | NDBI | Veg (%) | Built-up (%) | Other Cover (%) | Score | Priority |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
{zone_table_rows}

---

## 2. Descriptive Statistics

| Feature | Count | Mean | Std (ddof=1) | Min | 25% | 50% (Median) | 75% | Max | IQR |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
{stats_rows}

---

## 3. Relationships & Correlations (Descriptive Only, $n = 6$)

### Pearson Correlation Matrix

{corr_header}
{corr_sep}
{corr_rows}

- **LST vs. NDVI:** Pearson $r = {lst_ndvi_fit['pearson_r']:+.4f}$, descriptive OLS slope $= {lst_ndvi_fit['ols_slope']:+.2f}\\,^\\circ\\text{{C}}$ per NDVI unit.
- **LST vs. NDBI:** Pearson $r = {lst_ndbi_fit['pearson_r']:+.4f}$, descriptive OLS slope $= {lst_ndbi_fit['ols_slope']:+.2f}\\,^\\circ\\text{{C}}$ per NDBI unit.
- **Spearman rank correlations:** `land_surface_temp_c` has $\\rho = {spearman_corr.loc['land_surface_temp_c', 'ndvi']:+.4f}$ with `ndvi` and $\\rho = {spearman_corr.loc['land_surface_temp_c', 'ndbi']:+.4f}$ with `ndbi`.

---

## 4. Outliers & Suspicious Value Checks

| Feature | Tukey IQR Fence `[Q1 - 1.5·IQR, Q3 + 1.5·IQR]` | IQR Outliers | `|z| > 2.0` Outliers |
| --- | --- | --- | --- |
{outlier_rows}

### Suspicious / Synthetic Artifacts Observed
1. **Near-perfect monotonic collinearity:** Every pairwise correlation magnitude is $|r| \\ge 0.96$ (and Spearman $|\\rho| = 1.000$ across all 5 metrics), which reflects hand-crafted monotonic demo ordering rather than noisy real-world satellite retrievals.
2. **Low sample size ($n = 6$):** Standard deviations, quantiles, and correlation coefficients have very high sampling variance and zero statistical power for hypothesis testing or ML training.
3. **Unexplained residual land cover (`other_cover_pct`):** `100 - (vegetation_pct + built_up_pct)` ranges from `6.0%` (`zone_001`) to `20.0%` (`zone_004` / `zone_006`), representing implicit bare soil/water/roads without an explicit schema field.

---

## 5. Generated Plots

- `feature_distributions.svg` — Strip/box distributions across all 5 metrics
- `correlation_heatmap.svg` — 5×5 Pearson correlation matrix
- `pairwise_relationships.svg` — 5×5 pairwise scatter/histogram matrix
- `lst_vs_ndvi.svg` — LST vs. NDVI scatter with descriptive OLS reference line
- `lst_vs_ndbi.svg` — LST vs. NDBI scatter with descriptive OLS reference line

---

## 6. Limitations

1. **Synthetic only:** All values are illustrative demo fixtures; do not train models or infer real-world Delhi urban heat patterns from this file.
2. **No model training:** Priority scores shown in Section 1 come strictly from the deterministic `weighted_rule_based` v1.0.0 formula in `ml-ai/app/services/scoring.py`.
3. **Next prerequisite:** Real satellite training data (`is_synthetic: false`, multi-city, multi-date) must be acquired and validated per `docs/ML_PROBLEM_FORMULATION.md` before any regression/classification training begins.
"""
    (REPORT_DIR / "eda_report.md").write_text(report_md, encoding="utf-8")
    print(f"EDA complete. Outputs written to {REPORT_DIR}")


if __name__ == "__main__":
    main()
