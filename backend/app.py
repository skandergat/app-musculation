from flask import Flask, jsonify, render_template, request
from werkzeug.middleware.proxy_fix import ProxyFix
from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
import sqlite3
try:
    from .db_compat import POSTGRES_ENABLED, INTEGRITY_ERRORS, connect_database
except ImportError:  # lancement direct: python backend/app.py / gunicorn app:app
    from db_compat import POSTGRES_ENABLED, INTEGRITY_ERRORS, connect_database
from datetime import datetime, timedelta
import hashlib
import secrets
import re
import os
import math
import threading
import smtplib
import ssl
from email.message import EmailMessage
from urllib.parse import urlencode

app = Flask(__name__)
app.logger.info(
    "LIFTELY database backend selected: %s",
    "PostgreSQL" if POSTGRES_ENABLED else "SQLite",
)
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024
# Render ajoute un seul proxy de confiance devant le service. On utilise le
# dernier X-Forwarded-For fourni par ce proxy, jamais le premier élément client.
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)

# Configure les origines Web explicitement dans LIFTELY_CORS_ORIGINS
# (liste séparée par des virgules). Par défaut, aucune origine navigateur
# n'est autorisée ; les clients mobiles natifs ne sont pas concernés.
@app.after_request
def ajouter_entetes_cors(response):
    origine = request.headers.get("Origin")
    origines_configurees = {
        valeur.strip()
        for valeur in os.getenv("LIFTELY_CORS_ORIGINS", "").split(",")
        if valeur.strip()
    }

    if origine:
        response.headers.add("Vary", "Origin")

    if origine and origine in origines_configurees:
        response.headers["Access-Control-Allow-Origin"] = origine
        response.headers["Access-Control-Allow-Methods"] = (
            "GET, POST, PUT, DELETE, OPTIONS"
        )
        response.headers["Access-Control-Allow-Headers"] = (
            "Authorization, Content-Type"
        )
        response.headers["Access-Control-Max-Age"] = "600"

    # En-têtes appliqués à toutes les réponses (API, erreurs et pages HTML).
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = (
        "camera=(), microphone=(), geolocation=()"
    )
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; object-src 'none'; base-uri 'self'; "
        "form-action 'self'; frame-ancestors 'none'; "
        "script-src 'self'; style-src 'self'; "
        "img-src 'self' data:; font-src 'self' data:; connect-src 'self'"
    )

    # HSTS uniquement lorsque la requête est reconnue comme HTTPS derrière
    # le proxy Render (ProxyFix traite le X-Forwarded-Proto de ce proxy).
    if request.is_secure:
        response.headers["Strict-Transport-Security"] = (
            "max-age=31536000; includeSubDomains"
        )

    if request.path.startswith("/email/"):
        response.headers["Cache-Control"] = "no-store"
        response.headers["Referrer-Policy"] = "no-referrer"

    return response

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = os.getenv("LIFTELY_DB_PATH", str(BASE_DIR / "musculation.db"))
if not POSTGRES_ENABLED:
    Path(DB_PATH).expanduser().resolve().parent.mkdir(parents=True, exist_ok=True)
SESSION_DURATION_DAYS = 30
EMAIL_VERIFICATION_TTL_HOURS = 48
PASSWORD_RESET_TTL_HOURS = 1
ACCOUNT_DELETION_TTL_HOURS = 24
PENDING_ACCOUNT_RETENTION_DAYS = 7
_LAST_AUTH_CLEANUP = datetime.min
_AUTH_CLEANUP_LOCK = threading.Lock()


@app.before_request
def purger_auth_temporaire_periodiquement():
    global _LAST_AUTH_CLEANUP
    # Health probes must reach health_check(), which handles database failures
    # and returns 503 instead of being intercepted by periodic cleanup.
    if request.endpoint in {"health_check", "health_brevo_sandbox"}:
        return
    maintenant = datetime.now()
    if maintenant - _LAST_AUTH_CLEANUP < timedelta(hours=1):
        return
    with _AUTH_CLEANUP_LOCK:
        maintenant = datetime.now()
        if maintenant - _LAST_AUTH_CLEANUP < timedelta(hours=1):
            return
        conn = get_db()
        conn.execute(
            "DELETE FROM sessions WHERE date_expiration <= ?",
            (maintenant.isoformat(),),
        )
        conn.execute(
            "DELETE FROM auth_action_tokens WHERE date_expiration <= ?",
            (maintenant.isoformat(),),
        )
        conn.execute(
            "DELETE FROM auth_mail_limits WHERE window_start <= ?",
            ((maintenant - timedelta(days=1)).isoformat(),),
        )
        conn.execute(
            "DELETE FROM auth_login_limits WHERE window_start <= ?",
            ((maintenant - timedelta(days=1)).isoformat(),),
        )
        conn.execute(
            "DELETE FROM users WHERE email_verified_at IS NULL AND date_creation <= ?",
            ((maintenant - timedelta(days=PENDING_ACCOUNT_RETENTION_DAYS)).isoformat(),),
        )
        conn.commit()
        conn.close()
        _LAST_AUTH_CLEANUP = maintenant


# ============================================================
# OUTILS
# ============================================================

def hash_password(password):
    """Crée un hash Argon2id avec les paramètres d'application."""
    return PASSWORD_HASHER.hash(password)


# Paramètres OWASP Argon2id (19 MiB, 2 passes, parallélisme 1).
# Les anciens hashes PBKDF2 restent compatibles pendant la migration transparente.
PASSWORD_HASHER = PasswordHasher(
    time_cost=2,
    memory_cost=19_456,
    parallelism=1,
    hash_len=32,
    salt_len=16,
    type=Type.ID,
)


def verify_password(password, stored_hash):
    """
    Vérifie les hashes Argon2id actuels et les anciens hashes PBKDF2.
    """
    if not isinstance(stored_hash, str):
        return False

    if stored_hash.startswith("$argon2id$"):
        parts = stored_hash.split("$")
        # N'accepter que les paramètres émis par l'application afin d'éviter
        # qu'un hash altéré ne demande une quantité arbitraire de mémoire/CPU.
        if (
            len(parts) != 6
            or parts[1] != "argon2id"
            or parts[2] != "v=19"
            or parts[3] != "m=19456,t=2,p=1"
            or not parts[4]
            or not parts[5]
        ):
            return False
        try:
            return PASSWORD_HASHER.verify(stored_hash, password)
        except (VerifyMismatchError, VerificationError, InvalidHashError):
            return False

    try:
        salt_hex, hash_hex = stored_hash.split("$")
        salt = bytes.fromhex(salt_hex)
        expected_hash = bytes.fromhex(hash_hex)
        if len(salt) != 16 or len(expected_hash) != 32:
            return False

        actual_hash = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt,
            200_000,
        )
        return secrets.compare_digest(actual_hash, expected_hash)
    except (AttributeError, TypeError, ValueError):
        return False


def password_hash_needs_upgrade(stored_hash):
    """Les hashes PBKDF2 legacy sont ré-hachés en Argon2id après login."""
    if not isinstance(stored_hash, str) or not stored_hash.startswith("$argon2id$"):
        return True
    try:
        return PASSWORD_HASHER.check_needs_rehash(stored_hash)
    except (VerifyMismatchError, VerificationError, InvalidHashError, TypeError, ValueError):
        return True


def hash_token(token):
    """
    Hash du token de session avant stockage en base.
    """
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def email_valide(email):
    """
    Validation simple de l'adresse email.
    """
    pattern = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
    return re.match(pattern, email) is not None


def get_db():
    return connect_database(DB_PATH, timeout=10)


_BREVO_SANDBOX_LOCK = threading.Lock()
_BREVO_SANDBOX_CACHE = {"checked_at": None, "ok": False}


@app.post("/health/brevo-sandbox")
def health_brevo_sandbox():
    """Validate Brevo transactional API in sandbox mode; no email is delivered."""
    api_key = os.getenv("LIFTELY_BREVO_API_KEY", "").strip()
    sender = os.getenv("LIFTELY_EMAIL_FROM", "").strip()
    if not api_key or not sender:
        return jsonify({"status": "unconfigured", "sandbox_request_accepted": False}), 503

    now = datetime.now()
    with _BREVO_SANDBOX_LOCK:
        checked_at = _BREVO_SANDBOX_CACHE["checked_at"]
        if checked_at and now - checked_at < timedelta(minutes=5):
            ok = bool(_BREVO_SANDBOX_CACHE["ok"])
            return jsonify(
                {"status": "ok" if ok else "unhealthy", "sandbox_request_accepted": ok, "cached": True}
            ), 200 if ok else 503

        try:
            import json
            from urllib.request import Request, urlopen
            from urllib.error import HTTPError, URLError

            payload = {
                "sender": {
                    "name": os.getenv("LIFTELY_EMAIL_SENDER_NAME", "LIFTELY").strip() or "LIFTELY",
                    "email": sender,
                },
                "to": [{"email": "no-delivery@invalid.example"}],
                "subject": "[LIFTELY] Brevo sandbox connectivity check",
                "textContent": "Sandbox probe only. No email should be delivered.",
                "headers": {"X-Sib-Sandbox": "drop"},
            }
            req = Request(
                "https://api.brevo.com/v3/smtp/email",
                data=json.dumps(payload).encode("utf-8"),
                headers={
                    "accept": "application/json",
                    "api-key": api_key,
                    "content-type": "application/json",
                },
                method="POST",
            )
            with urlopen(req, timeout=10) as response:
                ok = response.status == 201
        except HTTPError as exc:
            app.logger.warning("Brevo sandbox health check rejected (HTTP %s).", exc.code)
            ok = False
        except (URLError, OSError, ValueError) as exc:
            app.logger.warning("Brevo sandbox health check unavailable (%s).", type(exc).__name__)
            ok = False

        _BREVO_SANDBOX_CACHE["checked_at"] = now
        _BREVO_SANDBOX_CACHE["ok"] = ok

    return jsonify(
        {"status": "ok" if ok else "unhealthy", "sandbox_request_accepted": ok, "cached": False}
    ), 200 if ok else 503


@app.route("/health", methods=["GET"])
def health_check():
    """Probe database availability without exposing internal details."""
    conn = None
    try:
        conn = get_db()
        conn.execute("SELECT 1").fetchone()
    except Exception:
        app.logger.exception("Health check database probe failed")
        return jsonify({"status": "unhealthy"}), 503
    finally:
        if conn is not None:
            conn.close()

    brevo_configured = bool(
        os.getenv("LIFTELY_BREVO_API_KEY", "").strip()
        and os.getenv("LIFTELY_EMAIL_FROM", "").strip()
    )
    smtp_configured = all(
        os.getenv(name, "").strip()
        for name in (
            "LIFTELY_SMTP_HOST",
            "LIFTELY_SMTP_USERNAME",
            "LIFTELY_SMTP_PASSWORD",
            "LIFTELY_EMAIL_FROM",
        )
    )

    return jsonify(
        {
            "status": "ok",
            "database_backend": "postgresql" if POSTGRES_ENABLED else "sqlite",
            "transactional_email_configured": brevo_configured or smtp_configured,
        }
    ), 200


def entier_strict(value):
    """
    Convertit une valeur en entier sans tronquer silencieusement
    les nombres décimaux ou les booléens.
    """
    if isinstance(value, bool):
        raise ValueError

    if isinstance(value, int):
        return value

    if isinstance(value, float):
        if not math.isfinite(value) or not value.is_integer():
            raise ValueError
        return int(value)

    if isinstance(value, str):
        value = value.strip()
        if not re.fullmatch(r"[+-]?\d+", value):
            raise ValueError
        return int(value)

    raise ValueError


# ============================================================
# AUTHENTIFICATION
# ============================================================

def get_user_from_request():
    """
    Récupère l'utilisateur connecté grâce au header :

    Authorization: Bearer TOKEN
    """

    authorization = request.headers.get("Authorization", "")

    if not authorization.startswith("Bearer "):
        return None

    token = authorization[7:].strip()

    if not token:
        return None

    token_hash = hash_token(token)

    conn = get_db()

    user = conn.execute(
        """
        SELECT users.id, users.nom, users.email, users.date_creation
        FROM sessions
        JOIN users ON users.id = sessions.user_id
        WHERE sessions.token_hash = ?
          AND sessions.date_expiration > ?
        """,
        (token_hash, datetime.now().isoformat()),
    ).fetchone()

    conn.close()

    return user


def utilisateur_non_connecte():
    return jsonify({
        "error": "Authentification requise"
    }), 401


# ============================================================
# INITIALISATION DE LA BASE
# ============================================================

