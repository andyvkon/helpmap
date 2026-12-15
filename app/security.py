import os
from hmac import compare_digest

from fastapi import Header, HTTPException, status


ADMIN_TOKEN = os.getenv("ADMIN_TOKEN")

if not ADMIN_TOKEN:
    raise RuntimeError(
        "ADMIN_TOKEN environment variable is required. "
        "Set it before starting the HelpMap API."
    )


def require_admin(x_admin_token: str = Header(default="")):
    if not compare_digest(x_admin_token.encode("utf-8"), ADMIN_TOKEN.encode("utf-8")):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Valid admin token required",
        )
    return True
