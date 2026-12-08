import os, sys, json, types, time
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
RESULTS_DIR = os.path.join(ROOT, "test_results")

for mod, attr in (("ultralytics", "YOLO"), ("coppeliasim_zmqremoteapi_client", "RemoteAPIClient")):
    try:
        __import__(mod)
    except ImportError:
        m = types.ModuleType(mod)
        setattr(m, attr, lambda *a, **k: None)
        m.__stub__ = True
        sys.modules[mod] = m

_METRICS = {}

@pytest.fixture(scope="session")
def metrics():
    return _METRICS

def pytest_sessionfinish(session, exitstatus):
    os.makedirs(RESULTS_DIR, exist_ok=True)
    with open(os.path.join(RESULTS_DIR, "metrics.json"), "w", encoding="utf-8") as f:
        json.dump(_METRICS, f, ensure_ascii=False, indent=2)


def db_available():
    try:
        import psycopg2
        c = psycopg2.connect(user="postgres", password="postgres", host="localhost",
                             port="5432", database="conveyor_db", connect_timeout=3)
        c.close()
        return True
    except Exception:
        return False

needs_db = pytest.mark.skipif(not db_available(), reason="немає підключення до PostgreSQL conveyor_db")
