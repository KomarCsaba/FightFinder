"""Generate a VAPID key pair: `python -m app.modules.notifications.vapid`."""

from app.core.config import get_settings
from app.modules.notifications.webpush import Vapid, generate_private_key_b64

if __name__ == "__main__":
    priv = generate_private_key_b64()
    pub = Vapid.from_b64(priv, get_settings().public_web_url).public_key_b64
    print(f"FF_VAPID_PRIVATE_KEY={priv}")
    print(f"# public key (served at /api/v1/push/public-key): {pub}")
