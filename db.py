import os
import threading
from dotenv import load_dotenv
from databricks import sql
from databricks.sdk.core import Config

load_dotenv()

CATALOG = os.getenv("CATALOG")
SCHEMA = os.getenv("SCHEMA")

_cfg = Config()
_conn = None
_lock = threading.Lock()


def _http_path() -> str:
    path = os.getenv("DATABRICKS_HTTP_PATH")
    if path:
        return path
    return f"/sql/1.0/warehouses/{os.getenv('WAREHOUSE_ID')}"


def _get_conn():
    global _conn
    if _conn is None:
        _conn = sql.connect(
            server_hostname=_cfg.host.replace("https://", ""),
            http_path=_http_path(),
            credentials_provider=lambda: _cfg.authenticate,
        )
    return _conn


def run_query(query: str, params: list | None = None) -> list[dict]:
    global _conn
    is_select = query.lstrip().upper().startswith("SELECT")
    attempts = 2 if is_select else 1

    with _lock:
        for attempt in range(attempts):
            try:
                with _get_conn().cursor() as cursor:
                    cursor.execute(query, params)
                    if cursor.description is None:
                        return []
                    cols = [c[0] for c in cursor.description]
                    return [dict(zip(cols, row)) for row in cursor.fetchall()]
            except Exception:
                _conn = None
                if attempt == attempts - 1:
                    raise