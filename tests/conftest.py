"""Shared pytest fixtures providing isolated in-memory SQLite apps per test module."""
from __future__ import annotations

import os
import pytest

os.environ.setdefault(
    "ENCRYPTION_KEYS",
    "v1:ZGVtby1wcmVzY3JpYmEtYWVzMjU2LWtleS12MS0zMmI=;v2:ZGVtby1wcmVzY3JpYmEtYWVzMjU2LWtleS12Mi0zMmI=",
)
os.environ.setdefault("ACTIVE_KEY_ID", "v2")
os.environ.setdefault("BLIND_INDEX_PEPPER", "test-blind-index-pepper-32bytes!")

from app import create_app
from app.demo_seed.seeder import seed_demo_data
from app.extensions import db
from app.security.hardening import auth_rate_limiter


@pytest.fixture()
def app_instance():
    app = create_app("testing")
    with app.app_context():
        db.create_all()
        seed_demo_data()
        auth_rate_limiter.reset()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app_instance):
    return app_instance.test_client()
