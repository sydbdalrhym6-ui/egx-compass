import csv
import json
import os
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
CSV_PATH = DATA_DIR / "latest_egx.csv"
META_PATH = DATA_DIR / "meta.json"


def load_csv_rows(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def fetch_extra_csv(url: str) -> list[dict]:
    req = urllib.request.Request(url, headers={"User-Agent": "BawsalaEGX/6.1"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        text = resp.read().decode("utf-8-sig")
    return list(csv.DictReader(text.splitlines()))


def load_meta_safe(path: Path) -> dict:
    if not path.exists():
        return {}
    raw = path.read_text(encoding="utf-8-sig").strip()
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else {}
    except json.JSONDecodeError:
        decoder = json.JSONDecoder()
        try:
            obj, _ = decoder.raw_decode(raw)
            if isinstance(obj, dict):
                print("Warning: meta.json had extra data; repaired to first valid JSON object.")
                return obj
        except json.JSONDecodeError:
            pass
        print("Warning: meta.json was invalid JSON; resetting to empty object.")
        return {}


def main() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    api_key = os.environ.get("DATACEDAR_API_KEY", "").strip()
    extra_url = os.environ.get("EGX_EXTRA_CSV_URL", "").strip()

    rows = load_csv_rows(CSV_PATH)
    source_used = "EGX_latest_seed"

    if extra_url:
        fetched = fetch_extra_csv(extra_url)
        if fetched:
            rows = fetched
            source_used = "EGX_extra_csv"
            with CSV_PATH.open("w", encoding="utf-8", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
                writer.writeheader()
                writer.writerows(rows)

    meta = load_meta_safe(META_PATH)

    meta["generated_at"] = datetime.now(timezone.utc).isoformat()
    meta["symbols_count"] = len(rows) if rows else meta.get("symbols_count", 0)
    meta["source_used"] = source_used
    meta["datacedar_configured"] = bool(api_key)
    meta["ready_after_18_cairo"] = True

    META_PATH.write_text(
        json.dumps(meta, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Updated meta.json | rows={len(rows)} | datacedar_configured={bool(api_key)}")


if __name__ == "__main__":
    main()
