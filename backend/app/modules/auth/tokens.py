"""Supabase access-token verification (backend never trusts the frontend's word)."""

from functools import lru_cache

import jwt
from jwt import PyJWKClient

from app.core.config import Settings, get_settings


class TokenError(Exception):
    pass


@lru_cache
def _jwks_client(url: str) -> PyJWKClient:
    return PyJWKClient(url, cache_keys=True, lifespan=3600)


def verify_token(token: str, settings: Settings | None = None) -> dict:
    s = settings or get_settings()
    options = {"require": ["exp", "sub"]}
    kwargs = {"audience": s.jwt_audience, "options": options}
    if s.jwt_issuer:
        kwargs["issuer"] = s.jwt_issuer
    try:
        if s.jwt_jwks_url:
            key = _jwks_client(s.jwt_jwks_url).get_signing_key_from_jwt(token).key
            claims = jwt.decode(token, key, algorithms=["ES256", "RS256", "EdDSA"], **kwargs)
        elif s.jwt_secret:
            claims = jwt.decode(token, s.jwt_secret, algorithms=["HS256"], **kwargs)
        else:
            raise TokenError("Authentication is not configured")
    except jwt.PyJWTError as e:
        raise TokenError(str(e)) from e
    if claims.get("role") == "anon":
        raise TokenError("Anonymous token")
    return claims
