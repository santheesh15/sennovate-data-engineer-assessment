
import json
import logging
import math
import re
import sqlite3
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any

import requests


API_BASE_URL = "http://127.0.0.1:8000/api/v1/assets"
DB_PATH = "assets.db"

REQUEST_TIMEOUT = 10
MAX_RETRIES = 5
MAX_PAGES = 1000

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger(__name__)


# Keys are normalized before checking.
SENSITIVE_KEYS = {
    "apikey",
    "secret",
    "secretkey",
    "secrettoken",
    "accesstoken",
    "refreshtoken",
    "password",
    "passwd",
    "authorization",
    "clientsecret",
    "privatekey",
}

EMAIL_PATTERN = re.compile(
    r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"
)

SECRET_PATTERN = re.compile(
    r"sk-live-[A-Za-z0-9_-]+|tok_secret_[A-Za-z0-9_-]+",
    re.IGNORECASE,
)


def normalize_key(key: str) -> str:
    """Normalize keys for sensitive-field detection."""
    return re.sub(r"[^a-z0-9]", "", key.lower())


def sanitize_value(value: Any) -> Any:
    """
    Recursively sanitize dictionaries and lists.
    Also handles JSON serialized inside strings.
    """
    if isinstance(value, dict):
        sanitized = {}

        for key, item in value.items():
            if normalize_key(str(key)) in SENSITIVE_KEYS:
                continue

            sanitized[key] = sanitize_value(item)

        return sanitized

    if isinstance(value, list):
        return [sanitize_value(item) for item in value]

    if isinstance(value, str):
        stripped = value.strip()

        # Inspect JSON stored as a string.
        if stripped.startswith(("{", "[")):
            try:
                parsed = json.loads(stripped)
                return sanitize_value(parsed)
            except (json.JSONDecodeError, ValueError):
                pass

        value = EMAIL_PATTERN.sub(
            "[REDACTED_EMAIL]", value
        )
        value = SECRET_PATTERN.sub(
            "[REDACTED_SECRET]", value
        )

        return value

    return value


def clean_required_string(value: Any, field: str) -> str:
    """Validate a required string field."""
    if value is None:
        raise ValueError(f"Missing required field: {field}")

    cleaned = str(value).strip()

    if not cleaned:
        raise ValueError(f"Empty required field: {field}")

    return cleaned


def parse_risk_score(value: Any) -> int | None:
    """Convert valid risk scores into integers."""
    if value is None or isinstance(value, bool):
        return None

    try:
        number = float(value)
    except (TypeError, ValueError):
        return None

    if not math.isfinite(number) or not number.is_integer():
        return None

    score = int(number)

    if not 0 <= score <= 100:
        return None

    return score


def get_retry_delay(response: requests.Response, attempt: int) -> float:
    """Respect Retry-After or use exponential backoff."""
    retry_after = response.headers.get("Retry-After")

    if retry_after:
        try:
            return max(0.0, float(retry_after))
        except ValueError:
            try:
                retry_date = parsedate_to_datetime(retry_after)

                if retry_date.tzinfo is None:
                    retry_date = retry_date.replace(
                        tzinfo=timezone.utc
                    )

                delay = (
                    retry_date -
                    datetime.now(timezone.utc)
                ).total_seconds()

                return max(0.0, delay)

            except (TypeError, ValueError, OverflowError):
                pass

    return min(2 ** attempt, 30)


