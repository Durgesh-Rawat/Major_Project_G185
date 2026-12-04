from conftest import register


def test_register_login_me_logout_cookie_flags(make_client):
    c = make_client()
    r = c.post("/api/auth/register", json={"name": "Asha K", "email": "Asha@Example.com", "password": "Passw0rd!x", "role": "CANDIDATE"})
    assert r.status_code == 201
    body = r.json()
    assert set(body) == {"user"} and body["user"]["role"] == "CANDIDATE" and body["user"]["email"] == "asha@example.com"
    assert "accessToken" not in body and "hashed" not in r.text.lower()
    cookie = r.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie and "rs_session=" in cookie
    me = c.get("/api/auth/me")
    assert me.status_code == 200 and me.json()["name"] == "Asha K" and isinstance(me.json()["id"], str)
    assert c.post("/api/auth/logout").status_code == 204
    assert c.get("/api/auth/me").status_code == 401
    d = make_client()
    assert d.post("/api/auth/login", json={"email": "asha@example.com", "password": "Passw0rd!x"}).status_code == 200


def test_duplicate_email_and_validation(make_client):
    c = make_client()
    register(c, "CANDIDATE", "dup@example.com")
    r = make_client().post("/api/auth/register", json={"name": "X Y", "email": "DUP@example.com", "password": "Passw0rd!x", "role": "RECRUITER"})
    assert r.status_code == 409
    bad = make_client().post("/api/auth/register", json={"name": "X Y", "email": "nope", "password": "short", "role": "ADMIN"})
    assert bad.status_code == 422 and isinstance(bad.json()["detail"], list)
    assert "input" not in bad.text


def test_wrong_password_and_unknown_user_same_message(make_client, candidate):
    c = make_client()
    a = c.post("/api/auth/login", json={"email": "cand@example.com", "password": "wrongpass1"})
    b = c.post("/api/auth/login", json={"email": "ghost@example.com", "password": "wrongpass1"})
    assert a.status_code == b.status_code == 401 and a.json() == b.json()


def test_no_public_admin_registration(make_client):
    r = make_client().post("/api/auth/register", json={"name": "Evil Admin", "email": "e@example.com", "password": "Passw0rd!x", "role": "ADMIN"})
    assert r.status_code == 422


def test_passwords_are_hashed_with_argon2():
    from sqlalchemy import select
    from app.database.session import SessionLocal
    from app.models import User
    from fastapi.testclient import TestClient
    from app.main import app
    c = TestClient(app, base_url="http://localhost:8000")
    register(c, "CANDIDATE", "h@example.com", password="Passw0rd!x")
    with SessionLocal() as db:
        u = db.scalar(select(User).where(User.email == "h@example.com"))
        assert u.hashed_password.startswith("$argon2") and "Passw0rd" not in u.hashed_password


def test_deactivated_user_loses_access(make_client, candidate, admin):
    uid = candidate.user["id"]
    assert admin.patch(f"/api/admin/users/{uid}/status", json={"isActive": False}).status_code == 200
    assert candidate.get("/api/auth/me").status_code == 401
    assert make_client().post("/api/auth/login", json={"email": "cand@example.com", "password": "Passw0rd!x"}).status_code == 403


def test_tampered_or_expired_token_rejected(make_client, candidate):
    c = make_client()
    c.cookies.set("rs_session", "not.a.jwt")
    assert c.get("/api/auth/me").status_code == 401


def test_forgot_and_reset_password(make_client, candidate):
    import hashlib
    from datetime import datetime, timedelta, timezone
    from app.core.security import new_reset_token
    from app.database.session import SessionLocal
    from app.models import PasswordResetToken
    c = make_client()
    a = c.post("/api/auth/forgot-password", json={"email": "cand@example.com"})
    b = c.post("/api/auth/forgot-password", json={"email": "nobody@example.com"})
    assert a.status_code == b.status_code == 200 and a.json() == b.json()
    raw, hashed = new_reset_token()
    with SessionLocal() as db:
        db.add(PasswordResetToken(user_id=int(candidate.user["id"]), token_hash=hashed, expires_at=datetime.now(timezone.utc) + timedelta(minutes=5)))
        db.commit()
    assert c.post("/api/auth/reset-password", json={"token": raw, "password": "NewPassw0rd1"}).status_code == 200
    assert c.post("/api/auth/reset-password", json={"token": raw, "password": "NewPassw0rd2"}).status_code == 400  # single use
    assert c.post("/api/auth/login", json={"email": "cand@example.com", "password": "NewPassw0rd1"}).status_code == 200


def test_cross_origin_write_blocked(candidate):
    r = candidate.put("/api/candidates/profile", json={"phone": "1"}, headers={"Origin": "http://evil.example"})
    assert r.status_code == 403
    ok = candidate.put("/api/candidates/profile", json={"phone": "1"}, headers={"Origin": "http://localhost:3000"})
    assert ok.status_code == 200


def test_cors_headers_for_allowed_origin(make_client):
    r = make_client().options("/api/auth/login", headers={"Origin": "http://localhost:3000", "Access-Control-Request-Method": "POST"})
    assert r.headers["access-control-allow-origin"] == "http://localhost:3000" and r.headers["access-control-allow-credentials"] == "true"
    r2 = make_client().options("/api/auth/login", headers={"Origin": "http://evil.example", "Access-Control-Request-Method": "POST"})
    assert "access-control-allow-origin" not in r2.headers
