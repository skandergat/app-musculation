from __future__ import annotations

import os
import sqlite3
import tempfile
from urllib.parse import parse_qs, urlsplit

TEMP_DIR = tempfile.TemporaryDirectory()
DATABASE = os.path.join(TEMP_DIR.name, "legacy-and-lifecycle.db")
os.environ["LIFTELY_DB_PATH"] = DATABASE
POSTGRES_DSN = (
    os.getenv("LIFTELY_DATABASE_URL", "").strip()
    or os.getenv("SUPABASE_DB_URL", "").strip()
    or os.getenv("DATABASE_URL", "").strip()
)
USE_POSTGRES = bool(POSTGRES_DSN)

if not USE_POSTGRES:
    legacy = sqlite3.connect(DATABASE)
    legacy.execute("""
        CREATE TABLE users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nom TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            date_creation TEXT NOT NULL
        )
    """)
    legacy.execute(
        "INSERT INTO users (nom, email, password_hash, date_creation) "
        "VALUES (?, ?, ?, ?)",
        ("Legacy user", "legacy@example.test", "legacy-hash", "2020-01-01T00:00:00"),
    )
    legacy.commit()
    legacy.close()
else:
    # CI only: seed a legacy account and one catalogue exercise in the isolated
    # PostgreSQL service before importing the Flask module.
    import psycopg
    with psycopg.connect(POSTGRES_DSN, connect_timeout=10) as legacy:
        legacy.execute(
            "INSERT INTO users (nom, email, password_hash, date_creation, email_verified_at) "
            "VALUES (%s, %s, %s, %s, %s)",
            ("Legacy user", "legacy@example.test", "legacy-hash",
             "2020-01-01T00:00:00", "2020-01-01T00:00:00"),
        )
        legacy.execute(
            "INSERT INTO exercices (nom, groupe_musculaire, categorie, actif) "
            "VALUES (%s, %s, %s, %s)",
            ("CI Integration Exercise", "Test", "gym", 1),
        )

from backend import app as backend  # noqa: E402

backend.app.config["TESTING"] = True
client = backend.app.test_client()

# Hosting-platform health check must verify database reachability.
health = client.get("/health")
assert health.status_code == 200, health.get_data(as_text=True)
health_payload = health.get_json()
assert health_payload["status"] == "ok", health_payload
assert health_payload["database_backend"] == (
    "postgresql" if backend.POSTGRES_ENABLED else "sqlite"
), health_payload
assert isinstance(health_payload["transactional_email_configured"], bool), health_payload

original_get_db = backend.get_db
try:
    def unavailable_database():
        raise RuntimeError("simulated database connection failure")

    backend.get_db = unavailable_database
    unhealthy = client.get("/health")
    assert unhealthy.status_code == 503, unhealthy.get_data(as_text=True)
    assert unhealthy.get_json() == {"status": "unhealthy"}
finally:
    backend.get_db = original_get_db



def token_for(subject: str, email: str) -> str:
    matches = [
        item for item in backend.app.config["TEST_EMAIL_OUTBOX"]
        if item["to"] == email and item["subject"] == subject
    ]
    assert matches, f"No test email for {email!r} with subject {subject!r}"
    url = matches[-1]["body"].splitlines()[-1]
    token = parse_qs(urlsplit(url).fragment).get("token", [""])[0]
    assert token
    return token


def assert_account_rows_removed(email: str) -> None:
    conn = backend.get_db()
    user_id = conn.execute(
        "SELECT id FROM users WHERE email = ?", (email,)
    ).fetchone()
    assert user_id is None, user_id
    for table in (
        "sessions",
        "seances",
        "seance_exercices",
        "series",
        "templates",
        "template_exercices",
        "auth_action_tokens",
    ):
        remaining = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        assert remaining == 0, (table, remaining)
    email_limit = conn.execute(
        "SELECT COUNT(*) FROM auth_mail_limits WHERE key_hash = ?",
        (backend.hash_token("email:" + email),),
    ).fetchone()[0]
    assert email_limit == 0, email_limit
    conn.close()


# Existing users are migrated as verified so deployment does not lock them out.
conn = backend.get_db()
legacy_user = conn.execute(
    "SELECT email_verified_at FROM users WHERE email = 'legacy@example.test'"
).fetchone()
assert legacy_user and legacy_user["email_verified_at"] == "2020-01-01T00:00:00"
conn.close()

