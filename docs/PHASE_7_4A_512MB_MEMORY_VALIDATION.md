# HEATMAP AI — Phase 7.4A 512 MB Memory Profiling & Validation

**Verdict (with `SHADOW_ML_ENABLED=true` and `B_surface_era5_rf.joblib`):** **`EXCEEDS LIMIT`**  
**Verdict (with `SHADOW_ML_ENABLED=false`, default production mode):** **`FITS COMFORTABLY`** (`108.40 MB` RSS vs. `512 MB`).

---

## 1. Actual `psutil` (`7.2.2`) Memory Measurements

Measured on Windows Python 3.12 using `psutil.Process().memory_info()` (`rss` and `peak_wset`) against the real `95.241 MB` `B_surface_era5_rf.joblib` artifact and genuine held-out Delhi row `delhi_1km_r001_c033` (`2025-09-26T05:25:16Z`):

| Stage | Settled RSS (MB) | Peak Working Set (MB) | Delta vs. Previous RSS |
| --- | ---: | ---: | ---: |
| Python baseline | `81.93` | `81.93` | — |
| After FastAPI + app imports | `108.39` | `108.39` | `+26.46 MB` |
| After startup (`SHADOW_ML_ENABLED=false`) | **`108.40`** | **`108.40`** | `+0.01 MB` |
| After loading `95.241 MB` RF (`4,278.03 ms`) | **`624.69`** | **`1,062.01`** | **`+516.29 MB`** |
| Before inference (after reading Parquet + `gc.collect`) | `801.84` | `1,062.01` | — |
| After genuine LST inference (`174.22 ms`) | `806.64` | **`1,062.01`** | `+4.80 MB` |

- **Artifact Size & Load Duration:** `95.241 MB` compressed on disk; deserialized in **`4,278.03 ms` (`~4.28 s`)**; single model copy loaded (`ShadowMLService` singleton).
- **Inference Output:** `HTTP 200`, `estimated_lst_c: 34.248 °C`, `uncertainty_90_interval_c: [28.361, 40.135]` (`global_split_conformal`), latency `174.22 ms`.
- **Available Headroom vs. Render Free (`512 MB`):** **`-550.01 MB` (`peak_wset 1,062.01 MB > 512 MB`; settled post-load RSS `624.69 MB > 512 MB`)**.

---

## 2. Memory-Limit Simulation Limitation

- `docker` CLI is not installed in this local Windows environment, and Windows does not provide Linux cgroups / `ulimit -v` container enforcement.
- Therefore, a hard `512 MB` Linux cgroup OOM simulation was **not** executed; however, because `psutil` directly measured `624.69 MB` settled RSS and `1,062.01 MB` peak working set for a single process, a `512 MB` Linux container would reliably OOM-kill during `joblib.load()`.

---

## 3. Worker Configuration Analysis

- **1 Worker (`--workers 1`):**
  - `SHADOW_ML_ENABLED=false`: `~108.4 MB` RSS — **safe on Render Free `512 MB`**.
  - `SHADOW_ML_ENABLED=true` (`B_surface_era5_rf.joblib`): `~625 MB` settled RSS, `~1,062 MB` peak — requires **`>= 2 GB` RAM** (Render Standard / Pro).
- **2 Workers (`--workers 2`):**
  - Workers do **not** share `joblib`-loaded scikit-learn trees across processes; 2 workers would require **`~1.25 GB` settled RSS** and up to **`~2.12 GB` peak** during concurrent startup.

---

## 4. Recommendations

1. **Keep `SHADOW_ML_ENABLED=false` on Render Free (`512 MB`)** — production `/api/v1/analyze` stays at `~108.4 MB` RSS.
2. **Do not enable `B_surface_era5_rf.joblib` on `< 2 GB` RAM instances.**
3. **Lightweight Alternative for Low-RAM Shadow Mode:** In Phase 4.9, `D_surface_era5_xgb` compressed to **`0.239 MB`** (~398× smaller than RF) with `2.9009°C` chronological RMSE (`R² 0.8634`); profiling `D_surface_era5_xgb` is recommended if shadow LST inference must fit inside `512 MB`.
