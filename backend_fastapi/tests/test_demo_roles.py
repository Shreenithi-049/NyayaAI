"""Run login and dashboard requests without touching the application database."""
import secrets
import unittest

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api import auth, dashboard
from app.core.database import get_db
from app.core.security import hash_password
from app.models.user import Role, User


class DemoRoles(unittest.TestCase):
    def test_role_dashboards(self):
        engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
        self.addCleanup(engine.dispose)
        User.__table__.create(engine)
        sessions = sessionmaker(bind=engine)
        password = secrets.token_hex(12)
        roles = (Role.CIVILIAN, Role.LAWYER, Role.JUDGE)
        with sessions() as db:
            for role in roles:
                db.add(User(full_name="Sample", email=role.value.lower()+"@example.com",
                            role=role, password_hash=hash_password(password)))
            db.commit()

        def session():
            with sessions() as db:
                yield db

        app = FastAPI()
        app.include_router(auth.router)
        app.include_router(dashboard.router)
        app.dependency_overrides[get_db] = session
        with TestClient(app) as client:
            self.assertIn(client.get("/dashboard/me").status_code, (401, 403))
            for role in roles:
                response = client.post("/auth/login", json={
                    "email": role.value.lower()+"@example.com", "password": password})
                self.assertEqual(response.status_code, 200)
                token = response.json()["data"]["token"]
                view = client.get("/dashboard/me", headers={"Authorization": "Bearer "+token})
                self.assertEqual(view.status_code, 200)
                self.assertEqual(view.json()["role"], role.value)
                self.assertTrue(view.json()["features"])
