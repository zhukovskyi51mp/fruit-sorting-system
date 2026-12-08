import pytest
import psycopg2
from unittest.mock import patch
from conftest import needs_db

import db_manager
from config import STATUS_FRESH, STATUS_ROTTEN

pytestmark = needs_db
TEST_NAME = "__pytest_db__"


@pytest.fixture
def fruit_id():
    conn = psycopg2.connect(user="postgres", password="postgres", host="localhost", port="5432", database="conveyor_db")
    conn.autocommit = True
    cur = conn.cursor()
    cur.execute("DELETE FROM sorting_logs WHERE fruit_type_id IN (SELECT id FROM fruit_types WHERE name=%s)", (TEST_NAME,))
    cur.execute("DELETE FROM fruit_types WHERE name=%s", (TEST_NAME,))
    cur.execute("INSERT INTO fruit_types (name, description, detection_model, classification_model) "
                "VALUES (%s, 'test', 'd.pt', 'c.pt') RETURNING id", (TEST_NAME,))
    fid = cur.fetchone()[0]
    yield fid, cur
    cur.execute("DELETE FROM sorting_logs WHERE fruit_type_id=%s", (fid,))
    cur.execute("DELETE FROM fruit_types WHERE id=%s", (fid,))
    conn.close()


def rows(cur, fid):
    cur.execute("SELECT quality_status_id, confidence_score, detected_at FROM sorting_logs "
                "WHERE fruit_type_id=%s ORDER BY id", (fid,))
    return cur.fetchall()


def test_d01_connection_established():
    db = db_manager.DBLogger()
    assert db.conn is not None and db.conn.autocommit is True
    db.close()


def test_d02_log_fresh_and_rotten(fruit_id):
    fid, cur = fruit_id
    db = db_manager.DBLogger()
    db.log_result(fid, STATUS_FRESH, 0.93)
    db.log_result(fid, STATUS_ROTTEN, 0.88)
    db.close()
    r = rows(cur, fid)
    assert [x[0] for x in r] == [STATUS_FRESH, STATUS_ROTTEN]
    assert r[0][1] == pytest.approx(0.93, abs=1e-5) and r[1][1] == pytest.approx(0.88, abs=1e-5)
    assert all(x[2] is not None for x in r)          # час заповнено СУБД автоматично


def test_d03_zero_confidence_stored_as_null(fruit_id):
    fid, cur = fruit_id
    db = db_manager.DBLogger()
    db.log_result(fid, STATUS_FRESH, 0.0)
    db.close()
    assert rows(cur, fid)[0][1] is None


def test_d04_record_visible_immediately(fruit_id):
    fid, cur = fruit_id
    db = db_manager.DBLogger()
    db.log_result(fid, STATUS_ROTTEN, 0.7)
    assert len(rows(cur, fid)) == 1                  
    db.close()


def test_d05_invalid_fruit_id_does_not_raise():
    db = db_manager.DBLogger()
    db.log_result(-999, STATUS_FRESH, 0.9)          
    db.close()


def test_d06_no_connection_does_not_raise():
    with patch.object(db_manager.psycopg2, "connect", side_effect=psycopg2.OperationalError("down")):
        db = db_manager.DBLogger()
    assert db.conn is None
    db.log_result(1, STATUS_FRESH, 0.9)              
    db.close()


def test_d07_cascade_delete_of_fruit_removes_logs(fruit_id):
    fid, cur = fruit_id
    db = db_manager.DBLogger()
    db.log_result(fid, STATUS_FRESH, 0.9)
    db.close()
    cur.execute("DELETE FROM fruit_types WHERE id=%s", (fid,))
    assert rows(cur, fid) == []
