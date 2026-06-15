import os
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import HTTPException, Request, Response

COOKIE_NAME = "ofa_token"
ALGORITHM = "HS256"
TOKEN_HOURS = 72


def auth_enabled() -> bool:
    return os.getenv("AUTH_ENABLED", "false").lower() in ("1", "true", "yes")


def get_auth_secret() -> str:
    secret = os.getenv("AUTH_SECRET", "")
    if auth_enabled() and not secret:
        raise RuntimeError("AUTH_SECRET requis quand AUTH_ENABLED=true")
    return secret or "dev-insecure-secret"


def get_allowed_emails() -> set[str]:
    raw = os.getenv("ALLOWED_EMAILS", "")
    return {e.strip().lower() for e in raw.split(",") if e.strip()}


def get_app_password() -> str:
    return os.getenv("APP_PASSWORD", "")


def verify_login(email: str, password: str) -> str:
    email = email.strip().lower()
    allowed = get_allowed_emails()
    app_password = get_app_password()

    if not allowed:
        raise HTTPException(503, "Whitelist vide : configurez ALLOWED_EMAILS")
    if email not in allowed:
        raise HTTPException(403, "Email non autorisé")
    if not app_password or password != app_password:
        raise HTTPException(401, "Mot de passe incorrect")

    return email


def create_token(email: str) -> str:
    payload = {
        "sub": email,
        "exp": datetime.now(timezone.utc) + timedelta(hours=TOKEN_HOURS),
        "iat": datetime.now(timezone.utc),
    }
    return jwt.encode(payload, get_auth_secret(), algorithm=ALGORITHM)


def decode_token(token: str) -> str | None:
    try:
        payload = jwt.decode(token, get_auth_secret(), algorithms=[ALGORITHM])
        email = payload.get("sub", "").lower()
        if email in get_allowed_emails():
            return email
    except jwt.PyJWTError:
        return None
    return None


def set_auth_cookie(response: Response, token: str) -> None:
    secure = os.getenv("COOKIE_SECURE", "false").lower() in ("1", "true", "yes")
    response.set_cookie(
        key=COOKIE_NAME,
        value=token,
        httponly=True,
        secure=secure,
        samesite="lax",
        max_age=TOKEN_HOURS * 3600,
        path="/",
    )


def clear_auth_cookie(response: Response) -> None:
    response.delete_cookie(COOKIE_NAME, path="/")


def get_token_from_request(request: Request) -> str | None:
    token = request.cookies.get(COOKIE_NAME)
    if token:
        return token
    auth = request.headers.get("Authorization", "")
    if auth.startswith("Bearer "):
        return auth[7:]
    return None


def require_auth(request: Request) -> str:
    if not auth_enabled():
        return "local@dev"
    token = get_token_from_request(request)
    if not token:
        raise HTTPException(401, "Authentification requise")
    email = decode_token(token)
    if not email:
        raise HTTPException(401, "Session expirée ou invalide")
    return email


PUBLIC_API_PATHS = {
    "/api/health",
    "/api/auth/login",
    "/api/auth/status",
    "/api/auth/logout",
}
