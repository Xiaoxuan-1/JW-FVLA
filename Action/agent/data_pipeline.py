from __future__ import annotations

import json
import logging
import os
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urljoin, urlparse

import imageio.v2 as imageio
import numpy as np
import requests

from .physics_params import build_physics_query, compute_sequence_physics

logger = logging.getLogger(__name__)

JSOC_HMI_FITS_BASE = "https://jsoc1.stanford.edu/data/hmi/fits"
SWPC_SOLAR_REGIONS_URL = "https://services.swpc.noaa.gov/json/solar_regions.json"
GOES_XRAY_URL = "https://services.swpc.noaa.gov/json/goes/primary/xrays-7-day.json"
GOES_TARGET_ENERGY = "0.1-0.8nm"
EDITED_EVENTS_URL = "https://services.swpc.noaa.gov/json/edited_events.json"
SOLAR_ROTATION_DEG_PER_DAY = 14.18

_LOC_RE = re.compile(
    r"^\s*([NS])(\d+(?:\.\d+)?)([EW])(\d+(?:\.\d+)?)\*?\s*$",
    re.IGNORECASE,
)


@dataclass
class RegionSample:
    sample_id: str
    region_id: str
    query: str
    images: List[str]
    metadata: Dict[str, Any]

    def to_record(self) -> Dict[str, Any]:
        return {
            "sample_id": self.sample_id,
            "query": self.query,
            "images": self.images,
            "metadata": self.metadata,
        }


def parse_swpc_location(loc: str) -> Optional[Tuple[float, float]]:
    if not loc:
        return None
    m = _LOC_RE.match(loc.strip().upper().rstrip("*"))
    if not m:
        return None
    lat_sign, lat_s, lon_sign, lon_s = m.group(1), m.group(2), m.group(3), m.group(4)
    lat = float(lat_s) * (1.0 if lat_sign == "N" else -1.0)
    lon_mag = float(lon_s)
    lon = lon_mag if lon_sign == "W" else -lon_mag
    return lat, lon


def fetch_realtime_sources(
    timeout: int = 60,
    *,
    dump_dir: Optional[str] = None,
    now_utc: Optional[datetime] = None,
) -> Dict[str, Any]:
    current = now_utc or datetime.now(timezone.utc)
    r = requests.get(SWPC_SOLAR_REGIONS_URL, timeout=timeout)
    r.raise_for_status()
    solar_regions_data = r.json()
    report_day = current.strftime("%Y-%m-%d")
    goes_data: List[Dict[str, Any]] = []
    edited_events_data: List[Dict[str, Any]] = []
    try:
        goes_data = requests.get(GOES_XRAY_URL, timeout=timeout).json()
    except Exception as ex:
        logger.warning("fetch goes failed: %s", ex)
    goes_data = [r for r in goes_data if str(r.get("energy", "")).strip() == GOES_TARGET_ENERGY]
    try:
        edited_events_data = requests.get(EDITED_EVENTS_URL, timeout=timeout).json()
    except Exception as ex:
        logger.warning("fetch edited_events failed: %s", ex)

    if dump_dir:
        os.makedirs(dump_dir, exist_ok=True)
        _write_json(os.path.join(dump_dir, "solar_regions.json"), solar_regions_data)
        _write_json(os.path.join(dump_dir, "goes_primary_xrays_7day.json"), goes_data)
        _write_json(os.path.join(dump_dir, "edited_events.json"), edited_events_data)

    by_obs_date: Dict[str, List[Dict[str, Any]]] = {}
    for row in solar_regions_data:
        obs = str(row.get("observed_date") or "").strip()[:10]
        if not obs:
            continue
        by_obs_date.setdefault(obs, []).append(row)

    # Strategy requested by user:
    # 1) Prefer today if update is substantial.
    # 2) If today only partial (especially single-region update), use latest previous day as base.
    # 3) In partial mode, de-duplicate by NOAA and let today's rows override same NOAA from previous day.
    sorted_dates = sorted(by_obs_date.keys(), reverse=True)
    prev_date = next((d for d in sorted_dates if d != report_day), "")
    today_rows = by_obs_date.get(report_day, [])
    prev_rows = by_obs_date.get(prev_date, []) if prev_date else []
    today_n = len(today_rows)
    prev_n = len(prev_rows)

    use_today = False
    decision_reason = ""
    substantial_threshold = max(3, int(round(prev_n * 0.7))) if prev_n > 0 else 3
    if today_n == 0:
        use_today = False
        decision_reason = "today_empty_use_previous"
    elif prev_n == 0:
        use_today = True
        decision_reason = "no_previous_use_today"
    elif today_n >= substantial_threshold:
        use_today = True
        decision_reason = "today_substantial_use_today"
    else:
        use_today = False
        decision_reason = "today_partial_use_previous_with_today_override"

    if use_today:
        selected_obs_dates = [report_day]
        selected_rows = today_rows
    else:
        selected_obs_dates = [prev_date] if prev_date else []
        base_by_noaa: Dict[str, Dict[str, Any]] = {}
        for row in prev_rows:
            rid = str(row.get("region") or "").strip()
            if rid:
                base_by_noaa[rid] = row
        for row in today_rows:
            rid = str(row.get("region") or "").strip()
            if rid:
                base_by_noaa[rid] = row
        selected_rows = list(base_by_noaa.values())
        if today_rows:
            selected_obs_dates.append(report_day)

    active_regions: List[Dict[str, Any]] = []
    for row in selected_rows:
        rid = str(row.get("region") or "").strip()
        if not rid:
            continue
        active_regions.append(
            {
                "NOAA Number": rid,
                "Position": str(row.get("location") or "N/A"),
                "Hale Class": str(row.get("mag_class") or "N/A"),
                "McIntosh Class": str(row.get("spot_class") or "N/A"),
                "Area": str(row.get("area") if row.get("area") is not None else "N/A"),
                "Spots": str(
                    row.get("number_spots")
                    if row.get("number_spots") is not None
                    else row.get("num_spots", "N/A")
                ),
            }
        )
    meta = {
        "report_utc_date": report_day,
        "selected_observed_dates": selected_obs_dates,
        "report_day_regions": len(by_obs_date.get(report_day, [])),
        "previous_day": prev_date,
        "previous_day_regions": prev_n,
        "substantial_threshold": substantial_threshold,
        "decision_reason": decision_reason,
        "selected_regions": len(selected_rows),
        "available_observed_dates": sorted(by_obs_date.keys())[-7:],
    }
    if dump_dir:
        _write_json(os.path.join(dump_dir, "source_selection_meta.json"), meta)

    return {
        "report_utc_date": report_day,
        "active_regions": active_regions,
        "source_meta": meta,
    }


