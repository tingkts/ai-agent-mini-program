import json
import re
from typing import Any, Optional

from config import TARGET_GAIA_ID, TARGET_NAME
from db import LocationSample

_URL_COORDS_RE = re.compile(r"/@(-?\d+(?:\.\d+)?),(-?\d+(?:\.\d+)?),")


def strip_xssi_prefix(raw_text: str) -> str:
    """Remove Google's )]}' XSSI protection prefix from RPC responses."""
    text = raw_text.lstrip()
    if text.startswith(")]}'"):
        newline_idx = text.find("\n")
        if newline_idx != -1:
            return text[newline_idx + 1 :]
        return text[4:]
    return text


def _contains_target(identity_block: Any, target_name: str, target_gaia_id: str) -> bool:
    if not isinstance(identity_block, list):
        return False
    target_name_lower = target_name.strip().lower()
    for item in identity_block:
        if isinstance(item, str):
            if target_gaia_id and item == target_gaia_id:
                return True
            if target_name_lower and item.strip().lower() == target_name_lower:
                return True
    return False


def _extract_name(identity_block: Any, fallback_name: str) -> str:
    if isinstance(identity_block, list):
        # Standard Google locationsharing/read format puts full name at index 3
        if len(identity_block) > 3 and isinstance(identity_block[3], str) and identity_block[3].strip():
            return identity_block[3].strip()
        for item in identity_block:
            if isinstance(item, str) and item.strip() and not item.startswith("http") and not item.isdigit():
                return item.strip()
    return fallback_name


def _extract_sample_from_person_entry(
    entry: list,
    fallback_name: str,
) -> Optional[LocationSample]:
    """
    Parse a single person entry from Google Maps locationsharing/read payload.

    Expected layout:
      entry[0]: [gaia_id, avatar_url, ..., full_name]
      entry[1]: [..., [None, lng, lat], timestamp_ms, accuracy_m, address, ...]
      entry[13]: [charging_flag, battery_pct] (optional)
    """
    if not isinstance(entry, list) or len(entry) < 2:
        return None

    loc_block = entry[1]
    if not isinstance(loc_block, list) or len(loc_block) < 2:
        return None

    coords = loc_block[1]
    if (
        not isinstance(coords, list)
        or len(coords) < 3
        or not isinstance(coords[1], (int, float))
        or not isinstance(coords[2], (int, float))
    ):
        return None

    lng = float(coords[1])
    lat = float(coords[2])
    if not (-90.0 <= lat <= 90.0 and -180.0 <= lng <= 180.0):
        return None

    timestamp_ms = loc_block[2] if len(loc_block) > 2 and isinstance(loc_block[2], int) else None
    accuracy_m = (
        float(loc_block[3])
        if len(loc_block) > 3 and isinstance(loc_block[3], (int, float))
        else None
    )
    address = (
        loc_block[4].strip()
        if len(loc_block) > 4 and isinstance(loc_block[4], str) and loc_block[4].strip()
        else None
    )

    charging: Optional[bool] = None
    battery_pct: Optional[int] = None
    if len(entry) > 13 and isinstance(entry[13], list):
        if len(entry[13]) > 0 and isinstance(entry[13][0], (int, bool)):
            charging = bool(entry[13][0])
        if len(entry[13]) > 1 and isinstance(entry[13][1], int):
            battery_pct = entry[13][1]

    name = _extract_name(entry[0], fallback_name)
    return LocationSample(
        name=name,
        lat=lat,
        lng=lng,
        timestamp_ms=timestamp_ms,
        accuracy_m=accuracy_m,
        address=address,
        battery_pct=battery_pct,
        charging=charging,
        source="rpc",
    )


def _parse_payload_object(
    payload: Any,
    target_name: str = TARGET_NAME,
    target_gaia_id: str = TARGET_GAIA_ID,
) -> Optional[LocationSample]:
    if not isinstance(payload, list) or not payload:
        return None

    people_list = payload[0]
    if isinstance(people_list, list):
        for entry in people_list:
            if isinstance(entry, list) and entry and _contains_target(entry[0], target_name, target_gaia_id):
                sample = _extract_sample_from_person_entry(entry, target_name)
                if sample is not None:
                    return sample

    return None


def parse_batchexecute_rpc(
    raw_text: str,
    target_name: str = TARGET_NAME,
    target_gaia_id: str = TARGET_GAIA_ID,
) -> Optional[LocationSample]:
    """
    Parse Google Maps batchexecute (rpcids=Qt4aBe) response.

    Format:
      )]}'
      <length>
      [["wrb.fr","Qt4aBe","<json-encoded-inner-payload>",...]]
    """
    cleaned = strip_xssi_prefix(raw_text)
    for line in cleaned.splitlines():
        line = line.strip()
        if not line or not line.startswith("["):
            continue
        try:
            outer = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(outer, list):
            continue
        for item in outer:
            if (
                isinstance(item, list)
                and len(item) >= 3
                and item[0] == "wrb.fr"
                and isinstance(item[2], str)
            ):
                try:
                    inner_payload = json.loads(item[2])
                except json.JSONDecodeError:
                    continue
                sample = _parse_payload_object(
                    inner_payload,
                    target_name=target_name,
                    target_gaia_id=target_gaia_id,
                )
                if sample is not None:
                    return sample
    return None


def parse_locationsharing_rpc(
    raw_text: str,
    target_name: str = TARGET_NAME,
    target_gaia_id: str = TARGET_GAIA_ID,
) -> Optional[LocationSample]:
    """Parse Google Maps location sharing RPC response (batchexecute Qt4aBe or legacy locationsharing/read)."""
    # Try batchexecute envelope first (current Google Maps web format)
    sample = parse_batchexecute_rpc(
        raw_text, target_name=target_name, target_gaia_id=target_gaia_id
    )
    if sample is not None:
        return sample

    # Fallback to legacy locationsharing/read direct JSON array
    cleaned = strip_xssi_prefix(raw_text)
    try:
        payload = json.loads(cleaned)
    except json.JSONDecodeError:
        return None
    return _parse_payload_object(
        payload, target_name=target_name, target_gaia_id=target_gaia_id
    )


def parse_coords_from_url(url: str) -> Optional[tuple[float, float]]:
    """Extract (lat, lng) from a Google Maps URL containing /@lat,lng,zoom."""
    match = _URL_COORDS_RE.search(url)
    if not match:
        return None
    lat = float(match.group(1))
    lng = float(match.group(2))
    if -90.0 <= lat <= 90.0 and -180.0 <= lng <= 180.0:
        return lat, lng
    return None
