"""DB의 허용 값이 도메인 모델과 같은지, 핵심 제약이 실제로 동작하는지 확인한다."""

import os
import re
import uuid
from enum import StrEnum

import psycopg
import pytest

from conftest import ROOT
from onceops.domain.models import (
    AttemptStatus,
    CaseKind,
    IncidentStatus,
    RunKind,
    RunStatus,
    Symptom,
    WorkflowStatus,
)

SQL = (ROOT / "db/migrations/0001_init.sql").read_text(encoding="utf-8")
# 모델에는 있지만 DB에는 아직 없는 값. T-03이 0002 마이그레이션을 쓰면서 비운다.
WAITING_FOR_T03 = {
    ("action_attempts", "status"): {"rolling_back", "not_applied"},
    ("runs", "status"): {"unknown", "finished"},
}


@pytest.mark.parametrize(
    ("table", "column", "enum"),
    [
        ("incidents", "symptom", Symptom),
        ("incidents", "status", IncidentStatus),
        ("runs", "kind", RunKind),
        ("runs", "status", RunStatus),
        ("workflows", "symptom", Symptom),
        ("workflows", "status", WorkflowStatus),
        ("action_attempts", "status", AttemptStatus),
        ("replay_cases", "kind", CaseKind),
    ],
)
def test_allowed_values_match_domain(table: str, column: str, enum: type[StrEnum]):
    body = re.search(rf"CREATE TABLE {table} \((.*?)\n\);", SQL, re.S).group(1)
    values = re.search(rf"CHECK \({column} IN \((.*?)\)\)", body, re.S).group(1)
    allowed = set(re.findall(r"'(\w+)'", values))
    waiting = WAITING_FOR_T03.get((table, column), set())
    assert not allowed & waiting
    assert allowed | waiting == {e.value for e in enum}


@pytest.fixture
def db():
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL 없음")
    name = f"t_{uuid.uuid4().hex}"
    with psycopg.connect(url, autocommit=True) as conn:
        conn.execute(f"CREATE SCHEMA {name}")
        conn.execute(f"SET search_path TO {name}")
        conn.execute(SQL)
        yield conn
        conn.rollback()
        conn.execute(f"DROP SCHEMA {name} CASCADE")


def new_run(db) -> uuid.UUID:
    return db.execute("INSERT INTO runs (kind) VALUES ('explore') RETURNING id").fetchone()[0]


def test_action_key_can_be_reserved_only_once(db):
    run = new_run(db)
    sql = """INSERT INTO action_attempts (key, run_id, seq, request, gates, status)
             VALUES ('k', %s, 0, '{}', '[]', 'applying') ON CONFLICT DO NOTHING"""
    assert [db.execute(sql, [run]).rowcount for _ in range(2)] == [1, 0]


def test_usage_survives_run_deletion(db):
    run = new_run(db)
    db.execute(
        """INSERT INTO usage_records (run_id, purpose, model, input_tokens, output_tokens)
           VALUES (%s, 'explore', 'm', 10, 1)""",
        [run],
    )
    db.execute("DELETE FROM runs")
    assert db.execute("SELECT run_id, input_tokens FROM usage_records").fetchone() == (None, 10)


def test_only_one_verified_version_and_counterexample_rule(db):
    sql = """INSERT INTO workflows (id, version, symptom, root_cause, definition, status)
             VALUES ('w', %s, 'restart_loop', 'c', '{}', 'verified')"""
    db.execute(sql, [1])
    with pytest.raises(psycopg.errors.UniqueViolation):
        db.execute(sql, [2])
    db.execute(
        """INSERT INTO replay_cases
           (workflow_id, workflow_version, kind, scenario, executed, recovered)
           VALUES ('w', 1, 'counterexample', 'a', false, false),
                  ('w', 1, 'origin', 'b', true, false)"""
    )
    rows = db.execute("SELECT passed FROM replay_cases ORDER BY scenario").fetchall()
    assert rows == [(True,), (False,)]


CLAIM = """
UPDATE trials SET status = 'running', lease_until = now() + interval '1 hour'
WHERE id = (SELECT id FROM trials
            WHERE status = 'pending' OR (status = 'running' AND lease_until < now())
            ORDER BY problem, repeat, condition LIMIT 1 FOR UPDATE SKIP LOCKED)
RETURNING problem"""


def test_expired_trial_is_picked_up_again(db):
    experiment = db.execute(
        "INSERT INTO experiments (name, git_commit, config) VALUES ('e','c','{}') RETURNING id"
    ).fetchone()[0]
    db.execute(
        """INSERT INTO trials (experiment_id, condition, problem, repeat)
           VALUES (%s, 'onceops', 'p', 1)""",
        [experiment],
    )
    assert db.execute(CLAIM).fetchone() == ("p",)
    assert db.execute(CLAIM).fetchone() is None
    db.execute("UPDATE trials SET lease_until = now() - interval '1 second'")
    assert db.execute(CLAIM).fetchone() == ("p",)