# Public legal and account-deletion pages must load without authentication.
privacy = client.get("/privacy")
assert privacy.status_code == 200
assert "Configuration requise avant le lancement".encode() in privacy.data
assert client.get("/account-deletion").status_code == 200

# Les nouveaux comptes refusent les mots de passe de moins de 15 caractères.
short_registration = client.post(
    "/auth/register",
    json={"nom": "Too short", "email": "too-short@example.test", "password": "ShortPass123!!"},
)
assert short_registration.status_code == 400, short_registration.data
assert "15 caractères" in short_registration.get_json().get("error", "")

email = "lifecycle@example.test"
registered = client.post(
    "/auth/register",
    json={"nom": "Lifecycle", "email": email, "password": "OldPassword123!"},
)
assert registered.status_code == 201, registered.data
assert "token" not in registered.get_json()
conn = backend.get_db()
registered_hash = conn.execute(
    "SELECT password_hash FROM users WHERE email = ?", (email,)
).fetchone()["password_hash"]
conn.close()
assert registered_hash.startswith("$argon2id$")

unverified_login = client.post(
    "/auth/login", json={"email": email, "password": "OldPassword123!"}
)
assert unverified_login.status_code == 403, unverified_login.data
assert unverified_login.get_json()["code"] == "email_not_verified"

verify_token = token_for("Confirme ton adresse e-mail LIFTELY", email)
verify_page = client.get("/email/verify")
assert verify_page.status_code == 200
assert verify_page.headers["Cache-Control"] == "no-store"
assert verify_page.headers["Referrer-Policy"] == "no-referrer"
verified = client.post("/auth/verify-email", json={"token": verify_token})
assert verified.status_code == 200, verified.data
assert client.post("/auth/verify-email", json={"token": verify_token}).status_code == 400

login = client.post(
    "/auth/login", json={"email": email, "password": "OldPassword123!"}
)
assert login.status_code == 200, login.data
old_token = login.get_json()["token"]
old_headers = {"Authorization": "Bearer " + old_token}

# Reset requests do not reveal whether an address has an account.
unknown_reset = client.post(
    "/auth/password-reset-request", json={"email": "missing@example.test"}
)
known_reset = client.post("/auth/password-reset-request", json={"email": email})
assert unknown_reset.status_code == known_reset.status_code == 202
assert unknown_reset.get_json() == known_reset.get_json()

reset_token = token_for("Réinitialisation du mot de passe LIFTELY", email)
new_password = client.post(
    "/auth/password-reset",
    json={"token": reset_token, "password": "NewPassword456!"},
)
assert new_password.status_code == 200, new_password.data
conn = backend.get_db()
reset_hash = conn.execute(
    "SELECT password_hash FROM users WHERE email = ?", (email,)
).fetchone()["password_hash"]
conn.close()
assert reset_hash.startswith("$argon2id$")
assert backend.verify_password("NewPassword456!", reset_hash)
assert client.get("/auth/me", headers=old_headers).status_code == 401
assert client.post(
    "/auth/password-reset",
    json={"token": reset_token, "password": "OtherPassword789!"},
).status_code == 400
assert client.post(
    "/auth/login", json={"email": email, "password": "OldPassword123!"}
).status_code == 401

login = client.post(
    "/auth/login", json={"email": email, "password": "NewPassword456!"}
)
assert login.status_code == 200, login.data
headers = {"Authorization": "Bearer " + login.get_json()["token"]}

# Verify completed workout editing and deletion against the active database adapter.
completed_session = client.post("/seances", headers=headers)
assert completed_session.status_code == 201, completed_session.data
completed_session_id = completed_session.get_json()["seance_id"]
conn = backend.get_db()
exercise_id = conn.execute(
    "SELECT id FROM exercices WHERE actif = 1 ORDER BY id LIMIT 1"
).fetchone()["id"]
conn.close()
assert client.post(
    f"/seances/{completed_session_id}/exercices",
    headers=headers,
    json={"exercice_id": exercise_id},
).status_code == 201
created_set = client.post(
    f"/seances/{completed_session_id}/series",
    headers=headers,
    json={"exercice_id": exercise_id, "poids": 20, "repetitions": 10},
)
assert created_set.status_code == 201, created_set.data
completed_set_id = created_set.get_json()["series_id"]