def assurer_base():
    if POSTGRES_ENABLED:
        # PostgreSQL schema is provisioned explicitly by postgres_schema.sql.
        # Never run SQLite DDL/migrations or seed the catalogue on production.
        conn = get_db()
        required = {
            "users", "exercices", "sessions", "auth_action_tokens",
            "auth_mail_limits", "auth_login_limits", "templates",
            "template_exercices", "seances", "series", "seance_exercices",
        }
        found = {
            row["table_name"]
            for row in conn.execute(
                "SELECT table_name FROM information_schema.tables "
                "WHERE table_schema = current_schema()"
            ).fetchall()
        }
        missing = sorted(required - found)
        conn.close()
        if missing:
            raise RuntimeError(
                "Schéma PostgreSQL incomplet. Exécuter la migration documentée; "
                "tables manquantes: " + ", ".join(missing)
            )
        return

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # --------------------------------------------------------
    # EXERCICES
    # --------------------------------------------------------

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS exercices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nom TEXT NOT NULL,
            groupe_musculaire TEXT,
            categorie TEXT NOT NULL DEFAULT 'gym',
            actif INTEGER NOT NULL DEFAULT 1
        )
    """)

    # Migration : catégorie de pratique (gym / calisthenics)
    colonnes_exercices = cursor.execute(
        "PRAGMA table_info(exercices)"
    ).fetchall()

    noms_colonnes_exercices = [colonne[1] for colonne in colonnes_exercices]

    if "categorie" not in noms_colonnes_exercices:
        cursor.execute(
            "ALTER TABLE exercices ADD COLUMN categorie TEXT NOT NULL DEFAULT 'gym'"
        )

    if "actif" not in noms_colonnes_exercices:
        cursor.execute(
            "ALTER TABLE exercices ADD COLUMN actif INTEGER NOT NULL DEFAULT 1"
        )

    # --------------------------------------------------------
    # UTILISATEURS
    # --------------------------------------------------------

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nom TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            date_creation TEXT NOT NULL,
            email_verified_at TEXT
        )
    """)

    colonnes_utilisateurs = {
        colonne[1]
        for colonne in cursor.execute("PRAGMA table_info(users)").fetchall()
    }
    if "email_verified_at" not in colonnes_utilisateurs:
        cursor.execute("ALTER TABLE users ADD COLUMN email_verified_at TEXT")
        # Les comptes antérieurs à la vérification e-mail restent utilisables.
        cursor.execute(
            "UPDATE users SET email_verified_at = date_creation "
            "WHERE email_verified_at IS NULL"
        )

    # --------------------------------------------------------
    # SESSIONS DE CONNEXION
    # --------------------------------------------------------

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS sessions (
            token_hash TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL,
            date_creation TEXT NOT NULL,
            date_expiration TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    """)

    # Migration : expiration des sessions pour les bases existantes
    colonnes_sessions = cursor.execute(
        "PRAGMA table_info(sessions)"
    ).fetchall()
    noms_colonnes_sessions = [colonne[1] for colonne in colonnes_sessions]
    if "date_expiration" not in noms_colonnes_sessions:
        cursor.execute(
            "ALTER TABLE sessions ADD COLUMN date_expiration TEXT"
        )
        expiration_defaut = (
            datetime.now() + timedelta(days=SESSION_DURATION_DAYS)
        ).isoformat()
        cursor.execute(
            "UPDATE sessions SET date_expiration = ? WHERE date_expiration IS NULL",
            (expiration_defaut,),
        )

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS auth_action_tokens (
            token_hash TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL,
            purpose TEXT NOT NULL CHECK (
                purpose IN ('verify_email', 'password_reset', 'delete_account')
            ),
            date_creation TEXT NOT NULL,
            date_expiration TEXT NOT NULL,
            date_utilisation TEXT,
            FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
        )
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_auth_action_user_purpose
        ON auth_action_tokens(user_id, purpose, date_expiration)
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS auth_mail_limits (
            key_hash TEXT PRIMARY KEY,
            window_start TEXT NOT NULL,
            request_count INTEGER NOT NULL
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS auth_login_limits (
            key_hash TEXT PRIMARY KEY,
            window_start TEXT NOT NULL,
            request_count INTEGER NOT NULL
        )
    """)

    # Nettoyer les tokens temporaires et les comptes jamais vérifiés.
    now_cleanup = datetime.now()
    cursor.execute(
        "DELETE FROM auth_action_tokens WHERE date_expiration <= ?",
        (now_cleanup.isoformat(),),
    )
    cursor.execute(
        "DELETE FROM auth_mail_limits WHERE window_start <= ?",
        ((now_cleanup - timedelta(days=1)).isoformat(),),
    )
    cursor.execute(
        "DELETE FROM auth_login_limits WHERE window_start <= ?",
        ((now_cleanup - timedelta(days=1)).isoformat(),),
    )
    date_limite_compte_en_attente = (
        now_cleanup - timedelta(days=PENDING_ACCOUNT_RETENTION_DAYS)
    ).isoformat()
    cursor.execute(
        "DELETE FROM users WHERE email_verified_at IS NULL AND date_creation <= ?",
        (date_limite_compte_en_attente,),
    )

    # --------------------------------------------------------
    # TEMPLATES
    # --------------------------------------------------------
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS templates (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            nom TEXT NOT NULL,
            date_creation TEXT NOT NULL,
            date_modification TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS template_exercices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            template_id INTEGER NOT NULL,
            exercice_id INTEGER NOT NULL,
            position INTEGER NOT NULL DEFAULT 0,
            FOREIGN KEY (template_id) REFERENCES templates (id) ON DELETE CASCADE,
            FOREIGN KEY (exercice_id) REFERENCES exercices (id),
            UNIQUE(template_id, exercice_id)
        )
    """)

    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_template_exercices_template
        ON template_exercices(template_id, position)
    """)

    # --------------------------------------------------------
    # SEANCES
    # --------------------------------------------------------

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS seances (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date_debut TEXT NOT NULL,
            date_fin TEXT
        )
    """)

    # --------------------------------------------------------
    # MIGRATION AUTOMATIQUE :
    # AJOUT DE user_id SI LA COLONNE N'EXISTE PAS
    # --------------------------------------------------------

    colonnes_seances = cursor.execute(
        "PRAGMA table_info(seances)"
    ).fetchall()

    noms_colonnes = [colonne[1] for colonne in colonnes_seances]

    if "user_id" not in noms_colonnes:
        cursor.execute(
            "ALTER TABLE seances ADD COLUMN user_id INTEGER"
        )

    # Une seule séance active par utilisateur. Les anciennes séances
    # actives en double sont clôturées en conservant la plus récente.
    maintenant = datetime.now().isoformat()
    cursor.execute(
        """
        UPDATE seances
        SET date_fin = ?
        WHERE date_fin IS NULL
          AND user_id IS NOT NULL
          AND id NOT IN (
              SELECT MAX(id)
              FROM seances
              WHERE date_fin IS NULL
                AND user_id IS NOT NULL
              GROUP BY user_id
          )
        """,
        (maintenant,),
    )

    cursor.execute(
        """
        CREATE UNIQUE INDEX IF NOT EXISTS idx_seances_active_user
        ON seances(user_id)
        WHERE date_fin IS NULL
          AND user_id IS NOT NULL
        """
    )

    # --------------------------------------------------------
    # SERIES
    # --------------------------------------------------------

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS series (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            seance_id INTEGER NOT NULL,
            exercice_id INTEGER NOT NULL,
            poids REAL,
            repetitions INTEGER,
            FOREIGN KEY (seance_id) REFERENCES seances (id),
            FOREIGN KEY (exercice_id) REFERENCES exercices (id)
        )
    """)

    # --------------------------------------------------------
    # EXERCICES PRESENTS DANS UNE SEANCE
    # --------------------------------------------------------
    # Sépare la composition de la séance des séries déjà validées.
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS seance_exercices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            seance_id INTEGER NOT NULL,
            exercice_id INTEGER NOT NULL,
            position INTEGER NOT NULL DEFAULT 0,
            date_ajout TEXT NOT NULL,
            UNIQUE(seance_id, exercice_id),
            FOREIGN KEY (seance_id) REFERENCES seances (id) ON DELETE CASCADE,
            FOREIGN KEY (exercice_id) REFERENCES exercices (id)
        )
    """)

    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_seance_exercices_seance
        ON seance_exercices(seance_id, position)
    """)

    # --------------------------------------------------------
    # BIBLIOTHÈQUE GYM
    # --------------------------------------------------------
    # Tous les exercices appartiennent pour l'instant à la catégorie
    # GYM côté application. Le groupe_musculaire reste une information
    # interne utile pour les futures fonctionnalités de recherche/filtre.
    exercices_gym = [
          [
                    "Développé couché",
                    "Pectoraux"
          ],
          [
                    "Développé couché haltères",
                    "Pectoraux"
          ],
          [
                    "Développé incliné barre",
                    "Pectoraux"
          ],
          [
                    "Développé incliné haltères",
                    "Pectoraux"
          ],
          [
                    "Développé décliné barre",
                    "Pectoraux"
          ],
          [
                    "Développé décliné haltères",
                    "Pectoraux"
          ],
          [
                    "Chest press machine",
                    "Pectoraux"
          ],
          [
                    "Chest press convergente",
                    "Pectoraux"
          ],
          [
                    "Développé Hammer Strength",
                    "Pectoraux"
          ],
          [
                    "Écarté haltères",
                    "Pectoraux"
          ],
          [
                    "Écarté incliné haltères",
                    "Pectoraux"
          ],
          [
                    "Écarté décliné haltères",
                    "Pectoraux"
          ],
          [
                    "Pec deck",
                    "Pectoraux"
          ],
          [
                    "Crossover poulie",
                    "Pectoraux"
          ],
          [
                    "Crossover haut vers bas",
                    "Pectoraux"
          ],
          [
                    "Crossover bas vers haut",
                    "Pectoraux"
          ],
          [
                    "Pompes",
                    "Pectoraux"
          ],
          [
                    "Pompes lestées",
                    "Pectoraux"
          ],
          [
                    "Pompes inclinées",
                    "Pectoraux"
          ],
          [
                    "Pompes déclinées",
                    "Pectoraux"
          ],
          [
                    "Dips poitrine",
                    "Pectoraux"
          ],
          [
                    "Tractions pronation",
                    "Dos"
          ],
          [
                    "Tractions supination",
                    "Dos"
          ],
          [
                    "Tractions prise neutre",
                    "Dos"
          ],
          [
                    "Tractions lestées",
                    "Dos"
          ],
          [
                    "Tirage vertical",
                    "Dos"
          ],
          [
                    "Tirage vertical prise large",
                    "Dos"
          ],
          [
                    "Tirage vertical prise serrée",
                    "Dos"
          ],
          [
                    "Tirage vertical supination",
                    "Dos"
          ],
          [
                    "Rowing barre",
                    "Dos"
          ],
          [
                    "Rowing Pendlay",
                    "Dos"
          ],
          [
                    "Rowing T-bar",
                    "Dos"
          ],
          [
                    "Rowing haltère unilatéral",
                    "Dos"
          ],
          [
                    "Rowing machine",
                    "Dos"
          ],
          [
                    "Rowing poulie basse",
                    "Dos"
          ],
          [
                    "Rowing assis",
                    "Dos"
          ],
          [
                    "Rowing poitrine supportée",
                    "Dos"
          ],
          [
                    "Tirage horizontal",
                    "Dos"
          ],
          [
                    "Pullover haltère",
                    "Dos"
          ],
          [
                    "Pullover poulie",
                    "Dos"
          ],
          [
                    "Straight-arm pulldown",
                    "Dos"
          ],
          [
                    "Shrugs barre",
                    "Trapèzes"
          ],
          [
                    "Shrugs haltères",
                    "Trapèzes"
          ],
          [
                    "Shrugs machine",
                    "Trapèzes"
          ],
          [
                    "Développé militaire barre",
                    "Épaules"
          ],
          [
                    "Développé militaire haltères",
                    "Épaules"
          ],
          [
                    "Développé Arnold",
                    "Épaules"
          ],
          [
                    "Shoulder press machine",
                    "Épaules"
          ],
          [
                    "Shoulder press convergente",
                    "Épaules"
          ],
          [
                    "Élévations latérales haltères",
                    "Épaules"
          ],
          [
                    "Élévations latérales poulie",
                    "Épaules"
          ],
          [
                    "Élévations latérales machine",
                    "Épaules"
          ],
          [
                    "Élévations frontales haltères",
                    "Épaules"
          ],
          [
                    "Élévations frontales barre",
                    "Épaules"
          ],
          [
                    "Élévations frontales poulie",
                    "Épaules"
          ],
          [
                    "Oiseau haltères",
                    "Épaules"
          ],
          [
                    "Oiseau machine",
                    "Épaules"
          ],
          [
                    "Reverse pec deck",
                    "Épaules"
          ],
          [
                    "Face pull",
                    "Épaules"
          ],
          [
                    "Cuban press",
                    "Épaules"
          ],
          [
                    "Upright row barre",
                    "Épaules"
          ],
          [
                    "Upright row poulie",
                    "Épaules"
          ],
          [
                    "Curl barre droite",
                    "Biceps"
          ],
          [
                    "Curl barre EZ",
                    "Biceps"
          ],
          [
                    "Curl haltères",
                    "Biceps"
          ],
          [
                    "Curl alterné",
                    "Biceps"
          ],
          [
                    "Curl marteau",
                    "Biceps"
          ],
          [
                    "Curl marteau croisé",
                    "Biceps"
          ],
          [
                    "Curl incliné",
                    "Biceps"
          ],
          [
                    "Curl pupitre",
                    "Biceps"
          ],
          [
                    "Curl pupitre machine",
                    "Biceps"
          ],
          [
                    "Curl concentration",
                    "Biceps"
          ],
          [
                    "Curl câble",
                    "Biceps"
          ],
          [
                    "Curl câble unilatéral",
                    "Biceps"
          ],
          [
                    "Bayesian curl",
                    "Biceps"
          ],
          [
                    "Spider curl",
                    "Biceps"
          ],
          [
                    "Drag curl",
                    "Biceps"
          ],
          [
                    "Reverse curl",
                    "Biceps"
          ],
          [
                    "Zottman curl",
                    "Biceps"
          ],
          [
                    "Extension poulie corde",
                    "Triceps"
          ],
          [
                    "Extension poulie barre",
                    "Triceps"
          ],
          [
                    "Extension poulie prise inversée",
                    "Triceps"
          ],
          [
                    "Extension unilatérale poulie",
                    "Triceps"
          ],
          [
                    "Skull crushers",
                    "Triceps"
          ],
          [
                    "Barre front",
                    "Triceps"
          ],
          [
                    "Extension haltère au-dessus de la tête",
                    "Triceps"
          ],
          [
                    "Extension câble au-dessus de la tête",
                    "Triceps"
          ],
          [
                    "Extension française",
                    "Triceps"
          ],
          [
                    "Kickback haltère",
                    "Triceps"
          ],
          [
                    "Kickback poulie",
                    "Triceps"
          ],
          [
                    "Dips triceps",
                    "Triceps"
          ],
          [
                    "Développé couché prise serrée",
                    "Triceps"
          ],
          [
                    "JM Press",
                    "Triceps"
          ],
          [
                    "Squat barre",
                    "Quadriceps"
          ],
          [
                    "Front squat",
                    "Quadriceps"
          ],
          [
                    "Hack squat",
                    "Quadriceps"
          ],
          [
                    "Hack squat machine",
                    "Quadriceps"
          ],
          [
                    "Leg press",
                    "Quadriceps"
          ],
          [
                    "Leg press horizontale",
                    "Quadriceps"
          ],
          [
                    "Leg press inclinée",
                    "Quadriceps"
          ],
          [
                    "Bulgarian split squat",
                    "Quadriceps"
          ],
          [
                    "Fentes avant",
                    "Quadriceps"
          ],
          [
                    "Fentes arrière",
                    "Quadriceps"
          ],
          [
                    "Fentes marchées",
                    "Quadriceps"
          ],
          [
                    "Fentes haltères",
                    "Quadriceps"
          ],
          [
                    "Fentes barre",
                    "Quadriceps"
          ],
          [
                    "Step-up",
                    "Quadriceps"
          ],
          [
                    "Sissy squat",
                    "Quadriceps"
          ],
          [
                    "Leg extension",
                    "Quadriceps"
          ],
          [
                    "Spanish squat",
                    "Quadriceps"
          ],
          [
                    "Belt squat",
                    "Quadriceps"
          ],
          [
                    "Goblet squat",
                    "Quadriceps"
          ],
          [
                    "Romanian deadlift",
                    "Ischio-jambiers"
          ],
          [
                    "Romanian deadlift haltères",
                    "Ischio-jambiers"
          ],
          [
                    "Soulevé de terre jambes tendues",
                    "Ischio-jambiers"
          ],
          [
                    "Leg curl allongé",
                    "Ischio-jambiers"
          ],
          [
                    "Leg curl assis",
                    "Ischio-jambiers"
          ],
          [
                    "Leg curl debout",
                    "Ischio-jambiers"
          ],
          [
                    "Nordic curl",
                    "Ischio-jambiers"
          ],
          [
                    "Glute ham raise",
                    "Ischio-jambiers"
          ],
          [
                    "Good morning",
                    "Ischio-jambiers"
          ],
          [
                    "Kettlebell swing",
                    "Ischio-jambiers"
          ],
          [
                    "Hip thrust barre",
                    "Fessiers"
          ],
          [
                    "Hip thrust machine",
                    "Fessiers"
          ],
          [
                    "Hip thrust unilatéral",
                    "Fessiers"
          ],
          [
                    "Glute bridge",
                    "Fessiers"
          ],
          [
                    "Glute bridge lesté",
                    "Fessiers"
          ],
          [
                    "Cable kickback",
                    "Fessiers"
          ],
          [
                    "Kickback machine",
                    "Fessiers"
          ],
          [
                    "Abduction machine",
                    "Fessiers"
          ],
          [
                    "Abduction poulie",
                    "Fessiers"
          ],
          [
                    "Frog pumps",
                    "Fessiers"
          ],
          [
                    "Step-up haut",
                    "Fessiers"
          ],
          [
                    "Sumo squat",
                    "Fessiers"
          ],
          [
                    "Standing calf raise",
                    "Mollets"
          ],
          [
                    "Seated calf raise",
                    "Mollets"
          ],
          [
                    "Calf raise à la presse",
                    "Mollets"
          ],
          [
                    "Calf raise machine",
                    "Mollets"
          ],
          [
                    "Calf raise unilatéral",
                    "Mollets"
          ],
          [
                    "Donkey calf raise",
                    "Mollets"
          ],
          [
                    "Tibialis raise",
                    "Mollets"
          ],
          [
                    "Crunch",
                    "Abdominaux"
          ],
          [
                    "Crunch lesté",
                    "Abdominaux"
          ],
          [
                    "Crunch poulie",
                    "Abdominaux"
          ],
          [
                    "Crunch machine",
                    "Abdominaux"
          ],
          [
                    "Sit-up",
                    "Abdominaux"
          ],
          [
                    "Sit-up lesté",
                    "Abdominaux"
          ],
          [
                    "Reverse crunch",
                    "Abdominaux"
          ],
          [
                    "Hanging leg raise",
                    "Abdominaux"
          ],
          [
                    "Hanging knee raise",
                    "Abdominaux"
          ],
          [
                    "Leg raise au sol",
                    "Abdominaux"
          ],
          [
                    "Leg raise chaise romaine",
                    "Abdominaux"
          ],
          [
                    "Ab wheel",
                    "Abdominaux"
          ],
          [
                    "Planche",
                    "Abdominaux"
          ],
          [
                    "Side plank",
                    "Abdominaux"
          ],
          [
                    "Mountain climbers",
                    "Abdominaux"
          ],
          [
                    "Russian twist",
                    "Abdominaux"
          ],
          [
                    "Russian twist lesté",
                    "Abdominaux"
          ],
          [
                    "Bicycle crunch",
                    "Abdominaux"
          ],
          [
                    "Dead bug",
                    "Abdominaux"
          ],
          [
                    "Pallof press",
                    "Abdominaux"
          ],
          [
                    "Woodchopper poulie",
                    "Abdominaux"
          ],
          [
                    "Cable rotation",
                    "Abdominaux"
          ],
          [
                    "V-up",
                    "Abdominaux"
          ],
          [
                    "L-sit",
                    "Abdominaux"
          ],
          [
                    "Wrist curl",
                    "Avant-bras"
          ],
          [
                    "Reverse wrist curl",
                    "Avant-bras"
          ],
          [
                    "Farmer's walk",
                    "Avant-bras"
          ],
          [
                    "Plate pinch",
                    "Avant-bras"
          ],
          [
                    "Dead hang",
                    "Avant-bras"
          ],
          [
                    "Grip trainer",
                    "Avant-bras"
          ],
          [
                    "Soulevé de terre",
                    "Full body"
          ],
          [
                    "Sumo deadlift",
                    "Full body"
          ],
          [
                    "Trap bar deadlift",
                    "Full body"
          ],
          [
                    "Clean",
                    "Full body"
          ],
          [
                    "Power clean",
                    "Full body"
          ],
          [
                    "Clean & press",
                    "Full body"
          ],
          [
                    "Snatch",
                    "Full body"
          ],
          [
                    "Kettlebell clean",
                    "Full body"
          ],
          [
                    "Kettlebell snatch",
                    "Full body"
          ],
          [
                    "Turkish get-up",
                    "Full body"
          ],
          [
                    "Thruster",
                    "Full body"
          ],
          [
                    "Dumbbell clean",
                    "Full body"
          ],
          [
                    "Dumbbell snatch",
                    "Full body"
          ],
          [
                    "Man makers",
                    "Full body"
          ]
]

    # --------------------------------------------------------
    # BIBLIOTHÈQUE CALISTHENICS
    # --------------------------------------------------------
    # Bibliothèque large de mouvements au poids du corps, statiques,
    # skills et progressions. Les exercices déjà présents dans GYM
    # restent dans GYM même si un mouvement similaire existe ici.
    exercices_calisthenics = [
        ("Pompes", "Pectoraux"),
        ("Pompes diamant", "Pectoraux"),
        ("Pompes larges", "Pectoraux"),
        ("Pompes serrées", "Pectoraux"),
        ("Pompes déclinées", "Pectoraux"),
        ("Pompes inclinées", "Pectoraux"),
        ("Pompes archer", "Pectoraux"),
        ("Pompes pseudo-planche", "Pectoraux"),
        ("Pompes hindoues", "Pectoraux"),
        ("Pompes dive bomber", "Pectoraux"),
        ("Pompes explosives", "Pectoraux"),
        ("Clap push-ups", "Pectoraux"),
        ("One-arm push-up", "Pectoraux"),
        ("One-arm push-up assistée", "Pectoraux"),
        ("Dips", "Triceps"),
        ("Dips lestés", "Triceps"),
        ("Dips sur banc", "Triceps"),
        ("Bench dips", "Triceps"),
        ("Extensions triceps au poids du corps", "Triceps"),
        ("Tractions pronation", "Dos"),
        ("Tractions supination", "Dos"),
        ("Tractions prise neutre", "Dos"),
        ("Tractions larges", "Dos"),
        ("Tractions serrées", "Dos"),
        ("Tractions archer", "Dos"),
        ("Tractions explosives", "Dos"),
        ("Chest-to-bar pull-up", "Dos"),
        ("Commando pull-up", "Dos"),
        ("Typewriter pull-up", "Dos"),
        ("Muscle-up", "Dos"),
        ("Muscle-up strict", "Dos"),
        ("Muscle-up explosif", "Dos"),
        ("Australian pull-up", "Dos"),
        ("Australian pull-up pieds surélevés", "Dos"),
        ("Scapular pull-up", "Dos"),
        ("Dead hang", "Dos"),
        ("Active hang", "Dos"),
        ("Skin the cat", "Épaules"),
        ("Front lever tuck", "Dos"),
        ("Advanced tuck front lever", "Dos"),
        ("Straddle front lever", "Dos"),
        ("Front lever", "Dos"),
        ("Front lever raises", "Dos"),
        ("Front lever pulls", "Dos"),
        ("Back lever tuck", "Dos"),
        ("Advanced tuck back lever", "Dos"),
        ("Straddle back lever", "Dos"),
        ("Back lever", "Dos"),
        ("Handstand", "Épaules"),
        ("Handstand hold", "Épaules"),
        ("Wall handstand", "Épaules"),
        ("Handstand shoulder taps", "Épaules"),
        ("Handstand push-up", "Épaules"),
        ("Handstand push-up assisté", "Épaules"),
        ("Pike push-up", "Épaules"),
        ("Elevated pike push-up", "Épaules"),
        ("Pseudo planche lean", "Épaules"),
        ("Planche tuck", "Épaules"),
        ("Advanced tuck planche", "Épaules"),
        ("Straddle planche", "Épaules"),
        ("Planche", "Épaules"),
        ("Planche lean", "Épaules"),
        ("L-sit", "Abdominaux"),
        ("Tuck L-sit", "Abdominaux"),
        ("Advanced tuck L-sit", "Abdominaux"),
        ("L-sit raises", "Abdominaux"),
        ("V-sit", "Abdominaux"),
        ("V-sit progression", "Abdominaux"),
        ("Hanging knee raises", "Abdominaux"),
        ("Hanging leg raises", "Abdominaux"),
        ("Toes-to-bar", "Abdominaux"),
        ("Strict toes-to-bar", "Abdominaux"),
        ("Knees-to-elbows", "Abdominaux"),
        ("Dragon flag", "Abdominaux"),
        ("Dragon flag négatif", "Abdominaux"),
        ("Hollow body hold", "Abdominaux"),
        ("Hollow rocks", "Abdominaux"),
        ("Arch body hold", "Abdominaux"),
        ("Arch rocks", "Abdominaux"),
        ("Plank", "Abdominaux"),
        ("Side plank", "Abdominaux"),
        ("RKC plank", "Abdominaux"),
        ("Reverse plank", "Abdominaux"),
        ("Mountain climbers", "Abdominaux"),
        ("Pistol squat", "Jambes"),
        ("Pistol squat assisté", "Jambes"),
        ("Shrimp squat", "Jambes"),
        ("Cossack squat", "Jambes"),
        ("Sissy squat", "Jambes"),
        ("Squat au poids du corps", "Jambes"),
        ("Squat jump", "Jambes"),
        ("Split squat", "Jambes"),
        ("Bulgarian split squat", "Jambes"),
        ("Fentes avant", "Jambes"),
        ("Fentes arrière", "Jambes"),
        ("Fentes marchées", "Jambes"),
        ("Nordic hamstring curl", "Ischio-jambiers"),
        ("Nordic curl assisté", "Ischio-jambiers"),
        ("Glute bridge", "Fessiers"),
        ("Single-leg glute bridge", "Fessiers"),
        ("Hip thrust au poids du corps", "Fessiers"),
        ("Single-leg calf raise", "Mollets"),
        ("Calf raise", "Mollets"),
        ("Box jump", "Jambes"),
        ("Broad jump", "Jambes"),
        ("Burpees", "Full body"),
        ("Burpee pull-up", "Full body"),
        ("Muscle-up transition", "Full body"),
        ("Handstand kick-up", "Épaules"),
        ("Handstand walk", "Épaules"),
        ("Handstand press", "Épaules"),
        ("Press to handstand", "Épaules"),
        ("Tuck press to handstand", "Épaules"),
        ("Human flag", "Abdominaux"),
        ("Human flag tuck", "Abdominaux"),
        ("Human flag progression", "Abdominaux"),
        ("One-arm pull-up progression", "Dos"),
        ("One-arm pull-up assistée", "Dos"),
        ("One-arm chin-up progression", "Dos"),
        ("Impossible dip", "Triceps"),
        ("Korean dip", "Triceps"),
        ("Tiger bend", "Triceps"),
        ("90 degree hold", "Épaules"),
        ("Maltese lean", "Épaules"),
        ("Maltese progression", "Épaules"),
        ("Victorian progression", "Dos"),
        ("Inverted hang", "Dos"),
        ("Hanging windshield wipers", "Abdominaux"),
        ("Windshield wipers", "Abdominaux"),
        ("Bar L-sit", "Abdominaux"),
        ("Ring L-sit", "Abdominaux"),
        ("Ring push-up", "Pectoraux"),
        ("Ring dip", "Triceps"),
        ("Ring pull-up", "Dos"),
        ("Ring muscle-up", "Dos"),
        ("Ring row", "Dos"),
        ("Ring support hold", "Épaules"),
        ("Ring push-up archer", "Pectoraux"),
        ("Support hold", "Épaules"),
        ("Top support", "Épaules"),
        ("Tuck hold", "Abdominaux"),
        ("Compression hold", "Abdominaux"),
        ("Seated leg lift", "Abdominaux"),
        ("Reverse Nordic curl", "Quadriceps"),
        ("Calf raise unilatéral", "Mollets"),
        ("Wall sit", "Jambes"),
        ("Bear crawl", "Full body"),
        ("Crab walk", "Full body"),
        ("Inchworm", "Full body"),
        ("Spiderman push-up", "Pectoraux"),
        ("Hindu squat", "Jambes"),
        ("Jumping lunges", "Jambes"),
    ]

    # Synchronisation du catalogue : les lignes historiques restent disponibles
    # pour l'historique, mais seules les lignes du catalogue canonique sont actives.
    cursor.execute("UPDATE exercices SET actif = 0")

    for nom, groupe in exercices_gym:
        existe = cursor.execute(
            "SELECT id FROM exercices WHERE nom = ? AND categorie = 'gym'",
            (nom,),
        ).fetchone()

        if existe:
            cursor.execute(
                """
                UPDATE exercices
                SET groupe_musculaire = ?, categorie = 'gym', actif = 1
                WHERE id = ?
                """,
                (groupe, existe[0]),
            )
        else:
            cursor.execute(
                """
                INSERT INTO exercices
                (nom, groupe_musculaire, categorie, actif)
                VALUES (?, ?, 'gym', 1)
                """,
                (nom, groupe),
            )

    # Les anciennes lignes sans catégorie sont conservées pour l'historique
    # mais ne sont plus proposées dans le catalogue actif.
    cursor.execute(
        "UPDATE exercices SET categorie = 'gym' WHERE categorie IS NULL OR categorie = ''"
    )

    for nom, groupe in exercices_calisthenics:
        existe = cursor.execute(
            "SELECT id FROM exercices WHERE nom = ? AND categorie = 'calisthenics'",
            (nom,),
        ).fetchone()

        if existe:
            cursor.execute(
                """
                UPDATE exercices
                SET groupe_musculaire = ?, categorie = 'calisthenics', actif = 1
                WHERE id = ?
                """,
                (groupe, existe[0]),
            )
        else:
            cursor.execute(
                """
                INSERT INTO exercices
                (nom, groupe_musculaire, categorie, actif)
                VALUES (?, ?, 'calisthenics', 1)
                """,
                (nom, groupe),
            )

    conn.commit()
    conn.close()