def init_db(db_path: str = DB_PATH) -> sqlite3.Connection:
    """Initialize SQLite tables and migrate the original asset schema."""
    conn = sqlite3.connect(db_path)

    try:
        with conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS asset_owners (
                    owner_id TEXT PRIMARY KEY,
                    owner_name TEXT NOT NULL,
                    department TEXT NOT NULL
                )
            """)

            conn.executemany("""
                INSERT OR IGNORE INTO asset_owners
                (owner_id, owner_name, department)
                VALUES (?, ?, ?)
            """, [
                ("own-1", "Alice Sharma", "Security"),
                ("own-2", "Bob Verma", "Data Platform"),
                ("own-3", "Charlie Rao", "AI Engineering"),
            ])

            table_exists = conn.execute("""
                SELECT name
                FROM sqlite_master
                WHERE type = 'table'
                AND name = 'cloud_assets'
            """).fetchone()

            if not table_exists:
                create_asset_table(conn)

            else:
                columns = conn.execute(
                    "PRAGMA table_info(cloud_assets)"
                ).fetchall()

                asset_id = next(
                    (column for column in columns
                     if column[1] == "asset_id"),
                    None,
                )

                has_primary_key = (
                    asset_id is not None and asset_id[5] == 1
                )

                if not has_primary_key:
                    # Migrate the original assessment table.
                    conn.execute("""
                        ALTER TABLE cloud_assets
                        RENAME TO cloud_assets_legacy
                    """)

                    create_asset_table(conn)

                    conn.execute("""
                        INSERT OR REPLACE INTO cloud_assets (
                            asset_id, name, tenant_id, owner_id,
                            provider, risk_score, region, raw_metadata
                        )
                        SELECT
                            asset_id, name, tenant_id, owner_id,
                            provider, risk_score, region, raw_metadata
                        FROM cloud_assets_legacy
                        WHERE asset_id IS NOT NULL
                    """)

                    conn.execute(
                        "DROP TABLE cloud_assets_legacy"
                    )

        return conn

    except Exception:
        conn.close()
        raise


def create_asset_table(conn: sqlite3.Connection) -> None:
    """Create the asset table with a unique asset identifier."""
    conn.execute("""
        CREATE TABLE IF NOT EXISTS cloud_assets (
            asset_id TEXT PRIMARY KEY,
            name TEXT,
            tenant_id TEXT,
            owner_id TEXT,
            provider TEXT,
            risk_score INTEGER,
            region TEXT,
            raw_metadata TEXT
        )
    """)


def fetch_all_assets(
    base_url: str = API_BASE_URL,
) -> list[dict]:
    """
    Fetch all API pages.

    Handles pagination, rate limiting, temporary server errors,
    connection errors, and request timeouts.
    """
    all_records = []
    page = 1
    visited_pages = set()

    while page is not None:
        if page in visited_pages:
            raise RuntimeError(
                f"Pagination loop detected at page {page}"
            )

        if len(visited_pages) >= MAX_PAGES:
            raise RuntimeError("Maximum page limit exceeded")

        visited_pages.add(page)

        response = None

        for attempt in range(MAX_RETRIES):
            try:
                response = requests.get(
                    base_url,
                    params={"page": page},
                    timeout=REQUEST_TIMEOUT,
                )

                if response.status_code == 429:
                    if attempt == MAX_RETRIES - 1:
                        response.raise_for_status()

                    delay = get_retry_delay(response, attempt)
                    logger.warning(
                        "Rate limited on page %s. Retrying in %s seconds.",
                        page,
                        delay,
                    )
                    time.sleep(delay)
                    continue

                if response.status_code in (
                    500, 502, 503, 504
                ):
                    if attempt == MAX_RETRIES - 1:
                        response.raise_for_status()

                    delay = min(2 ** attempt, 30)
                    logger.warning(
                        "Server error on page %s. Retrying in %s seconds.",
                        page,
                        delay,
                    )
                    time.sleep(delay)
                    continue

                response.raise_for_status()
                break

            except (requests.Timeout, requests.ConnectionError):
                if attempt == MAX_RETRIES - 1:
                    raise

                delay = min(2 ** attempt, 30)
                logger.warning(
                    "Connection error on page %s. Retrying in %s seconds.",
                    page,
                    delay,
                )
                time.sleep(delay)

        if response is None:
            raise RuntimeError("API request failed")

        try:
            payload = response.json()
        except ValueError as exc:
            raise ValueError(
                f"Invalid JSON response on page {page}"
            ) from exc

        if not isinstance(payload, dict):
            raise ValueError(
                f"Unexpected response format on page {page}"
            )

        data = payload.get("data", [])

        if not isinstance(data, list):
            raise ValueError(
                f"Expected a list of records on page {page}"
            )

        all_records.extend(data)

        next_page = payload.get("next_page")
        total_pages = payload.get("total_pages")
        has_more = payload.get("has_more")

        if next_page is not None:
            page = next_page

        elif total_pages is not None:
            total_pages = int(total_pages)
            page = page + 1 if page < total_pages else None

        elif has_more is not None:
            page = page + 1 if has_more else None

        elif data:
            # Continue until the API returns an empty page.
            page += 1

        else:
            page = None

    logger.info("Fetched %s raw records", len(all_records))
    return all_records


def clean_record(raw: dict) -> dict:
    """Validate, normalize, and sanitize an asset record."""
    if not isinstance(raw, dict):
        raise ValueError("Asset record must be a dictionary")

    safe_raw = sanitize_value(raw)

    asset_id = clean_required_string(
        safe_raw.get("asset_id"), "asset_id"
    )

    name = clean_required_string(
        safe_raw.get("name"), "name"
    )

    tenant_id = clean_required_string(
        safe_raw.get("tenant_id"), "tenant_id"
    ).lower()

    owner_id = clean_required_string(
        safe_raw.get("owner_id"), "owner_id"
    )

    provider = clean_required_string(
        safe_raw.get("provider"), "provider"
    )

    risk_score = parse_risk_score(
        safe_raw.get("risk_score")
    )

    metadata = safe_raw.get("metadata")

    if isinstance(metadata, str):
        try:
            metadata = json.loads(metadata)
        except (json.JSONDecodeError, ValueError):
            metadata = {}

    if not isinstance(metadata, dict):
        metadata = {}

    metadata = sanitize_value(metadata)

    region = metadata.get("region")

    if region is not None:
        region = str(region).strip()

    return {
        "asset_id": asset_id,
        "name": name,
        "tenant_id": tenant_id,
        "owner_id": owner_id,
        "provider": provider,
        "risk_score": risk_score,
        "region": region,
        "raw_metadata": json.dumps(
            metadata,
            ensure_ascii=False,
            sort_keys=True,
        ),
    }


def save_assets(
    conn: sqlite3.Connection,
    records: list[dict],
) -> None:
    """Insert or update assets using parameterized SQL."""
    query = """
        INSERT INTO cloud_assets (
            asset_id, name, tenant_id, owner_id,
            provider, risk_score, region, raw_metadata
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(asset_id) DO UPDATE SET
            name = excluded.name,
            tenant_id = excluded.tenant_id,
            owner_id = excluded.owner_id,
            provider = excluded.provider,
            risk_score = excluded.risk_score,
            region = excluded.region,
            raw_metadata = excluded.raw_metadata
    """

    values = [
        (
            record["asset_id"],
            record["name"],
            record["tenant_id"],
            record["owner_id"],
            record["provider"],
            record["risk_score"],
            record["region"],
            record["raw_metadata"],
        )
        for record in records
    ]

    # The context manager commits on success and rolls back on error.
    with conn:
        conn.executemany(query, values)

    logger.info("Saved or updated %s records", len(records))


def get_tenant_risk_summary(
    conn: sqlite3.Connection,
) -> list[tuple]:
    """Return tenant-level risk summaries grouped by department."""
    query = """
        SELECT
            a.tenant_id,
            o.department,
            COUNT(a.asset_id),
            ROUND(AVG(a.risk_score), 2)
        FROM cloud_assets AS a
        JOIN asset_owners AS o
            ON a.owner_id = o.owner_id
        GROUP BY a.tenant_id, o.department
        ORDER BY a.tenant_id, o.department
    """

    return conn.execute(query).fetchall()


def run_pipeline(
    db_path: str = DB_PATH,
    base_url: str = API_BASE_URL,
) -> None:
    """Execute the complete asset ingestion pipeline."""
    conn = init_db(db_path)

    try:
        raw_records = fetch_all_assets(base_url)

        cleaned_records = [
            clean_record(record)
            for record in raw_records
        ]

        save_assets(conn, cleaned_records)

        unique_count = conn.execute(
            "SELECT COUNT(*) FROM cloud_assets"
        ).fetchone()[0]

        logger.info("Fetched records: %s", len(raw_records))
        logger.info("Cleaned records: %s", len(cleaned_records))
        logger.info("Unique assets in database: %s", unique_count)

        logger.info("Tenant risk summary:")

        for row in get_tenant_risk_summary(conn):
            logger.info("%s", row)

        logger.info("Pipeline completed successfully.")

    finally:
        conn.close()


if __name__ == "__main__":
    run_pipeline()
