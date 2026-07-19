from __future__ import annotations

import hashlib
import secrets


def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def passwords_match(password: str, password_hash: str) -> bool:
    return secrets.compare_digest(hash_password(password), password_hash)