assurer_base()


# ============================================================
# AUTH - OUTILS EMAIL ET SUPPRESSION DE COMPTE
# ============================================================

def creer_token_action(conn, user_id, purpose, duree):
    token = secrets.token_urlsafe(32)
    maintenant = datetime.now()
    conn.execute(
        """
        INSERT INTO auth_action_tokens
        (token_hash, user_id, purpose, date_creation, date_expiration)
        VALUES (?, ?, ?, ?, ?)
        """,
        (
            hash_token(token),
            user_id,
            purpose,
            maintenant.isoformat(),
            (maintenant + duree).isoformat(),
        ),
    )
    return token


def autoriser_envoi_email(conn, email):
    maintenant = datetime.now()
    # ProxyFix trusts exactly the final X-Forwarded-For hop added by Render.
    # Never use access_route[0]: it can be supplied by the client and spoofed.
    ip_client = request.remote_addr
    clefs = [
        ("email:" + email, 3),
        ("ip:" + (ip_client or "inconnue"), 20),
    ]
    empreintes = [(hash_token(cle), limite) for cle, limite in clefs]
    limites = {}

    for empreinte, maximum in empreintes:
        ligne = conn.execute(
            """
            SELECT window_start, request_count
            FROM auth_mail_limits
            WHERE key_hash = ?
            """,
            (empreinte,),
        ).fetchone()
        fenetre_active = (
            ligne
            and datetime.fromisoformat(ligne["window_start"])
            > maintenant - timedelta(hours=1)
        )
        nombre = ligne["request_count"] if fenetre_active else 0
        if nombre >= maximum:
            return False
        limites[empreinte] = (
            ligne["window_start"] if fenetre_active else maintenant.isoformat(),
            nombre + 1,
        )

    for empreinte, (debut, nombre) in limites.items():
        conn.execute(
            """
            INSERT INTO auth_mail_limits (key_hash, window_start, request_count)
            VALUES (?, ?, ?)
            ON CONFLICT(key_hash) DO UPDATE SET
                window_start = excluded.window_start,
                request_count = excluded.request_count
            """,
            (empreinte, debut, nombre),
        )
    return True