def filter_regions_by_latlon(
    regions: List[Dict[str, Any]],
    *,
    abs_lat_max: float = 60.0,
    abs_lon_max: float = 60.0,
    max_regions: int = 12,
) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for row in regions:
        pos = str(row.get("Position") or row.get("location") or "")
        parsed = parse_swpc_location(pos)
        if not parsed:
            continue
        lat, lon = parsed
        if abs(lat) <= abs_lat_max and abs(lon) <= abs_lon_max:
            row_copy = dict(row)
            row_copy["lat_deg"] = lat
            row_copy["lon_deg"] = lon
            out.append(row_copy)
    out.sort(key=lambda r: str(r.get("NOAA Number", "")))
    if max_regions > 0:
        return out[:max_regions]
    return out


def _jsoc_day_url(report_date: str) -> str:
    d = datetime.strptime(report_date[:10], "%Y-%m-%d")
    return f"{JSOC_HMI_FITS_BASE}/{d.year:04d}/{d.month:02d}/{d.day:02d}/"


def _list_fits_urls(day_url: str, timeout: int = 60) -> List[str]:
    r = requests.get(day_url, timeout=timeout)
    r.raise_for_status()
    hrefs = re.findall(r'href=["\']([^"\']+\.fits)["\']', r.text, re.IGNORECASE)
    out: List[str] = []
    seen = set()
    for h in hrefs:
        u = urljoin(day_url, h)
        if u not in seen:
            seen.add(u)
            out.append(u)
    return out


def _fits_sort_key(url: str) -> int:
    base = os.path.basename(urlparse(url).path)
    m = re.search(r"(\d{8})_(\d{6})", base)
    if not m:
        return 0
    return int(m.group(1)) * 1_000_000 + int(m.group(2))


