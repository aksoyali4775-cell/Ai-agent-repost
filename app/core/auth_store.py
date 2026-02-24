import hashlib
import hmac
import json
import secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

ROOT_DIR = Path(__file__).resolve().parents[2]
AUTH_DIR = ROOT_DIR / "storage" / "auth"
USERS_FILE = AUTH_DIR / "users.json"
SESSIONS_FILE = AUTH_DIR / "sessions.json"
ADMINS_FILE = AUTH_DIR / "admins.json"
OWNER_FILE = AUTH_DIR / "owner.json"
ADMIN_2FA_CHALLENGES_FILE = AUTH_DIR / "admin_2fa_challenges.json"
ADMIN_2FA_SESSIONS_FILE = AUTH_DIR / "admin_2fa_sessions.json"


class AuthError(ValueError):
    pass


class AuthStore:
    def __init__(self) -> None:
        AUTH_DIR.mkdir(parents=True, exist_ok=True)
        if not USERS_FILE.exists():
            USERS_FILE.write_text("[]", encoding="utf-8")
        if not SESSIONS_FILE.exists():
            SESSIONS_FILE.write_text("{}", encoding="utf-8")
        if not ADMINS_FILE.exists():
            ADMINS_FILE.write_text("[]", encoding="utf-8")
        if not OWNER_FILE.exists():
            OWNER_FILE.write_text('{"owner_email":""}', encoding="utf-8")
        if not ADMIN_2FA_CHALLENGES_FILE.exists():
            ADMIN_2FA_CHALLENGES_FILE.write_text("{}", encoding="utf-8")
        if not ADMIN_2FA_SESSIONS_FILE.exists():
            ADMIN_2FA_SESSIONS_FILE.write_text("{}", encoding="utf-8")

    def register_user(self, email: str, password: str) -> None:
        normalized_email = email.strip().lower()
        if not normalized_email or "@" not in normalized_email:
            raise AuthError("Geçerli bir e-posta girin.")

        if len(password) < 6:
            raise AuthError("Şifre en az 6 karakter olmalı.")

        users = self._read_users()
        if any(user["email"] == normalized_email for user in users):
            raise AuthError("Bu e-posta ile kayıtlı bir kullanıcı zaten var.")

        users.append(
            {
                "email": normalized_email,
                "password_hash": self._hash_password(password),
            }
        )
        self._write_users(users)

    def login(self, email: str, password: str) -> str:
        normalized_email = email.strip().lower()
        users = self._read_users()
        matched_user = next((u for u in users if u["email"] == normalized_email), None)
        if matched_user is None:
            raise AuthError("E-posta veya şifre hatalı.")

        if not self._verify_password(password, matched_user["password_hash"]):
            raise AuthError("E-posta veya şifre hatalı.")

        session_token = secrets.token_urlsafe(32)
        sessions = self._read_sessions()
        sessions[session_token] = normalized_email
        self._write_sessions(sessions)
        return session_token

    def logout(self, session_token: str) -> None:
        sessions = self._read_sessions()
        if session_token in sessions:
            del sessions[session_token]
            self._write_sessions(sessions)

    def get_email_by_session(self, session_token: str) -> Optional[str]:
        sessions = self._read_sessions()
        return sessions.get(session_token)

    def get_user_count(self) -> int:
        return len(self._read_users())

    def get_active_session_count(self) -> int:
        return len(self._read_sessions())

    def list_user_emails(self) -> list[str]:
        return [user["email"] for user in self._read_users()]

    def is_admin_user(self, email: str) -> bool:
        normalized_email = email.strip().lower()
        return normalized_email in self._read_admins()

    def list_admin_emails(self) -> list[str]:
        return self._read_admins()

    def get_owner_email(self) -> str:
        raw_owner = json.loads(OWNER_FILE.read_text(encoding="utf-8-sig"))
        if isinstance(raw_owner, dict):
            owner_email = str(raw_owner.get("owner_email", "")).strip().lower()
            return owner_email
        return ""

    def is_owner_user(self, email: str) -> bool:
        normalized_email = email.strip().lower()
        return normalized_email != "" and normalized_email == self.get_owner_email()

    def create_admin_2fa_challenge(self, email: str) -> tuple[str, str]:
        normalized_email = email.strip().lower()
        challenge_token = secrets.token_urlsafe(32)
        code = f"{secrets.randbelow(1000000):06d}"
        expires_at = (datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat()

        challenges = self._read_admin_2fa_challenges()
        challenges[challenge_token] = {
            "email": normalized_email,
            "code": code,
            "expires_at": expires_at,
        }
        self._write_admin_2fa_challenges(challenges)
        return challenge_token, code

    def verify_admin_2fa_challenge(self, challenge_token: str, code: str) -> Optional[str]:
        normalized_code = code.strip()
        challenges = self._read_admin_2fa_challenges()
        challenge = challenges.get(challenge_token)
        if not challenge:
            return None

        try:
            expires_at = datetime.fromisoformat(str(challenge.get("expires_at", "")))
        except ValueError:
            expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)

        if datetime.now(timezone.utc) > expires_at:
            del challenges[challenge_token]
            self._write_admin_2fa_challenges(challenges)
            return None

        expected_code = str(challenge.get("code", ""))
        if not hmac.compare_digest(normalized_code, expected_code):
            return None

        email = str(challenge.get("email", "")).strip().lower()
        del challenges[challenge_token]
        self._write_admin_2fa_challenges(challenges)

        admin_session_token = secrets.token_urlsafe(32)
        admin_sessions = self._read_admin_2fa_sessions()
        admin_sessions[admin_session_token] = {
            "email": email,
            "expires_at": (datetime.now(timezone.utc) + timedelta(hours=12)).isoformat(),
        }
        self._write_admin_2fa_sessions(admin_sessions)
        return admin_session_token

    def is_admin_2fa_session_valid(self, admin_session_token: str, email: str) -> bool:
        if not admin_session_token:
            return False

        admin_sessions = self._read_admin_2fa_sessions()
        session = admin_sessions.get(admin_session_token)
        if not session:
            return False

        session_email = str(session.get("email", "")).strip().lower()
        if session_email != email.strip().lower():
            return False

        try:
            expires_at = datetime.fromisoformat(str(session.get("expires_at", "")))
        except ValueError:
            return False

        if datetime.now(timezone.utc) > expires_at:
            del admin_sessions[admin_session_token]
            self._write_admin_2fa_sessions(admin_sessions)
            return False

        return True

    def remove_admin_2fa_session(self, admin_session_token: str) -> None:
        admin_sessions = self._read_admin_2fa_sessions()
        if admin_session_token in admin_sessions:
            del admin_sessions[admin_session_token]
            self._write_admin_2fa_sessions(admin_sessions)

    def remove_admin_2fa_challenge(self, challenge_token: str) -> None:
        challenges = self._read_admin_2fa_challenges()
        if challenge_token in challenges:
            del challenges[challenge_token]
            self._write_admin_2fa_challenges(challenges)

    def _hash_password(self, password: str) -> str:
        salt = secrets.token_hex(16)
        digest = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt.encode("utf-8"),
            120000,
        )
        return f"{salt}${digest.hex()}"

    def _verify_password(self, password: str, salted_hash: str) -> bool:
        try:
            salt, expected = salted_hash.split("$", maxsplit=1)
        except ValueError:
            return False

        digest = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt.encode("utf-8"),
            120000,
        ).hex()
        return hmac.compare_digest(digest, expected)

    def _read_users(self) -> list[dict[str, str]]:
        return json.loads(USERS_FILE.read_text(encoding="utf-8-sig"))

    def _write_users(self, users: list[dict[str, str]]) -> None:
        USERS_FILE.write_text(
            json.dumps(users, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def _read_sessions(self) -> dict[str, str]:
        return json.loads(SESSIONS_FILE.read_text(encoding="utf-8-sig"))

    def _write_sessions(self, sessions: dict[str, str]) -> None:
        SESSIONS_FILE.write_text(
            json.dumps(sessions, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def _read_admins(self) -> list[str]:
        raw_admins = json.loads(ADMINS_FILE.read_text(encoding="utf-8-sig"))
        if isinstance(raw_admins, dict):
            raw_admins = raw_admins.get("admins", [])
        if isinstance(raw_admins, str):
            raw_admins = [raw_admins]
        if not isinstance(raw_admins, list):
            return []
        normalized_admins = []
        for email in raw_admins:
            if isinstance(email, str):
                clean_email = email.strip().lower()
                if clean_email:
                    normalized_admins.append(clean_email)
        return normalized_admins

    def _read_admin_2fa_challenges(self) -> dict[str, dict[str, str]]:
        raw = json.loads(ADMIN_2FA_CHALLENGES_FILE.read_text(encoding="utf-8-sig"))
        if not isinstance(raw, dict):
            return {}
        return raw

    def _write_admin_2fa_challenges(self, data: dict[str, dict[str, str]]) -> None:
        ADMIN_2FA_CHALLENGES_FILE.write_text(
            json.dumps(data, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def _read_admin_2fa_sessions(self) -> dict[str, dict[str, str]]:
        raw = json.loads(ADMIN_2FA_SESSIONS_FILE.read_text(encoding="utf-8-sig"))
        if not isinstance(raw, dict):
            return {}
        return raw

    def _write_admin_2fa_sessions(self, data: dict[str, dict[str, str]]) -> None:
        ADMIN_2FA_SESSIONS_FILE.write_text(
            json.dumps(data, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
