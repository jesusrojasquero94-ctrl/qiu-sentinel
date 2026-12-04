"""Usuarios, contraseñas y sesiones de la app QIU Sentinel.

- Contraseñas con PBKDF2-SHA256 (600 000 iteraciones, sal por usuario). Nunca se guardan en claro.
- Sesiones con token firmado HMAC-SHA256 (stateless) y vencimiento.
- Bloqueo temporal tras varios intentos fallidos por correo.

Crear el hash de una contraseña para config/sentinel.yaml:

    python -m sentinel.auth hash
"""
from __future__ import annotations

import base64
import getpass
import hashlib
import hmac
import json
import os
import secrets
import sys
import time
from dataclasses import dataclass, field

ITERATIONS = 600_000
TOKEN_TTL = int(os.environ.get("SENTINEL_SESSION_HOURS", "12")) * 3600
MAX_FAILS = 5
LOCK_SECONDS = 300
ROLES = ("operador", "supervisor", "admin")

DEMO_EMAIL = "demo@qiuagency.com"
DEMO_PASSWORD = "Sentinel2026"


def hash_password(password: str, *, salt: bytes | None = None, iterations: int = ITERATIONS) -> str:
    salt = salt or secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, iterations)
    return f"pbkdf2_sha256${iterations}${_b64(salt)}${_b64(dk)}"


def verify_password(password: str, encoded: str) -> bool:
    try:
        algo, it, salt, digest = encoded.split("$")
        if algo != "pbkdf2_sha256":
            return False
        dk = hashlib.pbkdf2_hmac("sha256", password.encode(), _unb64(salt), int(it))
        return hmac.compare_digest(dk, _unb64(digest))
    except (ValueError, TypeError):
        return False


def _b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def _unb64(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


@dataclass
class User:
    email: str
    name: str
    role: str = "operador"
    password_hash: str = ""

    def public(self) -> dict:
        return {"email": self.email, "name": self.name, "role": self.role}


@dataclass
class UserStore:
    """Usuarios cargados desde la configuración. Sin usuarios = modo demo con una cuenta de prueba."""
    users: dict[str, User] = field(default_factory=dict)
    secret: bytes = field(default_factory=lambda: (os.environ.get("SENTINEL_SECRET") or "").encode()
                          or secrets.token_bytes(32))
    _fails: dict[str, list[float]] = field(default_factory=dict)

    @classmethod
    def from_config(cls, raw_users: list[dict] | None) -> "UserStore":
        users = {}
        for u in raw_users or []:
            email = str(u["email"]).strip().lower()
            role = u.get("role", "operador")
            if role not in ROLES:
                raise ValueError(f"Rol inválido para {email}: {role}. Usa uno de {ROLES}.")
            users[email] = User(email, u.get("name", email), role, u["password_hash"])
        return cls(users=users)

    @property
    def demo(self) -> bool:
        return not self.users

    # -- intentos fallidos
    def locked_for(self, email: str, now: float | None = None) -> int:
        now = now or time.time()
        recent = [t for t in self._fails.get(email, []) if now - t < LOCK_SECONDS]
        self._fails[email] = recent
        if len(recent) >= MAX_FAILS:
            return int(LOCK_SECONDS - (now - recent[0])) + 1
        return 0

    def _fail(self, email: str) -> None:
        self._fails.setdefault(email, []).append(time.time())

    # -- login
    def authenticate(self, email: str, password: str) -> User | None:
        email = email.strip().lower()
        if self.demo:
            ok = hmac.compare_digest(email, DEMO_EMAIL) and hmac.compare_digest(password, DEMO_PASSWORD)
            user = User(DEMO_EMAIL, "Operador Demo", "supervisor") if ok else None
        else:
            u = self.users.get(email)
            # se verifica igual contra un hash ficticio para no revelar si el correo existe
            ok = verify_password(password, u.password_hash if u else _DUMMY_HASH)
            user = u if (u and ok) else None
        if user is None:
            self._fail(email)
        else:
            self._fails.pop(email, None)
        return user

    # -- tokens
    def issue(self, user: User, now: float | None = None) -> tuple[str, int]:
        exp = int((now or time.time()) + TOKEN_TTL)
        payload = _b64(json.dumps({**user.public(), "exp": exp}, separators=(",", ":")).encode())
        sig = _b64(hmac.new(self.secret, payload.encode(), hashlib.sha256).digest())
        return f"{payload}.{sig}", exp

    def verify(self, token: str, now: float | None = None) -> dict | None:
        try:
            payload, sig = token.split(".")
        except ValueError:
            return None
        good = _b64(hmac.new(self.secret, payload.encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(sig, good):
            return None
        data = json.loads(_unb64(payload))
        if data.get("exp", 0) < (now or time.time()):
            return None
        return data


_DUMMY_HASH = hash_password("no-es-una-contraseña", iterations=ITERATIONS)


def _cli() -> None:
    if len(sys.argv) < 2 or sys.argv[1] != "hash":
        print(__doc__)
        return
    pw = getpass.getpass("Contraseña nueva: ")
    if len(pw) < 10:
        sys.exit("Usa al menos 10 caracteres.")
    if pw != getpass.getpass("Repítela: "):
        sys.exit("No coinciden.")
    print(hash_password(pw))


if __name__ == "__main__":
    _cli()