def autoriser_tentative_connexion(email):
    """Limite les échecs à 10 par couple e-mail/IP et 60 par IP sur 15 min."""
    maintenant = datetime.now()
    ip_client = request.remote_addr or "inconnue"
    clefs = (
        (hash_token("login:email_ip:" + email + ":" + ip_client), 10),
        (hash_token("login:ip:" + ip_client), 60),
    )
    conn = get_db()
    try:
        # Verrou transactionnel commun SQLite/PostgreSQL : les compteurs ne
        # peuvent pas être dépassés par deux requêtes concurrentes.
        conn.execute("BEGIN IMMEDIATE")
        compteurs = []
        for empreinte, maximum in clefs:
            ligne = conn.execute(
                "SELECT window_start, request_count FROM auth_login_limits "
                "WHERE key_hash = ?",
                (empreinte,),
            ).fetchone()
            fenetre_active = (
                ligne is not None
                and datetime.fromisoformat(ligne["window_start"])
                > maintenant - timedelta(minutes=15)
            )
            nombre = ligne["request_count"] if fenetre_active else 0
            if nombre >= maximum:
                conn.rollback()
                return False
            compteurs.append((
                empreinte,
                ligne["window_start"] if fenetre_active else maintenant.isoformat(),
                nombre + 1,
            ))

        for empreinte, debut, nombre in compteurs:
            conn.execute(
                """
                INSERT INTO auth_login_limits (key_hash, window_start, request_count)
                VALUES (?, ?, ?)
                ON CONFLICT(key_hash) DO UPDATE SET
                    window_start = excluded.window_start,
                    request_count = excluded.request_count
                """,
                (empreinte, debut, nombre),
            )
        conn.commit()
        return True
    finally:
        conn.close()


def effacer_limite_connexion_reussie(email):
    """Réinitialise le compteur propre à ce compte/IP après authentification."""
    ip_client = request.remote_addr or "inconnue"
    empreinte = hash_token("login:email_ip:" + email + ":" + ip_client)
    conn = get_db()
    try:
        conn.execute(
            "DELETE FROM auth_login_limits WHERE key_hash = ?",
            (empreinte,),
        )
        conn.commit()
    finally:
        conn.close()


def envoyer_email_action(destinataire, sujet, message, chemin, token):
    if app.config.get("TESTING"):
        base_url = os.getenv(
            "LIFTELY_PUBLIC_BASE_URL",
            request.url_root.rstrip("/"),
        ).rstrip("/")
        url_action = (
            base_url + chemin + "#"
            + urlencode({"token": token})
        )
        app.config.setdefault("TEST_EMAIL_OUTBOX", []).append({
            "to": destinataire,
            "subject": sujet,
            "body": message + "\n\n" + url_action,
        })
        return True

    base_url = os.getenv("LIFTELY_PUBLIC_BASE_URL", "").strip().rstrip("/")
    sender = os.getenv("LIFTELY_EMAIL_FROM", "").strip()
    brevo_api_key = os.getenv("LIFTELY_BREVO_API_KEY", "").strip()

    if not base_url.startswith("https://") or not sender:
        app.logger.error(
            "Email action unavailable for %s: HTTPS base URL and sender are required.",
            chemin,
        )
        return False

    url_action = base_url + chemin + "#" + urlencode({"token": token})
    contenu = message + "\n\n" + url_action

    # Brevo API uses HTTPS, which works on Render Free where outbound SMTP
    # ports are blocked. Keep SMTP as a fallback for other hosting providers.
    if brevo_api_key:
        try:
            import json
            from urllib.request import Request, urlopen
            from urllib.error import HTTPError, URLError

            payload = {
                "sender": {
                    "name": os.getenv("LIFTELY_EMAIL_SENDER_NAME", "LIFTELY").strip()
                    or "LIFTELY",
                    "email": sender,
                },
                "to": [{"email": destinataire}],
                "subject": sujet,
                "textContent": contenu,
            }
            req = Request(
                "https://api.brevo.com/v3/smtp/email",
                data=json.dumps(payload).encode("utf-8"),
                headers={
                    "accept": "application/json",
                    "api-key": brevo_api_key,
                    "content-type": "application/json",
                },
                method="POST",
            )
            with urlopen(req, timeout=15) as response:
                if 200 <= response.status < 300:
                    app.logger.info(
                        "Brevo accepted transactional email for %s (HTTP %s).",
                        chemin,
                        response.status,
                    )
                    return True
                app.logger.error(
                    "Brevo returned unexpected HTTP status %s for email action %s.",
                    response.status,
                    chemin,
                )
                return False
        except HTTPError as exc:
            # Do not log request headers or the API key.
            app.logger.error(
                "Brevo rejected email action %s (HTTP %s).",
                chemin,
                exc.code,
            )
            return False
        except (URLError, OSError, ValueError) as exc:
            app.logger.error(
                "Brevo email action %s failed due to %s.",
                chemin,
                type(exc).__name__,
            )
            return False

    smtp_host = os.getenv("LIFTELY_SMTP_HOST", "").strip()
    if not smtp_host:
        app.logger.error(
            "Email action unavailable for %s: configure LIFTELY_BREVO_API_KEY or SMTP.",
            chemin,
        )
        return False

    try:
        email = EmailMessage()
        email["Subject"] = sujet
        email["From"] = sender
        email["To"] = destinataire
        email.set_content(contenu)

        port = int(os.getenv("LIFTELY_SMTP_PORT", "587"))
        username = os.getenv("LIFTELY_SMTP_USERNAME", "").strip()
        password = os.getenv("LIFTELY_SMTP_PASSWORD", "")
        mode_ssl = os.getenv("LIFTELY_SMTP_USE_SSL", "").lower() in {
            "1", "true", "yes",
        }
        if mode_ssl:
            with smtplib.SMTP_SSL(
                smtp_host,
                port,
                timeout=15,
                context=ssl.create_default_context(),
            ) as serveur:
                if username:
                    serveur.login(username, password)
                serveur.send_message(email)
        else:
            with smtplib.SMTP(smtp_host, port, timeout=15) as serveur:
                serveur.ehlo()
                serveur.starttls(context=ssl.create_default_context())
                serveur.ehlo()
                if username:
                    serveur.login(username, password)
                serveur.send_message(email)
        app.logger.info("SMTP accepted transactional email for %s.", chemin)
        return True
    except (OSError, smtplib.SMTPException, ValueError) as exc:
        app.logger.error(
            "SMTP email action %s failed due to %s.",
            chemin,
            type(exc).__name__,
        )
        return False


def supprimer_donnees_compte(conn, user_id):
    if not conn.in_transaction:
        conn.execute("BEGIN IMMEDIATE")
    compte = conn.execute(
        "SELECT email FROM users WHERE id = ?",
        (user_id,),
    ).fetchone()
    if compte:
        # Effacer aussi l’empreinte d’e-mail utilisée par le limiteur ; les
        # empreintes d’IP partagées expirent seules au bout de 24 heures.
        conn.execute(
            "DELETE FROM auth_mail_limits WHERE key_hash = ?",
            (hash_token("email:" + compte["email"]),),
        )
    conn.execute(
        """
        DELETE FROM template_exercices
        WHERE template_id IN (
            SELECT id FROM templates WHERE user_id = ?
        )
        """,
        (user_id,),
    )
    conn.execute("DELETE FROM templates WHERE user_id = ?", (user_id,))
    conn.execute(
        """
        DELETE FROM series
        WHERE seance_id IN (SELECT id FROM seances WHERE user_id = ?)
        """,
        (user_id,),
    )
    conn.execute(
        """
        DELETE FROM seance_exercices
        WHERE seance_id IN (SELECT id FROM seances WHERE user_id = ?)
        """,
        (user_id,),
    )
    conn.execute("DELETE FROM seances WHERE user_id = ?", (user_id,))
    conn.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))
    conn.execute(
        "DELETE FROM auth_action_tokens WHERE user_id = ?",
        (user_id,),
    )
    conn.execute("DELETE FROM users WHERE id = ?", (user_id,))


def page_publique(chemin_template):
    return render_template(chemin_template)


@app.get("/auth/data-export")
def exporter_donnees_compte():
    """Return a portable JSON copy of the authenticated user's app data."""
    user = get_user_from_request()
    if not user:
        return utilisateur_non_connecte()

    conn = get_db()
    try:
        compte = conn.execute(
            """
            SELECT id, nom, email, date_creation, email_verified_at
            FROM users WHERE id = ?
            """,
            (user["id"],),
        ).fetchone()
        if not compte:
            return jsonify({"error": "Compte introuvable"}), 404

        seances = conn.execute(
            """
            SELECT id, date_debut, date_fin
            FROM seances
            WHERE user_id = ?
            ORDER BY date_debut ASC, id ASC
            """,
            (user["id"],),
        ).fetchall()

        export_seances = []
        for seance in seances:
            exercices = conn.execute(
                """
                SELECT
                    seance_exercices.exercice_id,
                    exercices.nom AS exercice_nom,
                    seance_exercices.position
                FROM seance_exercices
                JOIN exercices ON exercices.id = seance_exercices.exercice_id
                WHERE seance_exercices.seance_id = ?
                ORDER BY seance_exercices.position ASC, seance_exercices.id ASC
                """,
                (seance["id"],),
            ).fetchall()
            series = conn.execute(
                """
                SELECT
                    series.id,
                    series.exercice_id,
                    exercices.nom AS exercice_nom,
                    series.poids,
                    series.repetitions
                FROM series
                JOIN exercices ON exercices.id = series.exercice_id
                WHERE series.seance_id = ?
                ORDER BY series.id ASC
                """,
                (seance["id"],),
            ).fetchall()
            export_seances.append({
                "id": seance["id"],
                "date_debut": seance["date_debut"],
                "date_fin": seance["date_fin"],
                "exercices": [dict(item) for item in exercices],
                "series": [dict(item) for item in series],
            })

        templates = conn.execute(
            """
            SELECT id, nom, date_creation, date_modification
            FROM templates
            WHERE user_id = ?
            ORDER BY id ASC
            """,
            (user["id"],),
        ).fetchall()
        export_templates = []
        for template in templates:
            exercices = conn.execute(
                """
                SELECT
                    template_exercices.exercice_id,
                    exercices.nom AS exercice_nom,
                    template_exercices.position
                FROM template_exercices
                JOIN exercices ON exercices.id = template_exercices.exercice_id
                WHERE template_exercices.template_id = ?
                ORDER BY template_exercices.position ASC, template_exercices.id ASC
                """,
                (template["id"],),
            ).fetchall()
            export_templates.append({
                "id": template["id"],
                "nom": template["nom"],
                "date_creation": template["date_creation"],
                "date_modification": template["date_modification"],
                "exercices": [dict(item) for item in exercices],
            })

        response = jsonify({
            "format": "LIFTELY data export",
            "version": 1,
            "exported_at": datetime.now().isoformat() + "Z",
            "account": dict(compte),
            "workouts": export_seances,
            "templates": export_templates,
        })
        response.headers["Cache-Control"] = "no-store, private"
        response.headers["Pragma"] = "no-cache"
        response.headers["Content-Disposition"] = 'attachment; filename="liftely-data-export.json"'
        return response
    finally:
        conn.close()


