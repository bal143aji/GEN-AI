"""Cryptographic primitives: Argon2id password hashing, JWT tokens, and E2EE hybrid encryption."""

from __future__ import annotations

import base64
import os
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

from app.config import settings

_PASSWORD_HASHER = PasswordHasher(
    time_cost=2,
    memory_cost=65536,
    parallelism=2,
)
_PBKDF2_ITERATIONS = 310_000


def _b64e(raw: bytes) -> str:
    return base64.b64encode(raw).decode("ascii")


def _b64d(text: str) -> bytes:
    return base64.b64decode(text.encode("ascii"))


def hash_password(password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    if len(password) < 8:
        raise ValueError("Password must be at least 8 characters long.")
    return _PASSWORD_HASHER.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a plaintext password against a stored Argon2id hash."""
    try:
        return _PASSWORD_HASHER.verify(password_hash, password)
    except (VerifyMismatchError, InvalidHashError):
        return False


def create_access_token(user_id: str, username: str, role: str) -> str:
    """Create a signed HS256 JWT access token."""
    now = datetime.now(timezone.utc)
    payload: dict[str, Any] = {
        "sub": user_id,
        "username": username,
        "role": role,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=settings.jwt_ttl_minutes)).timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict[str, Any]:
    """Validate and decode a signed JWT access token."""
    return jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])


@dataclass(frozen=True)
class KeyBundle:
    """User RSA-2048 keypair with password-encrypted private key."""

    public_key_pem: str
    encrypted_private_key: str
    key_salt: str
    key_nonce: str


@dataclass(frozen=True)
class EncryptedEnvelope:
    """Hybrid RSA-OAEP + AES-256-GCM + RSA-PSS encrypted payload."""

    ciphertext_b64: str
    nonce_b64: str
    aes_key_recipient_b64: str
    aes_key_sender_b64: str
    signature_b64: str
    algorithm: str = "RSA-OAEP-2048 + AES-256-GCM + RSA-PSS"


@dataclass(frozen=True)
class DecryptedPayload:
    """Result of client-side E2EE decryption and signature verification."""

    plaintext: str
    signature_verified: bool


class E2EECrypto:
    """Client-side end-to-end encryption helper using RSA-2048, AES-256-GCM, and RSA-PSS."""

    @staticmethod
    def _derive_kek(password: str, salt: bytes) -> bytes:
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=_PBKDF2_ITERATIONS,
        )
        return kdf.derive(password.encode("utf-8"))

    @classmethod
    def generate_user_keypair(cls, password: str, username: str) -> KeyBundle:
        """Generate an RSA-2048 keypair and encrypt the private key with a password-derived KEK."""
        private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        public_pem = private_key.public_key().public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        ).decode("utf-8")
        private_pem = private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        )

        salt = os.urandom(16)
        nonce = os.urandom(12)
        kek = cls._derive_kek(password, salt)
        encrypted_private = AESGCM(kek).encrypt(
            nonce, private_pem, username.strip().lower().encode("utf-8")
        )
        return KeyBundle(
            public_key_pem=public_pem,
            encrypted_private_key=_b64e(encrypted_private),
            key_salt=_b64e(salt),
            key_nonce=_b64e(nonce),
        )

    @classmethod
    def unlock_private_key(
        cls,
        password: str,
        username: str,
        encrypted_private_key_b64: str,
        key_salt_b64: str,
        key_nonce_b64: str,
    ) -> rsa.RSAPrivateKey:
        """Decrypt the user's RSA private key in client memory using their password."""
        kek = cls._derive_kek(password, _b64d(key_salt_b64))
        private_pem = AESGCM(kek).decrypt(
            _b64d(key_nonce_b64),
            _b64d(encrypted_private_key_b64),
            username.strip().lower().encode("utf-8"),
        )
        loaded = serialization.load_pem_private_key(private_pem, password=None)
        if not isinstance(loaded, rsa.RSAPrivateKey):
            raise TypeError("Unlocked key is not an RSA private key.")
        return loaded

    @staticmethod
    def load_public_key(public_key_pem: str) -> rsa.RSAPublicKey:
        loaded = serialization.load_pem_public_key(public_key_pem.encode("utf-8"))
        if not isinstance(loaded, rsa.RSAPublicKey):
            raise TypeError("Public key is not an RSA public key.")
        return loaded

    @classmethod
    def encrypt_message(
        cls,
        plaintext: str,
        sender_id: str,
        recipient_id: str,
        sender_private_key: rsa.RSAPrivateKey,
        sender_public_key_pem: str,
        recipient_public_key_pem: str,
    ) -> EncryptedEnvelope:
        """Encrypt and sign a message for both recipient and sender without server plaintext exposure."""
        if not plaintext.strip():
            raise ValueError("Message plaintext cannot be empty.")

        aes_key = AESGCM.generate_key(bit_length=256)
        nonce = os.urandom(12)
        aad = f"{sender_id}:{recipient_id}".encode("utf-8")
        ciphertext = AESGCM(aes_key).encrypt(nonce, plaintext.encode("utf-8"), aad)

        oaep = padding.OAEP(
            mgf=padding.MGF1(algorithm=hashes.SHA256()),
            algorithm=hashes.SHA256(),
            label=None,
        )
        recipient_pub = cls.load_public_key(recipient_public_key_pem)
        sender_pub = cls.load_public_key(sender_public_key_pem)

        wrapped_for_recipient = recipient_pub.encrypt(aes_key, oaep)
        wrapped_for_sender = sender_pub.encrypt(aes_key, oaep)

        signature = sender_private_key.sign(
            ciphertext + nonce + aad,
            padding.PSS(
                mgf=padding.MGF1(hashes.SHA256()),
                salt_length=padding.PSS.MAX_LENGTH,
            ),
            hashes.SHA256(),
        )
        return EncryptedEnvelope(
            ciphertext_b64=_b64e(ciphertext),
            nonce_b64=_b64e(nonce),
            aes_key_recipient_b64=_b64e(wrapped_for_recipient),
            aes_key_sender_b64=_b64e(wrapped_for_sender),
            signature_b64=_b64e(signature),
        )

    @classmethod
    def decrypt_message(
        cls,
        envelope: dict[str, Any],
        viewer_id: str,
        viewer_private_key: rsa.RSAPrivateKey,
        sender_public_key_pem: str,
    ) -> DecryptedPayload:
        """Verify sender RSA-PSS signature and decrypt message payload using viewer's private key."""
        sender_id = envelope["sender_id"]
        recipient_id = envelope["recipient_id"]
        if viewer_id == sender_id:
            wrapped_key = _b64d(envelope["aes_key_sender_b64"])
        elif viewer_id == recipient_id:
            wrapped_key = _b64d(envelope["aes_key_recipient_b64"])
        else:
            raise PermissionError("Viewer is neither sender nor recipient of this message.")

        ciphertext = _b64d(envelope["ciphertext_b64"])
        nonce = _b64d(envelope["nonce_b64"])
        signature = _b64d(envelope["signature_b64"])
        aad = f"{sender_id}:{recipient_id}".encode("utf-8")

        sender_pub = cls.load_public_key(sender_public_key_pem)
        signature_verified = True
        try:
            sender_pub.verify(
                signature,
                ciphertext + nonce + aad,
                padding.PSS(
                    mgf=padding.MGF1(hashes.SHA256()),
                    salt_length=padding.PSS.MAX_LENGTH,
                ),
                hashes.SHA256(),
            )
        except InvalidSignature:
            signature_verified = False

        aes_key = viewer_private_key.decrypt(
            wrapped_key,
            padding.OAEP(
                mgf=padding.MGF1(algorithm=hashes.SHA256()),
                algorithm=hashes.SHA256(),
                label=None,
            ),
        )
        plaintext_bytes = AESGCM(aes_key).decrypt(nonce, ciphertext, aad)
        return DecryptedPayload(
            plaintext=plaintext_bytes.decode("utf-8"),
            signature_verified=signature_verified,
        )

