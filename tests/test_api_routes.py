import os, time, threading, statistics
import pytest
import psycopg2
from fastapi import FastAPI
from fastapi.testclient import TestClient
from conftest import needs_db

import api_routes

app = FastAPI()
app.include_router(api_routes.router)
api_routes.init_router_globals(threading.Lock())
client = TestClient(app)
TEST_NAME = "__pytest_api__"


def sql(q, args=()):
    conn = psycopg2.connect(user="postgres", password="postgres", host="localhost", port="5432", database="conveyor_db")
    conn.autocommit = True
    cur = conn.cursor()
    cur.execute(q, args)
    res = cur.fetchall() if cur.description else None
    conn.close()
    return res


@pytest.fixture
def test_fruit():
    sql("DELETE FROM sorting_logs WHERE fruit_type_id IN (SELECT id FROM fruit_types WHERE name LIKE '__pytest_api%%')")
    sql("DELETE FROM fruit_types WHERE name LIKE '__pytest_api%%'")
    fid = sql("INSERT INTO fruit_types (name, description, detection_model, classification_model) "
              "VALUES (%s, '', 'd.pt', 'c.pt') RETURNING id", (TEST_NAME,))[0][0]
    yield fid
    sql("DELETE FROM sorting_logs WHERE fruit_type_id=%s", (fid,))
    sql("DELETE FROM fruit_types WHERE id=%s", (fid,))

def test_a01_status():
    api_routes.current_status = "rotten"
    r = client.get("/api/status")
    assert r.status_code == 200 and r.json() == {"status": "rotten"}
    api_routes.current_status = "none"


def test_a02_control_stop_start():
    r = client.post("/api/control/stop")
    assert r.json() == {"status": "stopped"} and api_routes.system_active is False
    assert api_routes.current_status == "none"
    r = client.post("/api/control/start")
    assert r.json() == {"status": "started"} and api_routes.system_active is True


def test_a03_control_unknown_command():
    r = client.post("/api/control/explode")
    assert "error" in r.json() and api_routes.system_active is True


def test_a04_set_active_fruit():
    r = client.post("/api/fruits/active", json={"fruit_id": 2})
    assert r.json() == {"status": "success", "active_fruit_id": 2} and api_routes.active_fruit_id == 2
    client.post("/api/fruits/active", json={"fruit_id": 1})


def test_a05_video_stream_generator_returns_selected_camera():
    api_routes.current_frame_1, api_routes.current_frame_2 = b"CAM1JPEG", b"CAM2JPEG"
    c1 = next(api_routes.generate_video_stream(1))
    c2 = next(api_routes.generate_video_stream(2))
    assert c1.startswith(b"--frame") and b"image/jpeg" in c1 and b"CAM1JPEG" in c1
    assert b"CAM2JPEG" in c2