@app.get("/privacy")
def privacy_policy():
    champs = {
        "responsable": os.getenv("LIFTELY_DATA_CONTROLLER", "").strip(),
        "adresse": os.getenv("LIFTELY_DATA_CONTROLLER_ADDRESS", "").strip(),
        "contact": os.getenv("LIFTELY_PRIVACY_CONTACT", "").strip(),
        "region": os.getenv("LIFTELY_HOSTING_REGION", "").strip(),
        "hebergeur": os.getenv("LIFTELY_HOSTING_PROVIDER", "Render").strip(),
        "email_provider": os.getenv("LIFTELY_EMAIL_PROVIDER", "").strip(),
        "retention_sauvegarde": os.getenv(
            "LIFTELY_BACKUP_RETENTION",
            "Archives PostgreSQL chiffrées GitHub Actions : 7 jours après création ; Supabase Free ne fournit pas de sauvegardes gérées téléchargeables.",
        ).strip(),
        "retention_logs": os.getenv(
            "LIFTELY_LOG_RETENTION",
            "Render : durée liée au plan du workspace (Hobby 7 jours, Pro 14 jours, Scale/Enterprise 30 jours ; plan du workspace à confirmer) ; journaux Supabase Free : 1 jour (susceptible de tomber à 1 heure en état dégradé) ; empreintes anti-abus applicatives : 24 heures.",
        ).strip(),
    }
    privacy_approved = os.getenv("LIFTELY_PRIVACY_APPROVED", "").strip().lower() == "true"
    manquants = [
        libelle
        for cle, libelle in (
            ("responsable", "nom légal du responsable"),
            ("adresse", "adresse postale"),
            ("contact", "e-mail de contact confidentialité"),
            ("region", "région d’hébergement"),
            ("email_provider", "fournisseur d’e-mails"),
            ("retention_sauvegarde", "durée de conservation des sauvegardes"),
            ("retention_logs", "durée de conservation des journaux techniques"),
        )
        if not champs[cle]
    ]
    if not privacy_approved:
        manquants.append("validation finale du responsable (LIFTELY_PRIVACY_APPROVED=true)")
    return render_template(
        "privacy.html",
        **champs,
        configuration_incomplete=bool(manquants),
        champs_manquants=manquants,
    )


@app.get("/account-deletion")
def account_deletion_page():
    return page_publique("account_deletion.html")


@app.get("/email/verify")
def verification_email_page():
    return page_publique("verify_email.html")


@app.get("/email/reset-password")
def reinitialisation_mot_de_passe_page():
    return page_publique("reset_password.html")


@app.get("/email/delete-account")
def confirmation_suppression_page():
    return page_publique("confirm_account_deletion.html")


# ============================================================
# AUTH - CREATION ET VERIFICATION DE COMPTE
# ============================================================

@app.route("/auth/register", methods=["POST"])
def register():
    data = request.get_json(silent=True) or {}
    nom = str(data.get("nom", "")).strip()
    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", ""))

    if not nom:
        return jsonify({"error": "Le nom est obligatoire"}), 400
    if len(nom) > 100:
        return jsonify({"error": "Le nom est trop long"}), 400
    if not email or not email_valide(email):
        return jsonify({"error": "Adresse email invalide"}), 400
    if len(password) < 15:
        return jsonify({
            "error": "Le mot de passe doit contenir au moins 15 caractères"
        }), 400
    if len(password) > 256:
        return jsonify({"error": "Le mot de passe est trop long"}), 400

    conn = get_db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        utilisateur_existant = conn.execute(
            "SELECT id FROM users WHERE email = ?",
            (email,),
        ).fetchone()
        if utilisateur_existant:
            conn.rollback()
            return jsonify({
                "error": "Cette adresse email est déjà utilisée"
            }), 409

        if not autoriser_envoi_email(conn, email):
            conn.rollback()
            return jsonify({
                "error": "Trop de demandes. Réessayez plus tard.",
                "code": "email_rate_limited",
            }), 429

        date_creation = datetime.now().isoformat()
        cursor = conn.execute(
            """
            INSERT INTO users
            (nom, email, password_hash, date_creation, email_verified_at)
            VALUES (?, ?, ?, ?, NULL)
            """,
            (nom, email, hash_password(password), date_creation),
        )
        user_id = cursor.lastrowid
        token = creer_token_action(
            conn,
            user_id,
            "verify_email",
            timedelta(hours=EMAIL_VERIFICATION_TTL_HOURS),
        )
        conn.commit()
    except INTEGRITY_ERRORS:
        conn.rollback()
        return jsonify({
            "error": "Cette adresse email est déjà utilisée"
        }), 409
    finally:
        conn.close()

    sent = envoyer_email_action(
        email,
        "Confirme ton adresse e-mail LIFTELY",
        (
            "Bonjour " + nom + ",\n\n"
            "Confirme ton adresse e-mail pour activer ton compte LIFTELY. "
            "Ce lien expire dans 48 heures."
        ),
        "/email/verify",
        token,
    )
    if not sent:
        return jsonify({
            "error": "Le compte a été créé, mais l’e-mail de confirmation "
                     "n’a pas pu être envoyé. Demande un nouvel e-mail.",
            "code": "email_delivery_failed",
        }), 503
    return jsonify({
        "message": "Compte créé. Consulte ta boîte e-mail pour le confirmer."
    }), 201


@app.post("/auth/verify-email-request")
def demander_verification_email():
    data = request.get_json(silent=True) or {}
    email = str(data.get("email", "")).strip().lower()
    conn = get_db()
    token = None
    nom = ""
    try:
        conn.execute("BEGIN IMMEDIATE")
        if email_valide(email):
            user = conn.execute(
                """
                SELECT id, nom FROM users
                WHERE email = ? AND email_verified_at IS NULL
                """,
                (email,),
            ).fetchone()
        else:
            user = None

        if user and autoriser_envoi_email(conn, email):
            nom = user["nom"]
            token = creer_token_action(
                conn,
                user["id"],
                "verify_email",
                timedelta(hours=EMAIL_VERIFICATION_TTL_HOURS),
            )
            conn.commit()
        else:
            conn.rollback()
    finally:
        conn.close()

    if token:
        envoyer_email_action(
            email,
            "Confirme ton adresse e-mail LIFTELY",
            (
                "Bonjour " + nom + ",\n\n"
                "Confirme ton adresse e-mail pour activer ton compte. "
                "Ce lien expire dans 48 heures."
            ),
            "/email/verify",
            token,
        )
    return jsonify({
        "message": "Si le compte peut recevoir un e-mail, un lien va être envoyé."
    }), 202


@app.post("/auth/verify-email")
def verifier_email():
    data = request.get_json(silent=True) or {}
    token = str(data.get("token", "")).strip()
    if not token:
        return jsonify({"error": "Lien invalide ou expiré."}), 400

    maintenant = datetime.now().isoformat()
    conn = get_db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        action = conn.execute(
            """
            SELECT user_id FROM auth_action_tokens
            WHERE token_hash = ?
              AND purpose = 'verify_email'
              AND date_utilisation IS NULL
              AND date_expiration > ?
            """,
            (hash_token(token), maintenant),
        ).fetchone()
        if not action:
            conn.rollback()
            return jsonify({"error": "Lien invalide ou expiré."}), 400

        conn.execute(
            "UPDATE users SET email_verified_at = COALESCE(email_verified_at, ?) "
            "WHERE id = ?",
            (maintenant, action["user_id"]),
        )
        conn.execute(
            "UPDATE auth_action_tokens SET date_utilisation = ? "
            "WHERE user_id = ? AND purpose = 'verify_email' "
            "AND date_utilisation IS NULL",
            (maintenant, action["user_id"]),
        )
        conn.commit()
    finally:
        conn.close()
    return jsonify({"message": "Adresse e-mail confirmée."})


# ============================================================
# AUTH - CONNEXION
# ============================================================