def _fits_datetime(url: str) -> Optional[datetime]:
    base = os.path.basename(urlparse(url).path)
    m = re.search(r"(\d{8})_(\d{6})", base)
    if not m:
        return None
    try:
        return datetime.strptime(m.group(1) + m.group(2), "%Y%m%d%H%M%S").replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def _pick_evenly(urls: List[str], n: int) -> List[str]:
    if not urls:
        return []
    urls = sorted(urls, key=_fits_sort_key)
    if len(urls) <= n:
        return urls
    idxs = [int(round(i * (len(urls) - 1) / (n - 1))) for i in range(n)]
    picked = []
    seen = set()
    for i in idxs:
        if i in seen:
            continue
        seen.add(i)
        picked.append(urls[i])
    while len(picked) < n:
        for u in urls:
            if u not in picked:
                picked.append(u)
            if len(picked) >= n:
                break
    return picked[:n]


def _collect_recent_fits_urls(
    end_time_utc: datetime,
    *,
    min_images: int,
    max_scan_days: int = 14,
) -> List[str]:
    urls: List[str] = []
    seen = set()
    for delta in range(max_scan_days + 1):
        day = (end_time_utc - timedelta(days=delta)).strftime("%Y-%m-%d")
        day_url = _jsoc_day_url(day)
        try:
            day_urls = _list_fits_urls(day_url)
        except Exception as ex:
            logger.warning("list fits failed day_url=%s err=%s", day_url, ex)
            continue
        for u in day_urls:
            if u in seen:
                continue
            seen.add(u)
            urls.append(u)
        candidate = [
            u
            for u in urls
            if ("magnetogram" in u.lower()) or ("hmi.m_" in os.path.basename(u).lower())
        ]
        past = [u for u in candidate if (_fits_datetime(u) is None) or (_fits_datetime(u) <= end_time_utc)]
        if len(past) >= max(1, min_images):
            break
    return urls


def _write_json(path: str, obj: Any) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)


def _download_if_missing(url: str, dest_dir: str, timeout: int = 120) -> str:
    os.makedirs(dest_dir, exist_ok=True)
    name = os.path.basename(urlparse(url).path) or "unknown.fits"
    path = os.path.join(dest_dir, name)
    if os.path.isfile(path) and os.path.getsize(path) > 0:
        return path
    r = requests.get(url, timeout=timeout, stream=True)
    r.raise_for_status()
    tmp = f"{path}.part"
    with open(tmp, "wb") as f:
        for chunk in r.iter_content(chunk_size=1 << 20):
            if chunk:
                f.write(chunk)
    os.replace(tmp, path)
    return path


def download_latest_hmi_series(
    report_date: str,
    full_disk_dir: str,
    *,
    n_frames: int = 30,
    end_time_utc: Optional[datetime] = None,
    lookback_image_count: int = 30,
    max_scan_days: int = 14,
) -> List[str]:
    anchor = end_time_utc or datetime.now(timezone.utc)
    target_count = max(1, max(n_frames, lookback_image_count))
    urls = _collect_recent_fits_urls(
        anchor,
        min_images=target_count,
        max_scan_days=max_scan_days,
    )
    if not urls:
        raise RuntimeError("no fits urls found in lookback window")

    candidate_urls = [
        u
        for u in urls
        if ("magnetogram" in u.lower()) or ("hmi.m_" in os.path.basename(u).lower())
    ]
    if len(candidate_urls) < n_frames:
        candidate_urls = urls

    past_urls: List[str] = []
    for u in candidate_urls:
        dt = _fits_datetime(u)
        if dt is None or dt <= anchor:
            past_urls.append(u)
    if len(past_urls) < n_frames:
        raise RuntimeError(f"only {len(past_urls)} fits available up to {anchor.isoformat()}")

    past_urls.sort(key=_fits_sort_key)
    picked = past_urls[-n_frames:]
    local_paths: List[str] = []
    for u in picked:
        try:
            local_paths.append(_download_if_missing(u, full_disk_dir))
        except Exception as ex:
            logger.warning("download fits failed url=%s err=%s", u, ex)
    if len(local_paths) < n_frames:
        raise RuntimeError(f"downloaded {len(local_paths)}/{n_frames} fits only")
    return local_paths[:n_frames]


def _hmi_norm(image: np.ndarray, threshold: int = 1000) -> np.ndarray:
    image = np.nan_to_num(image)
    image = np.clip(image, -threshold, threshold)
    normalized = (image + threshold) / (2.0 * threshold) * 255.0
    return normalized.astype(np.uint8)


