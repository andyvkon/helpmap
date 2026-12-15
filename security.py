"""Legacy import path kept for compatibility with local developer scripts."""

from app.security import ADMIN_TOKEN, require_admin

__all__ = ["ADMIN_TOKEN", "require_admin"]
