import os, secrets
from passlib.hash import bcrypt
from starlette.middleware.sessions import SessionMiddleware

def hash_password(password: str) -> str:
    return bcrypt.hash(password)

def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.verify(password, password_hash)
    except Exception:
        return False

def session_secret():
    value = os.getenv("SESSION_SECRET", "")
    if len(value) < 32:
        raise RuntimeError("SESSION_SECRET phai co it nhat 32 ky tu ngau nhien.")
    return value

def csrf_token(request):
    token = request.session.get("csrf")
    if not token:
        token = secrets.token_urlsafe(32)
        request.session["csrf"] = token
    return token

def check_csrf(request, token):
    expected = request.session.get("csrf", "")
    return bool(expected) and secrets.compare_digest(expected, token or "")
