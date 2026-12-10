"""Security, cryptography, and access-control package."""

from app.security.crypto import (
    DecryptedPayload,
    E2EECrypto,
    EncryptedEnvelope,
    KeyBundle,
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from app.security.decorators import (
    AuthContext,
    AuthenticationError,
    AuthorizationError,
    audit_log,
    require_auth,
    require_owner_or_role,
    require_role,
)

__all__ = [
    "E2EECrypto",
    "KeyBundle",
    "EncryptedEnvelope",
    "DecryptedPayload",
    "hash_password",
    "verify_password",
    "create_access_token",
    "decode_access_token",
    "AuthContext",
    "AuthenticationError",
    "AuthorizationError",
    "require_auth",
    "require_role",
    "require_owner_or_role",
    "audit_log",
]

