"""Tests for scripts/seed_demo.py idempotent demo data seeding."""

from __future__ import annotations

import sys
from pathlib import Path

from sqlalchemy.orm import Session

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.models import Candidate, Employee, HRLetter, Job, LeaveRequest, OnboardingCase, PolicyDocument  # noqa: E402
from scripts.seed_demo import seed_demo_data  # noqa: E402


def test_seed_demo_data_inserts_and_is_idempotent(db_session: Session):
    first = seed_demo_data(db_session)
    assert first.get("jobs") == 2
    assert first.get("candidates") == 5
    assert first.get("employees") == 2
    assert first.get("leaves") == 1
    assert db_session.query(Job).count() == 2
    assert db_session.query(Candidate).count() == 5
    assert db_session.query(HRLetter).count() == 1
    assert db_session.query(PolicyDocument).count() == 1
    assert db_session.query(OnboardingCase).count() == 1
    assert db_session.query(Employee).count() == 2
    assert db_session.query(LeaveRequest).count() == 1

    second = seed_demo_data(db_session)
    assert second.get("skipped") == 1
    assert db_session.query(Job).count() == 2
    assert db_session.query(Candidate).count() == 5