finished = client.post(
    f"/seances/{completed_session_id}/terminer",
    headers=headers,
)
assert finished.status_code == 200, finished.data
completed_history = client.get("/historique", headers=headers)
assert completed_history.status_code == 200, completed_history.data
completed_row = next(
    item for item in completed_history.get_json()
    if item["id"] == completed_session_id
)
assert completed_row["series"][0]["poids"] == 20
assert completed_row["series"][0]["repetitions"] == 10

edited = client.put(
    f"/seances/{completed_session_id}/historique",
    headers=headers,
    json={"series": [{
        "id": completed_set_id,
        "poids": 27.5,
        "repetitions": 12,
    }]},
)
assert edited.status_code == 200, edited.data
assert edited.get_json()["updated_sets"] == 1
updated_history = client.get("/historique", headers=headers)
updated_row = next(
    item for item in updated_history.get_json()
    if item["id"] == completed_session_id
)
assert updated_row["series"][0]["poids"] == 27.5
assert updated_row["series"][0]["repetitions"] == 12

deleted_completed = client.delete(
    f"/seances/{completed_session_id}", headers=headers
)
assert deleted_completed.status_code == 200, deleted_completed.data
assert deleted_completed.get_json()["deleted"] is True
assert client.get("/historique", headers=headers).get_json() == []
conn = backend.get_db()
for table in ("seances", "seance_exercices", "series"):
    assert conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] == 0, table
conn.close()

# Keep a second active workout and a template to verify account-deletion cascades.
active_session = client.post("/seances", headers=headers)
assert active_session.status_code == 201, active_session.data
active_session_id = active_session.get_json()["seance_id"]
assert client.post(
    f"/seances/{active_session_id}/exercices",
    headers=headers,
    json={"exercice_id": exercise_id},
).status_code == 201
assert client.post(
    f"/seances/{active_session_id}/series",
    headers=headers,
    json={"exercice_id": exercise_id, "poids": 20, "repetitions": 10},
).status_code == 201
assert client.delete(
    f"/seances/{active_session_id}", headers=headers
).status_code == 404

template = client.post(
    "/templates", headers=headers, json={"nom": "À supprimer"}
)
assert template.status_code == 201
template_id = template.get_json()["id"]
assert client.post(
    f"/templates/{template_id}/exercices",
    headers=headers,
    json={"exercice_id": exercise_id},
).status_code == 201

assert client.delete(
    "/auth/account",
    headers=headers,
    json={"password": "WrongPassword"},
).status_code == 403
deleted = client.delete(
    "/auth/account",
    headers=headers,
    json={"password": "NewPassword456!"},
)
assert deleted.status_code == 200, deleted.data
assert_account_rows_removed(email)

# Public deletion requires confirmation; opening the link does not consume it.
public_email = "public-delete@example.test"
assert client.post(
    "/auth/register",
    json={
        "nom": "Public delete",
        "email": public_email,
        "password": "DeletePass123!!",
    },
).status_code == 201
public_verify = token_for("Confirme ton adresse e-mail LIFTELY", public_email)
assert client.post(
    "/auth/verify-email", json={"token": public_verify}
).status_code == 200

unknown_delete = client.post(
    "/auth/account-deletion-request",
    json={"email": "nobody@example.test"},
)
known_delete = client.post(
    "/auth/account-deletion-request",
    json={"email": public_email},
)
assert unknown_delete.status_code == known_delete.status_code == 202
assert unknown_delete.get_json() == known_delete.get_json()

delete_token = token_for(
    "Demande de suppression du compte LIFTELY",
    public_email,
)
assert client.get(
    "/email/delete-account"
).status_code == 200
assert client.post(
    "/auth/account-delete-confirm", json={"token": delete_token}
).status_code == 200
assert client.post(
    "/auth/account-delete-confirm", json={"token": delete_token}
).status_code == 400
assert_account_rows_removed(public_email)
assert client.get("/email/reset-password").status_code == 200
print("LIFTELY account lifecycle smoke test: OK")
