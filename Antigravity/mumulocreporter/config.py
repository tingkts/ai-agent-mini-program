import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "locations.db"
BROWSER_PROFILE_DIR = BASE_DIR / "browser_profile"
WEB_DIR = BASE_DIR / "web"


def _load_dotenv(env_path: Path) -> None:
    """Load simple KEY=VALUE pairs from a local .env file without overwriting existing env vars."""
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        if key and key not in os.environ:
            os.environ[key] = value


_load_dotenv(BASE_DIR / ".env")

TARGET_URL = os.environ.get("TARGET_URL", "")
TARGET_NAME = os.environ.get("TARGET_NAME", "Target")
TARGET_GAIA_ID = os.environ.get("TARGET_GAIA_ID", "")

DISTANCE_THRESHOLD_METERS = float(os.environ.get("DISTANCE_THRESHOLD_METERS", "100.0"))
DEFAULT_POLL_INTERVAL_SECONDS = int(
    os.environ.get("DEFAULT_POLL_INTERVAL_SECONDS", "180")
)
DEFAULT_VIEWER_HOST = os.environ.get("DEFAULT_VIEWER_HOST", "127.0.0.1")
DEFAULT_VIEWER_PORT = int(os.environ.get("DEFAULT_VIEWER_PORT", "8765"))
