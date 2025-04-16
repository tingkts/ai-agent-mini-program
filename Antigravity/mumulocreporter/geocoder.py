import json
import re
import urllib.parse
import urllib.request
from typing import Optional

_CJK_RE = re.compile(r"[\u4e00-\u9fff]")


def has_chinese(text: Optional[str]) -> bool:
    """Return True if text contains at least 2 CJK characters."""
    if not text:
        return False
    return len(_CJK_RE.findall(text)) >= 2


def format_zh_tw_address(addr: dict, fallback_display: str = "") -> Optional[str]:
    """Format OpenStreetMap Nominatim address dict into natural Taiwanese Chinese order."""
    if not isinstance(addr, dict):
        return fallback_display or None

    parts: list[str] = []

    postcode = (addr.get("postcode") or "").strip()
    city = (addr.get("city") or addr.get("county") or "").strip()
    district = (
        addr.get("suburb")
        or addr.get("city_district")
        or addr.get("town")
        or addr.get("district")
        or ""
    ).strip()
    village = (addr.get("village") or addr.get("neighbourhood") or "").strip()
    road = (addr.get("road") or addr.get("pedestrian") or addr.get("footway") or "").strip()
    house_number = (addr.get("house_number") or "").strip()
    poi = (
        addr.get("amenity")
        or addr.get("building")
        or addr.get("shop")
        or addr.get("tourism")
        or ""
    ).strip()

    for item in (city, district, village, road):
        if item and item not in parts:
            parts.append(item)

    if house_number:
        if house_number.isdigit() or re.fullmatch(r"\d+(?:-\d+)?", house_number):
            parts.append(f"{house_number}號")
        else:
            parts.append(house_number)

    if poi and poi not in parts:
        parts.append(f"（{poi}）")

    if parts:
        joined = "".join(parts)
        return f"{postcode} {joined}" if postcode else joined

    if fallback_display:
        # Reverse comma-separated Nominatim display_name as last resort
        segs = [s.strip() for s in fallback_display.split(",") if s.strip()]
        segs = [s for s in segs if s not in ("台灣", "臺灣", "Taiwan")]
        if segs:
            return "".join(reversed(segs))

    return None


def reverse_geocode_zh_tw(
    lat: float, lng: float, timeout: float = 6.0
) -> Optional[str]:
    """Reverse geocode (lat, lng) into a Traditional Chinese address via OpenStreetMap Nominatim."""
    params = urllib.parse.urlencode(
        {
            "format": "jsonv2",
            "lat": f"{lat:.7f}",
            "lon": f"{lng:.7f}",
            "zoom": "18",
            "addressdetails": "1",
            "accept-language": "zh-TW,zh;q=0.9",
        }
    )
    url = f"https://nominatim.openstreetmap.org/reverse?{params}"
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "mumuloctracker/1.0 (local personal tracker)",
            "Accept-Language": "zh-TW,zh;q=0.9",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except Exception:
        return None

    return format_zh_tw_address(
        data.get("address") or {}, fallback_display=data.get("display_name") or ""
    )


def ensure_chinese_address(
    lat: float, lng: float, current_address: Optional[str]
) -> Optional[str]:
    """Return current_address if it already has Chinese; otherwise reverse-geocode into zh-TW."""
    if has_chinese(current_address):
        return current_address
    zh_addr = reverse_geocode_zh_tw(lat, lng)
    if zh_addr and has_chinese(zh_addr):
        return zh_addr
    return current_address