@app.route("/auth/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}
    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", ""))

    if not email or not password:
        return jsonify({"error": "Email et mot de passe obligatoires"}), 400
    if len(email) > 254 or len(password) > 256:
        return jsonify({"error": "Identifiants trop longs"}), 400

    if not autoriser_tentative_connexion(email):
        response = jsonify({
            "error": "Trop de tentatives de connexion. Réessayez dans 15 minutes.",
            "code": "login_rate_limited",
        })
        response.status_code = 429
        response.headers["Retry-After"] = "900"
        return response

    conn = get_db()
    user = conn.execute(
        """
        SELECT id, nom, email, password_hash, date_creation, email_verified_at
        FROM users
        WHERE email = ?
        """,
        (email,),
    ).fetchone()

    if not user or not verify_password(password, user["password_hash"]):
        conn.close()
        return jsonify({
            "error": "Email ou mot de passe incorrect",
            "code": "invalid_credentials",
        }), 401
    if not user["email_verified_at"]:
        conn.close()
        return jsonify({
            "error": "Confirme ton adresse e-mail avant de te connecter.",
            "code": "email_not_verified",
        }), 403

    # Migration transparente : anciens hashes PBKDF2 vers Argon2id.
    if password_hash_needs_upgrade(user["password_hash"]):
        conn.execute(
            "UPDATE users SET password_hash = ? WHERE id = ?",
            (hash_password(password), user["id"]),
        )

    conn.commit()
    effacer_limite_connexion_reussie(email)
    token = secrets.token_urlsafe(32)
    token_hash = hash_token(token)
    date_creation = datetime.now().isoformat()
    date_expiration = (
        datetime.now() + timedelta(days=SESSION_DURATION_DAYS)
    ).isoformat()
    conn.execute(
        """
        INSERT INTO sessions
        (token_hash, user_id, date_creation, date_expiration)
        VALUES (?, ?, ?, ?)
        """,
        (token_hash, user["id"], date_creation, date_expiration),
    )
    conn.commit()
    conn.close()

    return jsonify({
        "message": "Connexion réussie",
        "token": token,
        "user": {
            "id": user["id"],
            "nom": user["nom"],
            "email": user["email"],
            "date_creation": user["date_creation"],
        },
    })


@app.post("/auth/password-reset-request")
def demander_reinitialisation_mot_de_passe():
    data = request.get_json(silent=True) or {}
    email = str(data.get("email", "")).strip().lower()
    conn = get_db()
    user = None
    token = None
    nom = ""
    try:
        conn.execute("BEGIN IMMEDIATE")
        if email_valide(email):
            user = conn.execute(
                """
                SELECT id, nom FROM users
                WHERE email = ? AND email_verified_at IS NOT NULL
                """,
                (email,),
            ).fetchone()

        if not email_valide(email):
            app.logger.warning("Password reset skipped: invalid email format")
        elif not user:
            app.logger.warning("Password reset skipped: no verified account matched")
        elif not autoriser_envoi_email(conn, email):
            app.logger.warning("Password reset skipped: rate limit reached")
            conn.rollback()
        else:
            nom = user["nom"]
            token = creer_token_action(
                conn,
                user["id"],
                "password_reset",
                timedelta(hours=PASSWORD_RESET_TTL_HOURS),
            )
            conn.commit()
            app.logger.warning("Password reset token created; attempting transactional email; base_url_configured=%s sender_configured=%s brevo_key_configured=%s", bool(os.getenv("LIFTELY_PUBLIC_BASE_URL", "").strip()), bool(os.getenv("LIFTELY_EMAIL_FROM", "").strip()), bool(os.getenv("LIFTELY_BREVO_API_KEY", "").strip()))
    finally:
        conn.close()

    if token:
        envoyer_email_action(
            email,
            "Réinitialisation du mot de passe LIFTELY",
            (
                "Bonjour " + nom + ",\n\n"
                "Utilise le lien suivant pour choisir un nouveau mot de passe. "
                "Il expire dans une heure."
            ),
            "/email/reset-password",
            token,
        )
    return jsonify({
        "message": "Si un compte vérifié correspond à cette adresse, "
                   "un e-mail de réinitialisation va être envoyé."
    }), 202


@app.post("/auth/password-reset")
def reinitialiser_mot_de_passe():
    data = request.get_json(silent=True) or {}
    token = str(data.get("token", "")).strip()
    password = str(data.get("password", ""))
    if len(password) < 15 or len(password) > 256:
        return jsonify({
            "error": "Le mot de passe doit contenir entre 15 et 256 caractères."
        }), 400
    if not token:
        return jsonify({"error": "Lien invalide ou expiré."}), 400

    maintenant = datetime.now().isoformat()
    conn = get_db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        action = conn.execute(
            """
            SELECT user_id FROM auth_action_tokens
            WHERE token_hash = ?
              AND purpose = 'password_reset'
              AND date_utilisation IS NULL
              AND date_expiration > ?
            """,
            (hash_token(token), maintenant),
        ).fetchone()
        if not action:
            conn.rollback()
            return jsonify({"error": "Lien invalide ou expiré."}), 400
        conn.execute(
            "UPDATE users SET password_hash = ? WHERE id = ?",
            (hash_password(password), action["user_id"]),
        )
        conn.execute(
            "DELETE FROM sessions WHERE user_id = ?",
            (action["user_id"],),
        )
        conn.execute(
            "UPDATE auth_action_tokens SET date_utilisation = ? "
            "WHERE user_id = ? AND purpose = 'password_reset' "
            "AND date_utilisation IS NULL",
            (maintenant, action["user_id"]),
        )
        conn.commit()
    finally:
        conn.close()
    return jsonify({
        "message": "Mot de passe modifié. Tu peux maintenant te connecter."
    })


# ============================================================
# AUTH - UTILISATEUR CONNECTE / SUPPRESSION
# ============================================================

@app.route("/auth/me")
def me():
    user = get_user_from_request()
    if not user:
        return utilisateur_non_connecte()
    return jsonify({
        "user": {
            "id": user["id"],
            "nom": user["nom"],
            "email": user["email"],
            "date_creation": user["date_creation"],
        }
    })


@app.post("/auth/logout")
def logout():
    authorization = request.headers.get("Authorization", "")
    if authorization.startswith("Bearer "):
        token = authorization[7:].strip()
        if token:
            conn = get_db()
            conn.execute(
                "DELETE FROM sessions WHERE token_hash = ?",
                (hash_token(token),),
            )
            conn.commit()
            conn.close()
    return jsonify({"message": "Déconnexion réussie"})


@app.post("/auth/account-deletion-request")
def demander_suppression_compte():
    data = request.get_json(silent=True) or {}
    email = str(data.get("email", "")).strip().lower()
    conn = get_db()
    user = None
    token = None
    nom = ""
    try:
        conn.execute("BEGIN IMMEDIATE")
        if email_valide(email):
            user = conn.execute(
                "SELECT id, nom FROM users WHERE email = ?",
                (email,),
            ).fetchone()

        if user and autoriser_envoi_email(conn, email):
            nom = user["nom"]
            token = creer_token_action(
                conn,
                user["id"],
                "delete_account",
                timedelta(hours=ACCOUNT_DELETION_TTL_HOURS),
            )
            conn.commit()
        else:
            conn.rollback()
    finally:
        conn.close()

    if token:
        envoyer_email_action(
            email,
            "Demande de suppression du compte LIFTELY",
            (
                "Bonjour " + nom + ",\n\n"
                "Confirme la suppression définitive de ton compte et des "
                "données LIFTELY associées. Ce lien expire dans 24 heures. "
                "Si tu n'es pas à l'origine de la demande, ignore cet e-mail."
            ),
            "/email/delete-account",
            token,
        )
    return jsonify({
        "message": "Si un compte correspond à cette adresse, "
                   "un e-mail de confirmation va être envoyé."
    }), 202


@app.post("/auth/account-delete-confirm")
def confirmer_suppression_compte():
    data = request.get_json(silent=True) or {}
    token = str(data.get("token", "")).strip()
    if not token:
        return jsonify({"error": "Lien invalide ou expiré."}), 400

    maintenant = datetime.now().isoformat()
    conn = get_db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        action = conn.execute(
            """
            SELECT user_id FROM auth_action_tokens
            WHERE token_hash = ?
              AND purpose = 'delete_account'
              AND date_utilisation IS NULL
              AND date_expiration > ?
            """,
            (hash_token(token), maintenant),
        ).fetchone()
        if not action:
            conn.rollback()
            return jsonify({"error": "Lien invalide ou expiré."}), 400
        supprimer_donnees_compte(conn, action["user_id"])
        conn.commit()
    finally:
        conn.close()
    return jsonify({"message": "Compte et données supprimés."})


@app.delete("/auth/account")
def supprimer_compte_connecte():
    user = get_user_from_request()
    if not user:
        return utilisateur_non_connecte()
    data = request.get_json(silent=True) or {}
    password = str(data.get("password", ""))
    if not password:
        return jsonify({"error": "Saisis ton mot de passe pour confirmer."}), 400

    conn = get_db()
    # Acquire the PostgreSQL transaction-scoped advisory write lock before
    # reading account state. A SELECT already opens a transaction in Psycopg,
    # so acquiring the lock only inside supprimer_donnees_compte() is too late
    # to serialize this route with concurrent account mutations.
    if POSTGRES_ENABLED:
        conn.execute("BEGIN IMMEDIATE")
    row = conn.execute(
        "SELECT password_hash FROM users WHERE id = ?",
        (user["id"],),
    ).fetchone()
    if not row or not verify_password(password, row["password_hash"]):
        conn.close()
        return jsonify({
            "error": "Le mot de passe ne correspond pas.",
            "code": "invalid_password",
        }), 403

    try:
        supprimer_donnees_compte(conn, user["id"])
        conn.commit()
    finally:
        conn.close()
    return jsonify({"message": "Compte et données supprimés."})


# EXERCICES
# ============================================================

@app.route("/exercices")
def liste_exercices():

    conn = get_db()

    categorie = request.args.get("categorie", "all").strip().lower()

    if categorie not in ("gym", "calisthenics", "all"):
        categorie = "all"

    if categorie == "all":
        exercices = conn.execute(
            """
            SELECT *
            FROM exercices
            WHERE actif = 1
            ORDER BY id ASC
            """
        ).fetchall()
    else:
        exercices = conn.execute(
            """
            SELECT *
            FROM exercices
            WHERE categorie = ?
              AND actif = 1
            ORDER BY id ASC
            """,
            (categorie,),
        ).fetchall()

    conn.close()

    return jsonify([
        dict(exercice)
        for exercice in exercices
    ])


# ============================================================
# TEMPLATES
# ============================================================

def _template_appartient_a_user(conn, template_id, user_id):
    return conn.execute(
        "SELECT * FROM templates WHERE id = ? AND user_id = ?",
        (template_id, user_id),
    ).fetchone()


@app.route("/templates", methods=["GET"])
def lister_templates():
    user = get_user_from_request()
    if not user:
        return utilisateur_non_connecte()

    conn = get_db()
    templates = conn.execute(
        """
        SELECT t.id, t.nom, t.date_creation, t.date_modification,
               COUNT(te.id) AS nombre_exercices
        FROM templates t
        LEFT JOIN template_exercices te ON te.template_id = t.id
        WHERE t.user_id = ?
        GROUP BY t.id
        ORDER BY t.date_modification DESC, t.id DESC
        """,
        (user["id"],),
    ).fetchall()
    conn.close()
    return jsonify([dict(t) for t in templates])


@app.route("/templates", methods=["POST"])
def creer_template():
    user = get_user_from_request()
    if not user:
        return utilisateur_non_connecte()

    data = request.get_json(silent=True) or {}
    nom = str(data.get("nom", "")).strip()
    if not nom:
        return jsonify({"error": "Le nom du template est obligatoire"}), 400
    if len(nom) > 100:
        return jsonify({"error": "Le nom du template est trop long"}), 400

    maintenant = datetime.now().isoformat()
    conn = get_db()
    cursor = conn.execute(
        """
        INSERT INTO templates (user_id, nom, date_creation, date_modification)
        VALUES (?, ?, ?, ?)
        """,
        (user["id"], nom, maintenant, maintenant),
    )
    conn.commit()
    template_id = cursor.lastrowid
    conn.close()
    return jsonify({"id": template_id, "nom": nom, "nombre_exercices": 0}), 201


@app.route("/templates/<int:template_id>", methods=["GET"])
def obtenir_template(template_id):
    user = get_user_from_request()
    if not user:
        return utilisateur_non_connecte()

    conn = get_db()
    template = _template_appartient_a_user(conn, template_id, user["id"])
    if not template:
        conn.close()
        return jsonify({"error": "Template introuvable"}), 404

    exercices = conn.execute(
        """
        SELECT te.exercice_id, te.position, e.nom, e.groupe_musculaire, e.categorie
        FROM template_exercices te
        JOIN exercices e ON e.id = te.exercice_id
        WHERE te.template_id = ?
        ORDER BY te.position ASC, te.id ASC
        """,
        (template_id,),
    ).fetchall()
    conn.close()
    return jsonify({"id": template["id"], "nom": template["nom"], "exercices": [dict(e) for e in exercices]})


@app.route("/templates/<int:template_id>", methods=["PUT"])
def modifier_template(template_id):
    user = get_user_from_request()
    if not user:
        return utilisateur_non_connecte()

    data = request.get_json(silent=True) or {}
    nom = str(data.get("nom", "")).strip()
    if not nom:
        return jsonify({"error": "Le nom du template est obligatoire"}), 400
    if len(nom) > 100:
        return jsonify({"error": "Le nom du template est trop long"}), 400

    conn = get_db()
    template = _template_appartient_a_user(conn, template_id, user["id"])
    if not template:
        conn.close()
        return jsonify({"error": "Template introuvable"}), 404
    conn.execute(
        "UPDATE templates SET nom = ?, date_modification = ? WHERE id = ? AND user_id = ?",
        (nom, datetime.now().isoformat(), template_id, user["id"]),
    )
    conn.commit()
    conn.close()
    return jsonify({"status": "ok", "nom": nom})


@app.route("/templates/<int:template_id>", methods=["DELETE"])
def supprimer_template(template_id):
    user = get_user_from_request()
    if not user:
        return utilisateur_non_connecte()

    conn = get_db()
    template = _template_appartient_a_user(conn, template_id, user["id"])
    if not template:
        conn.close()
        return jsonify({"error": "Template introuvable"}), 404
    conn.execute("DELETE FROM templates WHERE id = ? AND user_id = ?", (template_id, user["id"]))
    conn.commit()
    conn.close()
    return jsonify({"status": "ok"})


@app.route("/templates/<int:template_id>/exercices", methods=["POST"])
def ajouter_exercice_template(template_id):
    user = get_user_from_request()
    if not user:
        return utilisateur_non_connecte()

    data = request.get_json(silent=True) or {}
    exercice_id = data.get("exercice_id")
    try:
        exercice_id = entier_strict(exercice_id)
    except (TypeError, ValueError):
        return jsonify({"error": "exercice_id invalide"}), 400

    conn = get_db()
    template = _template_appartient_a_user(conn, template_id, user["id"])
    exercice = conn.execute("SELECT id FROM exercices WHERE id = ? AND actif = 1", (exercice_id,)).fetchone()
    if not template:
        conn.close()
        return jsonify({"error": "Template introuvable"}), 404
    if not exercice:
        conn.close()
        return jsonify({"error": "Exercice introuvable"}), 404
    if conn.execute("SELECT 1 FROM template_exercices WHERE template_id = ? AND exercice_id = ?", (template_id, exercice_id)).fetchone():
        conn.close()
        return jsonify({"error": "Cet exercice est déjà dans le template"}), 409

    position = conn.execute("SELECT COALESCE(MAX(position), -1) + 1 FROM template_exercices WHERE template_id = ?", (template_id,)).fetchone()[0]
    conn.execute("INSERT INTO template_exercices (template_id, exercice_id, position) VALUES (?, ?, ?)", (template_id, exercice_id, position))
    conn.execute("UPDATE templates SET date_modification = ? WHERE id = ?", (datetime.now().isoformat(), template_id))
    conn.commit()
    conn.close()
    return jsonify({"status": "ok", "position": position}), 201


@app.route("/templates/<int:template_id>/exercices/<int:exercice_id>", methods=["DELETE"])
def supprimer_exercice_template(template_id, exercice_id):
    user = get_user_from_request()
    if not user:
        return utilisateur_non_connecte()
    conn = get_db()
    template = _template_appartient_a_user(conn, template_id, user["id"])
    if not template:
        conn.close()
        return jsonify({"error": "Template introuvable"}), 404
    conn.execute("DELETE FROM template_exercices WHERE template_id = ? AND exercice_id = ?", (template_id, exercice_id))
    rows = conn.execute("SELECT id FROM template_exercices WHERE template_id = ? ORDER BY position, id", (template_id,)).fetchall()
    for position, row in enumerate(rows):
        conn.execute("UPDATE template_exercices SET position = ? WHERE id = ?", (position, row["id"]))
    conn.execute("UPDATE templates SET date_modification = ? WHERE id = ?", (datetime.now().isoformat(), template_id))
    conn.commit()
    conn.close()
    return jsonify({"status": "ok"})


@app.route("/templates/<int:template_id>/exercices/reorder", methods=["PUT"])
def reorder_template_exercices(template_id):
    user = get_user_from_request()
    if not user:
        return utilisateur_non_connecte()
    data = request.get_json(silent=True) or {}
    exercices = data.get("exercices")
    if not isinstance(exercices, list):
        return jsonify({"error": "exercices doit être une liste"}), 400

    conn = get_db()
    template = _template_appartient_a_user(conn, template_id, user["id"])
    if not template:
        conn.close()
        return jsonify({"error": "Template introuvable"}), 404

    ids = []
    try:
        for item in exercices:
            value = item.get("exercice_id") if isinstance(item, dict) else item
            ids.append(entier_strict(value))
    except (TypeError, ValueError):
        conn.close()
        return jsonify({"error": "Liste d'exercices invalide"}), 400

    existing = [row["exercice_id"] for row in conn.execute("SELECT exercice_id FROM template_exercices WHERE template_id = ? ORDER BY position, id", (template_id,)).fetchall()]
    if len(ids) != len(existing) or set(ids) != set(existing):
        conn.close()
        return jsonify({"error": "La liste ne correspond pas au template"}), 400

    for position, exercice_id in enumerate(ids):
        conn.execute("UPDATE template_exercices SET position = ? WHERE template_id = ? AND exercice_id = ?", (position, template_id, exercice_id))
    conn.execute("UPDATE templates SET date_modification = ? WHERE id = ?", (datetime.now().isoformat(), template_id))
    conn.commit()
    conn.close()
    return jsonify({"status": "ok"})


@app.route("/templates/<int:template_id>/start", methods=["POST"])
def demarrer_template(template_id):
    user = get_user_from_request()
    if not user:
        return utilisateur_non_connecte()

    conn = get_db()
    template = _template_appartient_a_user(conn, template_id, user["id"])
    if not template:
        conn.close()
        return jsonify({"error": "Template introuvable"}), 404

    active = conn.execute("SELECT id FROM seances WHERE user_id = ? AND date_fin IS NULL LIMIT 1", (user["id"],)).fetchone()
    if active:
        conn.close()
        return jsonify({"error": "Une séance est déjà active", "seance_id": active["id"]}), 409

    maintenant = datetime.now().isoformat()
    cursor = conn.execute("INSERT INTO seances (date_debut, user_id) VALUES (?, ?)", (maintenant, user["id"]))
    seance_id = cursor.lastrowid
    exercices = conn.execute("SELECT exercice_id, position FROM template_exercices WHERE template_id = ? ORDER BY position, id", (template_id,)).fetchall()
    for exercice in exercices:
        conn.execute("INSERT INTO seance_exercices (seance_id, exercice_id, position, date_ajout) VALUES (?, ?, ?, ?)", (seance_id, exercice["exercice_id"], exercice["position"], maintenant))
    conn.commit()
    conn.close()
    return jsonify({"seance_id": seance_id, "template_id": template_id, "nom": template["nom"], "nombre_exercices": len(exercices)}), 201


# ============================================================
# SEANCE - CREER
# ============================================================

@app.route("/seances", methods=["POST"])
def demarrer_seance():

    user = get_user_from_request()

    if not user:
        return utilisateur_non_connecte()

    conn = get_db()

    active = conn.execute(
        """
        SELECT id, date_debut
        FROM seances
        WHERE user_id = ?
          AND date_fin IS NULL
        ORDER BY date_debut DESC
        LIMIT 1
        """,
        (user["id"],),
    ).fetchone()

    if active:
        # Une séance vide ne doit pas bloquer le démarrage depuis la bibliothèque.
        # Elle peut provenir d'une ouverture précédente de l'écran Séance
        # interrompue avant qu'un exercice ait été ajouté.
        nombre_exercices = conn.execute(
            "SELECT COUNT(*) FROM seance_exercices WHERE seance_id = ?",
            (active["id"],),
        ).fetchone()[0]
        nombre_series = conn.execute(
            "SELECT COUNT(*) FROM series WHERE seance_id = ?",
            (active["id"],),
        ).fetchone()[0]

        if nombre_exercices == 0 and nombre_series == 0:
            conn.execute(
                "DELETE FROM seances WHERE id = ? AND user_id = ?",
                (active["id"], user["id"]),
            )
            conn.commit()
        else:
            conn.close()
            return jsonify({
                "seance_id": active["id"],
                "reused": True,
                "date_debut": active["date_debut"],
            })

    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            INSERT INTO seances
            (date_debut, user_id)
            VALUES (?, ?)
            """,
            (
                datetime.now().isoformat(),
                user["id"],
            ),
        )
        conn.commit()
    except INTEGRITY_ERRORS:
        active = conn.execute(
            """
            SELECT id, date_debut
            FROM seances
            WHERE user_id = ?
              AND date_fin IS NULL
            ORDER BY date_debut DESC
            LIMIT 1
            """,
            (user["id"],),
        ).fetchone()
        conn.close()

        if active:
            return jsonify({
                "seance_id": active["id"],
                "reused": True,
                "date_debut": active["date_debut"],
            })

        raise

    seance_id = cursor.lastrowid
    date_debut = cursor.execute(
        "SELECT date_debut FROM seances WHERE id = ?",
        (seance_id,),
    ).fetchone()[0]

    conn.close()

    return jsonify({
        "seance_id": seance_id,
        "reused": False,
        "date_debut": date_debut,
    }), 201


@app.route("/seances/active")
def seance_active():

    user = get_user_from_request()

    if not user:
        return utilisateur_non_connecte()

    conn = get_db()

    seance = conn.execute(
        """
        SELECT id, date_debut
        FROM seances
        WHERE user_id = ?
          AND date_fin IS NULL
        ORDER BY date_debut DESC
        LIMIT 1
        """,
        (user["id"],),
    ).fetchone()

    if not seance:
        conn.close()
        return jsonify({"seance": None})

    # Une séance vide n'est pas un entraînement en cours.
    # Cela évite notamment qu'une séance vide créée après "Terminer"
    # déclenche systématiquement le dialogue "Reprendre / Nouvelle séance".
    nombre_exercices = conn.execute(
        "SELECT COUNT(*) FROM seance_exercices WHERE seance_id = ?",
        (seance["id"],),
    ).fetchone()[0]
    nombre_series = conn.execute(
        "SELECT COUNT(*) FROM series WHERE seance_id = ?",
        (seance["id"],),
    ).fetchone()[0]

    if nombre_exercices == 0 and nombre_series == 0:
        conn.execute(
            "DELETE FROM seances WHERE id = ? AND user_id = ?",
            (seance["id"], user["id"]),
        )
        conn.commit()
        conn.close()
        return jsonify({"seance": None})

    # Compatibilité avec les séances actives créées avant la migration :
    # les exercices déjà présents via leurs séries deviennent automatiquement
    # des exercices de séance persistés.
    anciens_exercices = conn.execute(
        """
        SELECT exercice_id
        FROM series
        WHERE seance_id = ?
        GROUP BY exercice_id
        ORDER BY MIN(id) ASC
        """,
        (seance["id"],),
    ).fetchall()

    for ancien in anciens_exercices:
        present = conn.execute(
            """
            SELECT 1
            FROM seance_exercices
            WHERE seance_id = ? AND exercice_id = ?
            """,
            (seance["id"], ancien["exercice_id"]),
        ).fetchone()

        if not present:
            position = conn.execute(
                """
                SELECT COALESCE(MAX(position), -1) + 1
                FROM seance_exercices
                WHERE seance_id = ?
                """,
                (seance["id"],),
            ).fetchone()[0]

            conn.execute(
                """
                INSERT INTO seance_exercices
                (seance_id, exercice_id, position, date_ajout)
                VALUES (?, ?, ?, ?)
                """,
                (
                    seance["id"],
                    ancien["exercice_id"],
                    position,
                    datetime.now().isoformat(),
                ),
            )

    conn.commit()

    exercices = conn.execute(
        """
        SELECT
            seance_exercices.exercice_id,
            seance_exercices.position,
            exercices.nom,
            exercices.groupe_musculaire,
            exercices.categorie
        FROM seance_exercices
        JOIN exercices
            ON exercices.id = seance_exercices.exercice_id
        WHERE seance_exercices.seance_id = ?
        ORDER BY seance_exercices.position ASC, seance_exercices.id ASC
        """,
        (seance["id"],),
    ).fetchall()

    series = conn.execute(
        """
        SELECT
            series.id,
            series.exercice_id,
            exercices.nom AS exercice_nom,
            exercices.groupe_musculaire,
            series.poids,
            series.repetitions
        FROM series
        JOIN exercices
            ON exercices.id = series.exercice_id
        WHERE series.seance_id = ?
        ORDER BY series.id ASC
        """,
        (seance["id"],),
    ).fetchall()

    conn.close()

    return jsonify({
        "seance": {
            "id": seance["id"],
            "date_debut": seance["date_debut"],
            "exercices": [dict(exercice) for exercice in exercices],
            "series": [dict(serie) for serie in series],
        }
    })


# ============================================================
# VERIFICATION PROPRIETAIRE D'UNE SEANCE
# ============================================================

def verifier_proprietaire_seance(conn, seance_id, user_id):

    seance = conn.execute(
        """
        SELECT *
        FROM seances
        WHERE id = ?
          AND user_id = ?
        """,
        (
            seance_id,
            user_id,
        ),
    ).fetchone()

    return seance


# ============================================================
# SEANCE - AJOUTER UN EXERCICE
# ============================================================

@app.route(
    "/seances/<int:seance_id>/exercices",
    methods=["POST"],
)
def ajouter_exercice_a_seance(seance_id):

    user = get_user_from_request()

    if not user:
        return utilisateur_non_connecte()

    data = request.get_json(silent=True) or {}

    try:
        exercice_id = entier_strict(data.get("exercice_id"))
    except (TypeError, ValueError):
        return jsonify({"error": "exercice_id invalide"}), 400

    conn = get_db()

    seance = conn.execute(
        """
        SELECT id
        FROM seances
        WHERE id = ?
          AND user_id = ?
          AND date_fin IS NULL
        """,
        (seance_id, user["id"]),
    ).fetchone()

    if not seance:
        conn.close()
        return jsonify({"error": "Séance introuvable"}), 404

    exercice = conn.execute(
        """
        SELECT id, nom, groupe_musculaire, categorie
        FROM exercices
        WHERE id = ? AND actif = 1
        """,
        (exercice_id,),
    ).fetchone()

    if not exercice:
        conn.close()
        return jsonify({"error": "Exercice introuvable"}), 404

    present = conn.execute(
        """
        SELECT 1 FROM seance_exercices
        WHERE seance_id = ? AND exercice_id = ?
        """,
        (seance_id, exercice_id),
    ).fetchone()

    if present:
        conn.close()
        return jsonify({"error": "Exercice déjà présent dans la séance"}), 409

    position = conn.execute(
        """
        SELECT COALESCE(MAX(position), -1) + 1
        FROM seance_exercices
        WHERE seance_id = ?
        """,
        (seance_id,),
    ).fetchone()[0]

    conn.execute(
        """
        INSERT INTO seance_exercices
        (seance_id, exercice_id, position, date_ajout)
        VALUES (?, ?, ?, ?)
        """,
        (seance_id, exercice_id, position, datetime.now().isoformat()),
    )

    conn.commit()
    conn.close()

    return jsonify({
        "status": "ok",
        "exercice": dict(exercice),
        "position": position,
    }), 201


# ============================================================
# SEANCE - SUPPRIMER UN EXERCICE
# ============================================================

@app.route(
    "/seances/<int:seance_id>/exercices/reorder",
    methods=["PUT"],
)
def reorganiser_exercices(seance_id):
    user = get_user_from_request()
    if not user:
        return utilisateur_non_connecte()

    data = request.get_json(silent=True) or {}
    exercice_ids = data.get("exercice_ids")

    if not isinstance(exercice_ids, list) or not exercice_ids:
        return jsonify({"error": "exercice_ids doit être une liste non vide"}), 400

    try:
        exercice_ids = [entier_strict(value) for value in exercice_ids]
    except (TypeError, ValueError):
        return jsonify({"error": "Identifiants d'exercices invalides"}), 400

    if len(set(exercice_ids)) != len(exercice_ids):
        return jsonify({"error": "Un exercice ne peut apparaître qu'une fois"}), 400

    conn = get_db()
    seance = conn.execute(
        """
        SELECT id FROM seances
        WHERE id = ? AND user_id = ? AND date_fin IS NULL
        """,
        (seance_id, user["id"]),
    ).fetchone()

    if not seance:
        conn.close()
        return jsonify({"error": "Séance introuvable"}), 404

    membres = conn.execute(
        "SELECT exercice_id FROM seance_exercices WHERE seance_id = ?",
        (seance_id,),
    ).fetchall()
    membres_ids = {row["exercice_id"] for row in membres}

    if set(exercice_ids) != membres_ids:
        conn.close()
        return jsonify({"error": "La liste ne correspond pas aux exercices de la séance"}), 400

    for position, exercice_id in enumerate(exercice_ids):
        conn.execute(
            """
            UPDATE seance_exercices
            SET position = ?
            WHERE seance_id = ? AND exercice_id = ?
            """,
            (position, seance_id, exercice_id),
        )

    conn.commit()
    conn.close()
    return jsonify({"status": "ok"})


@app.route(
    "/seances/<int:seance_id>/exercices/<int:exercice_id>",
    methods=["DELETE"],
)
def supprimer_exercice_de_seance(seance_id, exercice_id):

    user = get_user_from_request()

    if not user:
        return utilisateur_non_connecte()

    conn = get_db()

    seance = conn.execute(
        """
        SELECT id
        FROM seances
        WHERE id = ?
          AND user_id = ?
          AND date_fin IS NULL
        """,
        (seance_id, user["id"]),
    ).fetchone()

    if not seance:
        conn.close()
        return jsonify({"error": "Séance introuvable"}), 404

    present = conn.execute(
        """
        SELECT id FROM seance_exercices
        WHERE seance_id = ? AND exercice_id = ?
        """,
        (seance_id, exercice_id),
    ).fetchone()

    if not present:
        conn.close()
        return jsonify({"error": "Exercice absent de la séance"}), 404

    conn.execute(
        """
        DELETE FROM seance_exercices
        WHERE seance_id = ? AND exercice_id = ?
        """,
        (seance_id, exercice_id),
    )

    conn.execute(
        """
        DELETE FROM series
        WHERE seance_id = ? AND exercice_id = ?
        """,
        (seance_id, exercice_id),
    )

    restantes = conn.execute(
        """
        SELECT id FROM seance_exercices
        WHERE seance_id = ?
        ORDER BY position ASC, id ASC
        """,
        (seance_id,),
    ).fetchall()

    for position, ligne in enumerate(restantes):
        conn.execute(
            "UPDATE seance_exercices SET position = ? WHERE id = ?",
            (position, ligne["id"]),
        )

    conn.commit()
    conn.close()

    return jsonify({"status": "ok"})


# ============================================================
# SEANCE - AJOUTER UNE SERIE
# ============================================================

@app.route(
    "/seances/<int:seance_id>/series",
    methods=["POST"],
)
def ajouter_serie(seance_id):

    user = get_user_from_request()

    if not user:
        return utilisateur_non_connecte()

    data = request.get_json(silent=True) or {}

    exercice_id = data.get("exercice_id")
    poids = data.get("poids")
    repetitions = data.get("repetitions")

    if exercice_id is None:
        return jsonify({
            "error": "exercice_id obligatoire"
        }), 400

    if repetitions is None:
        return jsonify({
            "error": "repetitions obligatoires"
        }), 400

    if isinstance(exercice_id, bool):
        return jsonify({
            "error": "exercice_id invalide"
        }), 400

    try:
        exercice_id = entier_strict(exercice_id)
        poids_numerique = float(poids) if poids is not None and poids != "" else 0.0
        repetitions_numeriques = entier_strict(repetitions)
    except (TypeError, ValueError, OverflowError):
        return jsonify({
            "error": "Poids ou répétitions invalides"
        }), 400

    if not math.isfinite(poids_numerique):
        return jsonify({
            "error": "Le poids doit être un nombre fini"
        }), 400

    if poids_numerique < 0 or poids_numerique > 1000:
        return jsonify({
            "error": "Le poids doit être compris entre 0 et 1000"
        }), 400

    if repetitions_numeriques < 1 or repetitions_numeriques > 1000:
        return jsonify({
            "error": "Les répétitions doivent être comprises entre 1 et 1000"
        }), 400

    conn = get_db()

    # Vérifier que la séance appartient bien
    # à l'utilisateur connecté
    seance = conn.execute(
        """
        SELECT *
        FROM seances
        WHERE id = ?
          AND user_id = ?
          AND date_fin IS NULL
        """,
        (seance_id, user["id"]),
    ).fetchone()

    if not seance:
        conn.close()

        return jsonify({
            "error": "Séance introuvable"
        }), 404

    # Vérifier que l'exercice existe
    exercice = conn.execute(
        """
        SELECT id
        FROM exercices
        WHERE id = ?
          AND actif = 1
        """,
        (exercice_id,),
    ).fetchone()

    if not exercice:
        conn.close()

        return jsonify({
            "error": "Exercice introuvable"
        }), 404

    cursor = conn.cursor()

    membership = conn.execute(
        """
        SELECT 1 FROM seance_exercices
        WHERE seance_id = ? AND exercice_id = ?
        """,
        (seance_id, exercice_id),
    ).fetchone()

    if not membership:
        position = conn.execute(
            """
            SELECT COALESCE(MAX(position), -1) + 1
            FROM seance_exercices
            WHERE seance_id = ?
            """,
            (seance_id,),
        ).fetchone()[0]

        conn.execute(
            """
            INSERT INTO seance_exercices
            (seance_id, exercice_id, position, date_ajout)
            VALUES (?, ?, ?, ?)
            """,
            (seance_id, exercice_id, position, datetime.now().isoformat()),
        )

    cursor.execute(
        """
        INSERT INTO series
        (
            seance_id,
            exercice_id,
            poids,
            repetitions
        )
        VALUES (?, ?, ?, ?)
        """,
        (
            seance_id,
            exercice_id,
            poids_numerique,
            repetitions_numeriques,
        ),
    )

    series_id = cursor.lastrowid
    conn.commit()
    conn.close()

    return jsonify({
        "status": "ok",
        "series_id": series_id,
    }), 201


# ============================================================
# SEANCE - MODIFIER UNE SERIE
# ============================================================

@app.route(
    "/seances/<int:seance_id>/series/<int:series_id>",
    methods=["PUT"],
)
def modifier_serie(seance_id, series_id):
    user = get_user_from_request()

    if not user:
        return utilisateur_non_connecte()

    data = request.get_json(silent=True) or {}
    poids = data.get("poids")
    repetitions = data.get("repetitions")

    if repetitions is None:
        return jsonify({"error": "repetitions obligatoires"}), 400

    try:
        poids_numerique = float(poids) if poids is not None and poids != "" else 0.0
        repetitions_numeriques = entier_strict(repetitions)
    except (TypeError, ValueError, OverflowError):
        return jsonify({"error": "Poids ou répétitions invalides"}), 400

    if not math.isfinite(poids_numerique):
        return jsonify({"error": "Le poids doit être un nombre fini"}), 400

    if poids_numerique < 0 or poids_numerique > 1000:
        return jsonify({"error": "Le poids doit être compris entre 0 et 1000"}), 400

    if repetitions_numeriques < 1 or repetitions_numeriques > 1000:
        return jsonify({"error": "Les répétitions doivent être comprises entre 1 et 1000"}), 400

    conn = get_db()

    serie = conn.execute(
        """
        SELECT series.id
        FROM series
        JOIN seances ON seances.id = series.seance_id
        WHERE series.id = ?
          AND series.seance_id = ?
          AND seances.user_id = ?
          AND seances.date_fin IS NULL
        """,
        (series_id, seance_id, user["id"]),
    ).fetchone()

    if not serie:
        conn.close()
        return jsonify({"error": "Série introuvable"}), 404

    conn.execute(
        """
        UPDATE series
        SET poids = ?, repetitions = ?
        WHERE id = ? AND seance_id = ?
        """,
        (poids_numerique, repetitions_numeriques, series_id, seance_id),
    )
    conn.commit()
    conn.close()

    return jsonify({
        "status": "ok",
        "series_id": series_id,
        "poids": poids_numerique,
        "repetitions": repetitions_numeriques,
    })


# ============================================================
# SEANCE - SUPPRIMER UNE SERIE
# ============================================================

@app.route(
    "/seances/<int:seance_id>/series/<int:series_id>",
    methods=["DELETE"],
)
def supprimer_serie(seance_id, series_id):
    user = get_user_from_request()

    if not user:
        return utilisateur_non_connecte()

    conn = get_db()
    seance = conn.execute(
        """
        SELECT *
        FROM seances
        WHERE id = ?
          AND user_id = ?
          AND date_fin IS NULL
        """,
        (seance_id, user["id"]),
    ).fetchone()

    if not seance:
        conn.close()
        return jsonify({"error": "Séance introuvable"}), 404

    serie = conn.execute(
        "SELECT id FROM series WHERE id = ? AND seance_id = ?",
        (series_id, seance_id),
    ).fetchone()

    if not serie:
        conn.close()
        return jsonify({"error": "Série introuvable"}), 404

    conn.execute(
        "DELETE FROM series WHERE id = ? AND seance_id = ?",
        (series_id, seance_id),
    )
    conn.commit()
    conn.close()

    return jsonify({"status": "ok"})


# ============================================================
# SEANCE - ANNULER
# ============================================================

@app.route(
    "/seances/<int:seance_id>/annuler",
    methods=["POST"],
)
def annuler_seance(seance_id):

    user = get_user_from_request()

    if not user:
        return utilisateur_non_connecte()

    conn = get_db()

    seance = conn.execute(
        """
        SELECT id
        FROM seances
        WHERE id = ?
          AND user_id = ?
          AND date_fin IS NULL
        """,
        (seance_id, user["id"]),
    ).fetchone()

    if not seance:
        conn.close()
        return jsonify({
            "error": "Séance introuvable"
        }), 404

    # Une séance abandonnée ne doit pas apparaître dans l'historique.
    # On supprime ses données de travail avant de supprimer la séance.
    conn.execute(
        "DELETE FROM series WHERE seance_id = ?",
        (seance_id,),
    )
    conn.execute(
        "DELETE FROM seance_exercices WHERE seance_id = ?",
        (seance_id,),
    )
    conn.execute(
        "DELETE FROM seances WHERE id = ? AND user_id = ?",
        (seance_id, user["id"]),
    )

    conn.commit()
    conn.close()

    return jsonify({
        "status": "séance annulée"
    })


# ============================================================
# SEANCE - TERMINER
# ============================================================

@app.route(
    "/seances/<int:seance_id>/terminer",
    methods=["POST"],
)
def terminer_seance(seance_id):

    user = get_user_from_request()

    if not user:
        return utilisateur_non_connecte()

    conn = get_db()

    seance = conn.execute(
        """
        SELECT *
        FROM seances
        WHERE id = ?
          AND user_id = ?
          AND date_fin IS NULL
        """,
        (seance_id, user["id"]),
    ).fetchone()

    if not seance:
        conn.close()

        return jsonify({
            "error": "Séance introuvable"
        }), 404

    conn.execute(
        """
        UPDATE seances
        SET date_fin = ?
        WHERE id = ?
          AND user_id = ?
        """,
        (
            datetime.now().isoformat(),
            seance_id,
            user["id"],
        ),
    )

    conn.commit()
    conn.close()

    return jsonify({
        "status": "séance terminée"
    })


# ============================================================
# PREVIOUS
# ============================================================

@app.route(
    "/exercices/<int:exercice_id>/previous"
)
def previous_exercice(exercice_id):

    user = get_user_from_request()

    if not user:
        return utilisateur_non_connecte()

    conn = get_db()

    seance = conn.execute(
        """
        SELECT seances.id
        FROM seances
        JOIN series
            ON series.seance_id = seances.id
        WHERE series.exercice_id = ?
          AND seances.date_fin IS NOT NULL
          AND seances.user_id = ?
        ORDER BY seances.date_debut DESC
        LIMIT 1
        """,
        (
            exercice_id,
            user["id"],
        ),
    ).fetchone()

    if not seance:
        conn.close()

        return jsonify([])

    series = conn.execute(
        """
        SELECT
            id,
            poids,
            repetitions
        FROM series
        WHERE seance_id = ?
          AND exercice_id = ?
        ORDER BY id ASC
        """,
        (
            seance["id"],
            exercice_id,
        ),
    ).fetchall()

    conn.close()

    return jsonify([
        {
            "poids": serie["poids"],
            "repetitions": serie["repetitions"],
        }
        for serie in series
    ])


# ============================================================
# HISTORIQUE
# ============================================================

@app.route("/historique")
def historique():

    user = get_user_from_request()

    if not user:
        return utilisateur_non_connecte()

    conn = get_db()

    seances = conn.execute(
        """
        SELECT *
        FROM seances
        WHERE date_fin IS NOT NULL
          AND user_id = ?
        ORDER BY date_debut DESC
        """,
        (user["id"],),
    ).fetchall()

    resultat = []

    for seance in seances:

        series = conn.execute(
            """
            SELECT
                series.*,
                exercices.nom AS exercice_nom
            FROM series
            JOIN exercices
                ON series.exercice_id = exercices.id
            WHERE series.seance_id = ?
            ORDER BY series.id ASC
            """,
            (seance["id"],),
        ).fetchall()

        resultat.append({
            "id": seance["id"],
            "date_debut": seance["date_debut"],
            "date_fin": seance["date_fin"],
            "series": [
                dict(serie)
                for serie in series
            ],
        })

    conn.close()

    return jsonify(resultat)


@app.route("/seances/<int:seance_id>/historique", methods=["PUT"])
def modifier_seance_terminee(seance_id):
    """Update all set values for one completed workout, atomically."""
    user = get_user_from_request()
    if not user:
        return utilisateur_non_connecte()

    data = request.get_json(silent=True) or {}
    series_data = data.get("series")
    if not isinstance(series_data, list) or len(series_data) > 500:
        return jsonify({"error": "Liste de séries invalide"}), 400

    valeurs = []
    ids = []
    for item in series_data:
        if not isinstance(item, dict):
            return jsonify({"error": "Série invalide"}), 400
        try:
            serie_id = entier_strict(item.get("id"))
            poids = float(item.get("poids", 0))
            repetitions = entier_strict(item.get("repetitions"))
        except (TypeError, ValueError, OverflowError):
            return jsonify({"error": "Poids ou répétitions invalides"}), 400

        if not math.isfinite(poids) or poids < 0 or poids > 1000:
            return jsonify({"error": "Le poids doit être compris entre 0 et 1000"}), 400
        if repetitions < 1 or repetitions > 1000:
            return jsonify({"error": "Les répétitions doivent être comprises entre 1 et 1000"}), 400
        ids.append(serie_id)
        valeurs.append((poids, repetitions, serie_id))

    if len(ids) != len(set(ids)):
        return jsonify({"error": "Identifiants de séries dupliqués"}), 400

    conn = get_db()
    try:
        conn.execute("BEGIN")
        seance = conn.execute(
            """
            SELECT id FROM seances
            WHERE id = ? AND user_id = ? AND date_fin IS NOT NULL
            """,
            (seance_id, user["id"]),
        ).fetchone()
        if not seance:
            conn.rollback()
            return jsonify({"error": "Séance terminée introuvable"}), 404

        existing_ids = {
            row["id"]
            for row in conn.execute(
                "SELECT id FROM series WHERE seance_id = ?",
                (seance_id,),
            ).fetchall()
        }
        if set(ids) != existing_ids:
            conn.rollback()
            return jsonify({"error": "Les séries ne correspondent pas à cette séance"}), 400

        for poids, repetitions, serie_id in valeurs:
            conn.execute(
                """
                UPDATE series
                SET poids = ?, repetitions = ?
                WHERE id = ? AND seance_id = ?
                """,
                (poids, repetitions, serie_id, seance_id),
            )

        conn.commit()
    except Exception:
        conn.rollback()
        app.logger.exception("Completed workout update failed")
        return jsonify({"error": "Impossible de modifier la séance"}), 500
    finally:
        conn.close()

    return jsonify({"status": "ok", "updated_sets": len(valeurs)})


@app.route("/seances/<int:seance_id>", methods=["DELETE"])
def supprimer_seance_terminee(seance_id):
    """Delete one completed workout and its dependent rows for its owner."""
    user = get_user_from_request()
    if not user:
        return utilisateur_non_connecte()

    conn = get_db()
    try:
        conn.execute("BEGIN")
        seance = conn.execute(
            """
            SELECT id FROM seances
            WHERE id = ? AND user_id = ? AND date_fin IS NOT NULL
            """,
            (seance_id, user["id"]),
        ).fetchone()
        if not seance:
            conn.rollback()
            return jsonify({"error": "Séance terminée introuvable"}), 404

        conn.execute("DELETE FROM series WHERE seance_id = ?", (seance_id,))
        conn.execute("DELETE FROM seance_exercices WHERE seance_id = ?", (seance_id,))
        conn.execute(
            "DELETE FROM seances WHERE id = ? AND user_id = ?",
            (seance_id, user["id"]),
        )
        conn.commit()
    except Exception:
        conn.rollback()
        app.logger.exception("Completed workout deletion failed")
        return jsonify({"error": "Impossible de supprimer la séance"}), 500
    finally:
        conn.close()

    return jsonify({"status": "ok", "deleted": True})


# ============================================================
# PROGRESSION
# ============================================================

@app.route("/progression")
def progression():
    user = get_user_from_request()

    if not user:
        return utilisateur_non_connecte()

    conn = get_db()

    rows = conn.execute(
        """
        SELECT
            exercices.id AS exercice_id,
            exercices.nom AS exercice_nom,
            exercices.groupe_musculaire,
            COUNT(series.id) AS total_series,
            COUNT(DISTINCT seances.id) AS total_seances,
            MAX(series.poids) AS meilleur_poids,
            MAX(series.repetitions) AS meilleures_repetitions,
            MAX(series.poids * series.repetitions) AS meilleure_serie,
            COALESCE(SUM(series.poids * series.repetitions), 0) AS volume_total
        FROM series
        JOIN exercices ON exercices.id = series.exercice_id
        JOIN seances ON seances.id = series.seance_id
        WHERE seances.user_id = ?
          AND seances.date_fin IS NOT NULL
        GROUP BY exercices.id, exercices.nom, exercices.groupe_musculaire
        ORDER BY volume_total DESC, exercices.nom ASC
        """,
        (user["id"],),
    ).fetchall()

    progression_resultat = []

    for row in rows:
        historique = conn.execute(
            """
            SELECT
                seances.date_debut,
                MAX(series.poids) AS poids_max,
                MAX(series.repetitions) AS repetitions_max,
                COALESCE(SUM(series.poids * series.repetitions), 0) AS volume
            FROM series
            JOIN seances ON seances.id = series.seance_id
            WHERE series.exercice_id = ?
              AND seances.user_id = ?
              AND seances.date_fin IS NOT NULL
            GROUP BY seances.id, seances.date_debut
            ORDER BY seances.date_debut DESC
            LIMIT 10
            """,
            (row["exercice_id"], user["id"]),
        ).fetchall()

        progression_resultat.append({
            "exercice_id": row["exercice_id"],
            "exercice_nom": row["exercice_nom"],
            "groupe_musculaire": row["groupe_musculaire"],
            "total_series": row["total_series"],
            "total_seances": row["total_seances"],
            "meilleur_poids": row["meilleur_poids"],
            "meilleures_repetitions": row["meilleures_repetitions"],
            "meilleure_serie": row["meilleure_serie"],
            "volume_total": row["volume_total"],
            "historique": [dict(item) for item in historique],
        })

    conn.close()

    return jsonify(progression_resultat)


# ============================================================
# LANCEMENT
# ============================================================

if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        debug=False,
        port=5001,
    )
