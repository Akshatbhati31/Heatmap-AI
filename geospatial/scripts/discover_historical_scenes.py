"""Discover a genuine Landsat catalogue and select scenes (Phase 2.4).

STAC search only — no raster downloads. Writes a timestamped catalogue
(all candidates with reasons) and selection manifest under
geospatial/data/manifests/. Selection is deterministic and never based
on resulting temperature.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import httpx  # noqa: E402

from historical_common import (  # noqa: E402
    LANDSAT_COLLECTION,
    STAC_BASE,
    search_all,
    select_scenes,
    summarise_item,
    load_config,
)

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = ROOT / "configs" / "historical_acquisition.json"


async def run(cfg: dict, out_catalogue: Path, out_selected: Path) -> dict:
    bbox = cfg["study_area"]["bbox"]
    period = cfg["period"]
    sel = cfg.get("selection") or {}
    body = {
        "collections": [LANDSAT_COLLECTION],
        "bbox": list(bbox),
        "datetime": f"{period['start']}T00:00:00Z/{period['end']}T23:59:59Z",
        "query": {"eo:cloud_cover": {"lte": float(sel.get("max_cloud_cover_pct") or 40.0)}},
        "limit": 100,
    }
    timeout = float((cfg.get("resources") or {}).get("stac_timeout_seconds") or 30)
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
        items = await search_all(client, f"{STAC_BASE}/search", body, max_pages=50)
    summaries = [summarise_item(item, bbox) for item in items]
    selected, rejected = select_scenes(summaries, cfg)
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    by_year = Counter(s["date"][:4] for s in selected if s.get("date"))
    catalogue = {
        "schema_version": 1,
        "dataset_id": cfg.get("dataset_id"),
        "generated_at": now,
        "period": period,
        "study_area": cfg.get("study_area"),
        "counts": {
            "candidates": len(summaries),
            "selected": len(selected),
            "rejected": len(rejected),
            "selected_by_year": dict(sorted(by_year.items())),
            "rejection_reasons": dict(Counter(r["reason"].split(":")[0] for r in rejected)),
        },
        "candidates": summaries,
        "selection": {"selected": selected, "rejected": rejected},
    }
    out_catalogue.parent.mkdir(parents=True, exist_ok=True)
    out_catalogue.write_text(json.dumps(catalogue, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    selection_file = {
        "schema_version": 1,
        "dataset_id": cfg.get("dataset_id"),
        "generated_at": now,
        "source_catalogue": out_catalogue.name,
        "selected_scene_ids": [s["scene_id"] for s in selected],
        "selected": selected,
    }
    out_selected.write_text(json.dumps(selection_file, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return catalogue


async def _main_async(args: argparse.Namespace) -> int:
    cfg = load_config(args.config)
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_cat = Path(args.out_catalogue) if args.out_catalogue else ROOT / "data" / "manifests" / f"historical-catalogue-{ts}.json"
    out_sel = Path(args.out_selected) if args.out_selected else ROOT / "data" / "manifests" / f"historical-selected-{ts}.json"
    catalogue = await run(cfg, out_cat, out_sel)
    counts = catalogue["counts"]
    print(f"candidates={counts['candidates']} selected={counts['selected']} rejected={counts['rejected']}")
    print(f"selected_by_year={counts['selected_by_year']}")
    print(f"catalogue={out_cat}")
    print(f"selection={out_sel}")
    return 0 if counts["candidates"] > 0 else 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Discover Landsat historical catalogue (STAC only).")
    parser.add_argument("--config", default=str(DEFAULT_CONFIG))
    parser.add_argument("--out-catalogue", default=None)
    parser.add_argument("--out-selected", default=None)
    args = parser.parse_args()
    return asyncio.run(_main_async(args))


if __name__ == "__main__":
    raise SystemExit(main())
