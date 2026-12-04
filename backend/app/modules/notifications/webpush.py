"""Minimal Web Push sender: RFC 8291 (aes128gcm message encryption) + RFC 8292 (VAPID).

Implemented on `cryptography` + `pyjwt` directly to avoid native build dependencies.
"""

import base64
import os
import struct
import time
from dataclasses import dataclass
from urllib.parse import urlsplit

import httpx
import jwt
from cryptography.hazmat.primitives import hashes, hmac, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

RECORD_SIZE = 4096


def b64u_decode(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def b64u_encode(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def _hmac(key: bytes, data: bytes) -> bytes:
    h = hmac.HMAC(key, hashes.SHA256())
    h.update(data)
    return h.finalize()


def _public_bytes(key: ec.EllipticCurvePublicKey) -> bytes:
    return key.public_bytes(
        serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint
    )


def derive_keys(
    shared: bytes, auth_secret: bytes, ua_public: bytes, as_public: bytes, salt: bytes
) -> tuple[bytes, bytes]:
    """RFC 8291 §3.4 key schedule → (content encryption key, nonce)."""
    prk_key = _hmac(auth_secret, shared)
    ikm = _hmac(prk_key, b"WebPush: info\x00" + ua_public + as_public + b"\x01")[:32]
    prk = _hmac(salt, ikm)
    cek = _hmac(prk, b"Content-Encoding: aes128gcm\x00\x01")[:16]
    nonce = _hmac(prk, b"Content-Encoding: nonce\x00\x01")[:12]
    return cek, nonce


def encrypt(payload: bytes, p256dh: str, auth: str) -> bytes:
    ua_public = b64u_decode(p256dh)
    auth_secret = b64u_decode(auth)
    ua_key = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), ua_public)
    as_private = ec.generate_private_key(ec.SECP256R1())
    as_public = _public_bytes(as_private.public_key())
    shared = as_private.exchange(ec.ECDH(), ua_key)
    salt = os.urandom(16)
    cek, nonce = derive_keys(shared, auth_secret, ua_public, as_public, salt)
    if len(payload) > RECORD_SIZE - 17 - 86:
        raise ValueError("push payload too large")
    ciphertext = AESGCM(cek).encrypt(nonce, payload + b"\x02", None)  # 0x02 = last record
    header = salt + struct.pack("!IB", RECORD_SIZE, len(as_public)) + as_public
    return header + ciphertext


@dataclass
class Vapid:
    private_key: ec.EllipticCurvePrivateKey
    subject: str

    @classmethod
    def from_b64(cls, private_b64: str, subject: str) -> "Vapid":
        d = int.from_bytes(b64u_decode(private_b64), "big")
        return cls(ec.derive_private_key(d, ec.SECP256R1()), subject)

    @property
    def public_key_b64(self) -> str:
        return b64u_encode(_public_bytes(self.private_key.public_key()))

    def authorization(self, endpoint: str) -> str:
        u = urlsplit(endpoint)
        token = jwt.encode(
            {
                "aud": f"{u.scheme}://{u.netloc}",
                "exp": int(time.time()) + 12 * 3600,
                "sub": self.subject,
            },
            self.private_key,
            algorithm="ES256",
        )
        return f"vapid t={token}, k={self.public_key_b64}"


def generate_private_key_b64() -> str:
    key = ec.generate_private_key(ec.SECP256R1())
    return b64u_encode(key.private_numbers().private_value.to_bytes(32, "big"))


class PushGone(Exception):
    """The subscription expired or was revoked (HTTP 404/410): delete it."""


def send(
    vapid: Vapid,
    endpoint: str,
    p256dh: str,
    auth: str,
    payload: bytes,
    ttl: int = 86400,
    client: httpx.Client | None = None,
) -> None:
    body = encrypt(payload, p256dh, auth)
    headers = {
        "Authorization": vapid.authorization(endpoint),
        "Content-Encoding": "aes128gcm",
        "Content-Type": "application/octet-stream",
        "TTL": str(ttl),
        "Urgency": "normal",
    }
    c = client or httpx.Client(timeout=10)
    try:
        r = c.post(endpoint, content=body, headers=headers)
    finally:
        if client is None:
            c.close()
    if r.status_code in (404, 410):
        raise PushGone(str(r.status_code))
    r.raise_for_status()
