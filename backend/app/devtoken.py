"""Mint a test access token for local development without a Supabase project.

    FF_JWT_SECRET=... python -m app.devtoken you@example.com

Paste the output into the browser console on the Next.js dev server:
    localStorage.setItem("ff-dev-token", "<token>")
Only works with an HS256 secret you set yourself; never use it in production.
"""

import sys
import time
import uuid

import jwt

from app.core.config import get_settings


def main() -> None:
    secret = get_settings().jwt_secret
    if not secret:
        sys.exit("Set FF_JWT_SECRET first.")
    email = sys.argv[1] if len(sys.argv) > 1 else "dev@example.com"
    sub = str(uuid.uuid5(uuid.NAMESPACE_URL, f"fightfinder-dev:{email}"))
    claims = {
        "sub": sub,
        "email": email,
        "aud": get_settings().jwt_audience,
        "role": "authenticated",
        "exp": int(time.time()) + 7 * 86400,
    }
    print(jwt.encode(claims, secret, algorithm="HS256"))


if __name__ == "__main__":
    main()