def crop_region_sequence(
    region_row: Dict[str, Any],
    fits_paths: List[str],
    out_ar_dir: str,
    *,
    n_frames: int = 30,
    crop_size: int = 150,
) -> List[str]:
    lat = float(region_row.get("lat_deg"))
    lon = float(region_row.get("lon_deg"))
    fits_sorted = sorted(fits_paths)[:n_frames]
    if len(fits_sorted) < n_frames:
        raise RuntimeError(f"fits count<{n_frames}")

    use_precise = True
    try:
        import astropy.units as u
        import sunpy.map
        from astropy.coordinates import SkyCoord
        from sunpy.coordinates import frames
    except Exception as ex:
        use_precise = False
        logger.warning("sunpy precise crop unavailable, fallback to approximate crop: %s", ex)

    os.makedirs(out_ar_dir, exist_ok=True)
    pngs: List[str] = []
    half_size = max(1, int(crop_size // 2))
    fits_dt = {fp: _fits_datetime(fp) for fp in fits_sorted}
    anchor_fp = max(fits_sorted, key=_fits_sort_key)
    anchor_dt = fits_dt.get(anchor_fp) or datetime.now(timezone.utc)

    carr_lon = None
    carr_lat = None
    if use_precise:
        try:
            anchor_map = sunpy.map.Map(anchor_fp, memmap=True)
            anchor_stony = SkyCoord(
                lon=lon * u.deg,
                lat=lat * u.deg,
                frame=frames.HeliographicStonyhurst(obstime=anchor_map.date),
            )
            anchor_carr = anchor_stony.transform_to(
                frames.HeliographicCarrington(obstime=anchor_map.date, observer="earth")
            )
            carr_lon = float(anchor_carr.lon.deg)
            carr_lat = float(anchor_carr.lat.deg)
        except Exception as ex:
            logger.warning("prepare carrington anchor failed, fallback approximate crop: %s", ex)
            use_precise = False

    for i, fits_path in enumerate(fits_sorted):
        try:
            if use_precise:
                hmi_map = sunpy.map.Map(fits_path, memmap=True)
                target = SkyCoord(
                    lon=float(carr_lon) * u.deg,
                    lat=float(carr_lat) * u.deg,
                    frame=frames.HeliographicCarrington(obstime=hmi_map.date, observer="earth"),
                )
                pix = hmi_map.world_to_pixel(target)
                x, y = int(pix.x.value), int(pix.y.value)
                data = hmi_map.data
            else:
                frame_dt = fits_dt.get(fits_path) or anchor_dt
                delta_days = (anchor_dt - frame_dt).total_seconds() / 86400.0
                # Backward frames should shift eastward relative to anchor.
                lon_frame = lon - SOLAR_ROTATION_DEG_PER_DAY * delta_days
                x, y, data = _approx_pixel_from_latlon(fits_path, lat_deg=lat, lon_deg=lon_frame)

            ny, nx = data.shape
            if not (half_size <= x <= nx - half_size and half_size <= y <= ny - half_size):
                continue
            crop = data[y - half_size : y + half_size, x - half_size : x + half_size].copy()
            crop = np.flipud(crop)
            out_png = os.path.join(out_ar_dir, f"frame_{i:03d}.png")
            imageio.imwrite(out_png, _hmi_norm(crop))
            pngs.append(out_png)
        except Exception as ex:
            logger.warning("crop frame failed fits=%s err=%s", fits_path, ex)
            continue

    if len(pngs) != n_frames:
        raise RuntimeError(f"cropped {len(pngs)}/{n_frames} frames for NOAA {region_row.get('NOAA Number')}")
    return pngs


def _approx_pixel_from_latlon(fits_path: str, *, lat_deg: float, lon_deg: float) -> Tuple[int, int, np.ndarray]:
    from astropy.io import fits

    data = fits.getdata(fits_path, memmap=True)
    if data is None:
        raise RuntimeError("empty fits data")
    arr = np.asarray(data)
    while arr.ndim > 2:
        arr = arr[0]
    if arr.ndim != 2:
        raise RuntimeError(f"unsupported fits data shape: {arr.shape}")

    ny, nx = arr.shape
    # NOAA location projected to approximate disk coordinates.
    lat_r = np.deg2rad(lat_deg)
    lon_r = np.deg2rad(lon_deg)
    x_norm = float(np.cos(lat_r) * np.sin(lon_r))
    y_norm = float(np.sin(lat_r))
    radius = 0.46 * float(min(nx, ny))
    cx = (nx - 1) / 2.0
    cy = (ny - 1) / 2.0
    px = int(round(cx + radius * x_norm))
    py = int(round(cy - radius * y_norm))
    return px, py, arr


def build_region_query(region_row: Dict[str, Any], n_frames: int) -> str:
    noaa = str(region_row.get("NOAA Number", "N/A"))
    pos = str(region_row.get("Position", "N/A"))
    hale = str(region_row.get("Hale Class", "N/A"))
    mcintosh = str(region_row.get("McIntosh Class", "N/A"))
    return (
        f"Region NOAA {noaa} at {pos}, Hale={hale}, McIntosh={mcintosh}. "
        f"You are given {n_frames} sequential magnetograms. "
        "Judge if this region is entering flare-prone state in next 24 hours. "
        "Output exactly one token: 1 means flare_mode recommendation, 0 means routine_mode."
    )


def build_hourly_region_samples(
    runtime_data_dir: str,
    *,
    report_date: str,
    max_regions: int,
    n_frames: int,
    lookback_image_count: int,
    max_scan_days: int,
    crop_size: int,
) -> Tuple[List[RegionSample], Dict[str, Any]]:
    anchor = datetime.now(timezone.utc)
    run_hour = anchor.strftime("%H")
    base_dir = os.path.join(runtime_data_dir, report_date, run_hour)
    source_dump_dir = os.path.join(base_dir, "sources")
    source = fetch_realtime_sources(
        dump_dir=source_dump_dir,
        now_utc=anchor,
    )
    regions = filter_regions_by_latlon(
        source.get("active_regions", []),
        abs_lat_max=60.0,
        abs_lon_max=60.0,
        max_regions=max_regions,
    )
    filtered_region_ids = [str(r.get("NOAA Number")) for r in regions]
    if not regions:
        summary = {
            "report_utc_date": report_date,
            "run_hour_utc": run_hour,
            "regions_total": len(source.get("active_regions", [])),
            "regions_filtered": 0,
            "filtered_region_ids": [],
            "max_regions_limit": max_regions,
            "samples_ready": 0,
            "errors": [],
            "base_dir": base_dir,
            "note": "no regions within lat/lon threshold, skip HMI download",
            "source_meta": source.get("source_meta", {}),
            "source_dump_dir": source_dump_dir,
        }
        _write_json(os.path.join(source_dump_dir, "hourly_summary.json"), summary)
        return [], summary

    full_disk_dir = os.path.join(base_dir, "full_disk")
    fits_paths = download_latest_hmi_series(
        report_date,
        full_disk_dir,
        n_frames=n_frames,
        end_time_utc=anchor,
        lookback_image_count=lookback_image_count,
        max_scan_days=max_scan_days,
    )

    samples: List[RegionSample] = []
    errors: List[str] = []
    for row in regions:
        noaa = str(row.get("NOAA Number"))
        ar_dir = os.path.join(base_dir, "ar", noaa)
        try:
            pngs = crop_region_sequence(row, fits_paths, ar_dir, n_frames=n_frames, crop_size=crop_size)
        except Exception as ex:
            errors.append(f"NOAA {noaa}: {ex}")
            continue
        physics_query = ""
        physics_frames: List[Tuple[float, float]] = []
        try:
            physics_frames = compute_sequence_physics(pngs)
            physics_query = build_physics_query(physics_frames)
        except Exception as ex:
            logger.warning("compute physics failed NOAA %s: %s", noaa, ex)
            physics_query = build_region_query(row, n_frames)
        samples.append(
            RegionSample(
                sample_id=f"{report_date}-{run_hour}-NOAA{noaa}",
                region_id=noaa,
                query=physics_query,
                images=pngs,
                metadata={
                    "region_id": noaa,
                    "report_utc_date": report_date,
                    "run_hour_utc": run_hour,
                    "position": row.get("Position"),
                    "hale_class": row.get("Hale Class"),
                    "mcintosh_class": row.get("McIntosh Class"),
                    "lat_deg": row.get("lat_deg"),
                    "lon_deg": row.get("lon_deg"),
                    "physics_frames_count": len(physics_frames),
                    "physics_preview": physics_frames[:3],
                },
            )
        )

    summary = {
        "report_utc_date": report_date,
        "run_hour_utc": run_hour,
        "regions_total": len(source.get("active_regions", [])),
        "regions_filtered": len(regions),
        "filtered_region_ids": filtered_region_ids,
        "max_regions_limit": max_regions,
        "samples_ready": len(samples),
        "sample_region_ids": [s.region_id for s in samples],
        "errors": errors,
        "base_dir": base_dir,
        "source_meta": source.get("source_meta", {}),
        "source_dump_dir": source_dump_dir,
    }
    _write_json(os.path.join(source_dump_dir, "hourly_summary.json"), summary)
    return samples, summary