def test_a06_upload_missing_file_rejected_422(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    r = client.post("/api/fruits/upload", data={"name": "x"},
                    files={"detector_file": ("d.pt", b"123")})
    assert r.status_code == 422


@needs_db
def test_a07_fruit_list(test_fruit):
    r = client.get("/api/fruits")
    assert r.status_code == 200
    names = [f["name"] for f in r.json()]
    assert TEST_NAME in names
    assert {"id", "name", "description", "detection_model", "classification_model"} <= set(r.json()[0])


@needs_db
def test_a08_upload_and_delete_fruit(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    sql("DELETE FROM fruit_types WHERE name='__pytest_api_upload__'")
    r = client.post("/api/fruits/upload", data={"name": "__pytest_api_upload__", "description": "t"},
                    files={"detector_file": ("pytest_det.pt", b"DET"), "classifier_file": ("pytest_cls.pt", b"CLS")})
    assert r.status_code == 200 and r.json()["status"] == "success"
    fid = r.json()["id"]
    assert (tmp_path / "pytest_det.pt").read_bytes() == b"DET"
    assert sql("SELECT detection_model, classification_model FROM fruit_types WHERE id=%s", (fid,)) == [("pytest_det.pt", "pytest_cls.pt")]
    sql("INSERT INTO sorting_logs (fruit_type_id, quality_status_id, confidence_score) VALUES (%s, 1, 0.9)", (fid,))
    r = client.delete(f"/api/fruits/delete/{fid}")
    assert r.json() == {"status": "success"}
    assert sql("SELECT count(*) FROM fruit_types WHERE id=%s", (fid,))[0][0] == 0
    assert sql("SELECT count(*) FROM sorting_logs WHERE fruit_type_id=%s", (fid,))[0][0] == 0
    assert not (tmp_path / "pytest_det.pt").exists() and not (tmp_path / "pytest_cls.pt").exists()


@needs_db
def test_a09_duplicate_name_rejected_without_db_changes(tmp_path, monkeypatch, test_fruit):
    monkeypatch.chdir(tmp_path)
    before = sql("SELECT count(*) FROM fruit_types")[0][0]
    r = client.post("/api/fruits/upload", data={"name": TEST_NAME},
                    files={"detector_file": ("a.pt", b"1"), "classifier_file": ("b.pt", b"2")})
    assert r.status_code >= 400
    assert sql("SELECT count(*) FROM fruit_types")[0][0] == before


@needs_db
def test_a10_stats_periods(test_fruit):
    fid = test_fruit
    for st in (1, 1, 1, 2, 2):
        sql("INSERT INTO sorting_logs (fruit_type_id, quality_status_id, confidence_score) VALUES (%s, %s, 0.9)", (fid, st))
    sql("INSERT INTO sorting_logs (fruit_type_id, quality_status_id, confidence_score, detected_at) "
        "VALUES (%s, 1, 0.9, NOW() - INTERVAL '3 days')", (fid,))
    def s(p): return {k: int(v) for k, v in client.get(f"/api/stats/today?period={p}&fruit_id={fid}").json().items()}
    assert s("hour") == {"total": 5, "fresh": 3, "rotten": 2}
    assert s("day") == {"total": 5, "fresh": 3, "rotten": 2}
    assert s("week") == {"total": 6, "fresh": 4, "rotten": 2}


@needs_db
def test_a11_history_grouping(test_fruit):
    fid = test_fruit
    for st in (1, 2):
        sql("INSERT INTO sorting_logs (fruit_type_id, quality_status_id) VALUES (%s, %s)", (fid, st))
    sql("INSERT INTO sorting_logs (fruit_type_id, quality_status_id, detected_at) VALUES (%s, 1, NOW() - INTERVAL '2 days')", (fid,))
    day = client.get(f"/api/stats/history?period=day&fruit_id={fid}").json()
    week = client.get(f"/api/stats/history?period=week&fruit_id={fid}").json()
    assert sum(int(x["total"]) for x in day) == 2
    assert len(week) == 2 and sum(int(x["total"]) for x in week) == 3
    assert all(set(x) == {"label", "fresh", "rotten", "total"} for x in week)


@needs_db
def test_a12_empty_period_returns_zeros(test_fruit):
    r = client.get(f"/api/stats/today?period=hour&fruit_id={test_fruit}").json()
    assert {k: int(v) for k, v in r.items()} == {"total": 0, "fresh": 0, "rotten": 0}
    assert client.get(f"/api/stats/history?period=hour&fruit_id={test_fruit}").json() == []


@needs_db
@pytest.mark.xfail(reason="Відома розбіжність: для неіснуючого id повертається 500 замість 404", strict=False)
def test_a13_delete_nonexistent_returns_404():
    assert client.delete("/api/fruits/delete/99999999").status_code == 404


@pytest.mark.xfail(reason="Відома розбіжність з UC-03: сервер не перевіряє формат файлів моделей", strict=False)
def test_a14_upload_non_pt_rejected(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    r = client.post("/api/fruits/upload", data={"name": "__pytest_api_bad__"},
                    files={"detector_file": ("x.txt", b"not a model"), "classifier_file": ("y.txt", b"no")})
    try:
        assert r.status_code in (400, 422)
    finally:
        sql("DELETE FROM fruit_types WHERE name='__pytest_api_bad__'") if r.status_code == 200 else None


@needs_db
def test_a15_response_time_nfr02(metrics, test_fruit):
    fid = test_fruit
    for st in (1, 2, 1):
        sql("INSERT INTO sorting_logs (fruit_type_id, quality_status_id, confidence_score) VALUES (%s, %s, 0.9)", (fid, st))
    endpoints = {
        "GET /api/stats/today (day)": lambda: client.get(f"/api/stats/today?period=day&fruit_id={fid}"),
        "GET /api/stats/today (week)": lambda: client.get(f"/api/stats/today?period=week&fruit_id={fid}"),
        "GET /api/stats/history (hour)": lambda: client.get(f"/api/stats/history?period=hour&fruit_id={fid}"),
        "GET /api/stats/history (day)": lambda: client.get(f"/api/stats/history?period=day&fruit_id={fid}"),
        "GET /api/stats/history (week)": lambda: client.get(f"/api/stats/history?period=week&fruit_id={fid}"),
        "GET /api/fruits": lambda: client.get("/api/fruits"),
        "GET /api/status": lambda: client.get("/api/status"),
        "POST /api/fruits/active": lambda: client.post("/api/fruits/active", json={"fruit_id": 1}),
    }
    res = {}
    for name, call in endpoints.items():
        t = []
        for _ in range(50):
            t0 = time.perf_counter(); r = call(); t.append((time.perf_counter() - t0) * 1000)
            assert r.status_code == 200
        res[name] = {"mean_ms": round(statistics.mean(t), 2), "max_ms": round(max(t), 2),
                     "p95_ms": round(sorted(t)[int(0.95 * len(t)) - 1], 2), "n": len(t)}
    res["_log_rows_in_db"] = sql("SELECT count(*) FROM sorting_logs")[0][0]
    metrics["api_response_time"] = res
    assert all(v["max_ms"] < 500 for k, v in res.items() if not k.startswith("_"))
