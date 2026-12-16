"""
Auth core — password hashing, JWT sessions, OTP passcodes, and outbound email.

Roles: a freshly-registered user has role=NULL (can log in, no data-entry
access). An administrator promotes a user to 'editor' or 'admin'. Only emails
present in `allowed_emails` (and not barred) may register at all.

Every registration and every password change (forgotten or voluntary) is
completed by emailing a one-time passcode — there is no "change password with
just your old password" path, per spec.
"""
import hashlib
import os
import secrets
import smtplib
import ssl
import threading
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from typing import Optional

import bcrypt
import jwt
from dotenv import load_dotenv
from fastapi import Cookie, Depends, Header, HTTPException, status

import dbengine
from repo import ops as rop

load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))

SMTP_EMAIL = os.environ.get("SMTP_EMAIL", "")
SMTP_APP_PASSWORD = os.environ.get("SMTP_APP_PASSWORD", "")
JWT_SECRET = os.environ.get("JWT_SECRET", "")
# An empty/short/placeholder key lets anyone forge a session cookie: refuse to start.
if len(JWT_SECRET) < 32 or JWT_SECRET == "generate-a-random-hex-string-here":
    raise RuntimeError(
        "JWT_SECRET in backend/.env is missing, shorter than 32 characters or the .env.example "
        "placeholder. Set one: python -c \"import secrets; print(secrets.token_hex(32))\"")
JWT_ALGO = "HS256"
# Sessions end after SESSION_IDLE_MINUTES with no request (every API call
# slides the expiry forward - see renew_session_token and main.py's
# SessionRefreshMiddleware), and in any case SESSION_MAX_HOURS after sign-in.
# The cookie itself has no expiry, so closing the browser also ends it.
SESSION_IDLE_MINUTES = int(os.environ.get("SESSION_IDLE_MINUTES", "30"))
SESSION_MAX_HOURS = int(os.environ.get("SESSION_MAX_HOURS", "12"))
# A request carrying this header (the frontend's periodic "still logged in?"
# check) is answered without extending the session - polling isn't activity.
SESSION_CHECK_HEADER = "x-session-check"
OTP_EXPIRE_MINUTES = 10
OTP_MAX_ATTEMPTS = 5         # wrong guesses before a code is burned
OTP_RESEND_SECONDS = 60      # minimum gap between emailed codes per email+purpose
COOKIE_NAME = "mis_session"

# Two-step login: after the password check, a 6-digit code is emailed and must
# be entered before a session cookie is issued. Set LOGIN_2FA=off in
# backend/.env to fall back to password-only login (e.g. if outbound mail is
# down and nobody could otherwise sign in).
LOGIN_2FA_ENABLED = os.environ.get("LOGIN_2FA", "on").strip().lower() not in ("off", "0", "false", "no")

# The login challenge token is signed with a key derived from JWT_SECRET but
# distinct from it, so a challenge can never be replayed as a session cookie.
_CHALLENGE_SECRET = f"{JWT_SECRET}|login-challenge"


# ── password hashing ─────────────────────────────────────────────────────────

def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except (ValueError, TypeError):
        return False


# ── JWT sessions ──────────────────────────────────────────────────────────────

# Session cookie: no max_age/expires, so the browser drops it on close.
SESSION_COOKIE_KW = dict(httponly=True, samesite="lax", path="/")


def create_session_token(user_id: int, email: str, role: Optional[str],
                         login_at: Optional[int] = None) -> str:
    """`login_at` (epoch seconds of the sign-in) is carried over on renewal
    so the 12-hour cap counts from the real sign-in, not the last request."""
    now = datetime.now(timezone.utc)
    login_at = login_at or int(now.timestamp())
    hard_end = datetime.fromtimestamp(login_at, timezone.utc) + timedelta(hours=SESSION_MAX_HOURS)
    payload = {
        "sub": str(user_id),
        "email": email,
        "role": role,
        "login_at": login_at,
        "exp": min(now + timedelta(minutes=SESSION_IDLE_MINUTES), hard_end),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGO)


def decode_session_token(token: str) -> Optional[dict]:
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGO])
    except jwt.PyJWTError:
        return None
    # Tokens from before idle timeouts existed (7-day, no login_at) are
    # no longer honoured - those users simply sign in again.
    return payload if payload.get("login_at") else None


def renew_session_token(token: Optional[str]) -> Optional[str]:
    """A fresh token with the idle window restarted, or None when there's
    nothing to renew (no/invalid/expired token) or it was issued under a
    minute ago (no point re-signing on every request of a page load)."""
    payload = decode_session_token(token) if token else None
    if not payload:
        return None
    remaining = payload["exp"] - datetime.now(timezone.utc).timestamp()
    if remaining > SESSION_IDLE_MINUTES * 60 - 60:
        return None
    return create_session_token(int(payload["sub"]), payload.get("email", ""), payload.get("role"),
                                login_at=int(payload["login_at"]))


def create_login_challenge(user_id: int, email: str) -> str:
    """Short-lived token proving the password step passed; required, together
    with the emailed code, to finish a two-step login."""
    payload = {
        "sub": str(user_id),
        "email": email,
        "typ": "login_challenge",
        "exp": datetime.now(timezone.utc) + timedelta(minutes=OTP_EXPIRE_MINUTES),
    }
    return jwt.encode(payload, _CHALLENGE_SECRET, algorithm=JWT_ALGO)


def decode_login_challenge(token: str) -> Optional[dict]:
    try:
        payload = jwt.decode(token, _CHALLENGE_SECRET, algorithms=[JWT_ALGO])
    except jwt.PyJWTError:
        return None
    return payload if payload.get("typ") == "login_challenge" else None


# ── DB user lookups ──────────────────────────────────────────────────────────
# Moved verbatim to repo/ops.py; re-exported here (main.py's editor gate
# middleware calls get_user_by_id / _is_barred / log_activity through auth).

from repo.ops import (  # noqa: E402,F401
    get_user_by_email,
    get_user_by_id,
    is_email_allowed,
    _is_barred,
    log_activity,
)


# ── FastAPI dependencies ──────────────────────────────────────────────────────

def get_current_user(mis_session: Optional[str] = Cookie(default=None)) -> dict:
    if not mis_session:
        raise HTTPException(status_code=401, detail="Not logged in.")
    payload = decode_session_token(mis_session)
    if not payload:
        raise HTTPException(status_code=401, detail="Session expired or invalid — please log in again.")
    user = get_user_by_id(int(payload["sub"]))
    if not user:
        raise HTTPException(status_code=401, detail="Account no longer exists.")
    if _is_barred(user["email"]):
        raise HTTPException(status_code=403, detail="Your account has been barred by an administrator.")
    return user


def client_ip(request) -> str:
    """Real client IP: frontend/server.js forwards it as x-forwarded-for
    (the Next rewrite proxy itself doesn't)."""
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() if fwd else (request.client.host if request.client else "")


def get_current_user_optional(mis_session: Optional[str] = Cookie(default=None)) -> Optional[dict]:
    if not mis_session:
        return None
    payload = decode_session_token(mis_session)
    if not payload:
        return None
    return get_user_by_id(int(payload["sub"]))


def require_role(*roles: str):
    """FastAPI dependency factory: raises 403 unless current user's role is
    one of `roles`. Usage: Depends(require_role("editor", "admin"))."""
    def _dep(user: dict = Depends(get_current_user)) -> dict:
        if user.get("role") not in roles:
            raise HTTPException(
                status_code=403,
                detail="You don't have permission to do this — editor or administrator access required.",
            )
        return user
    return _dep


require_editor_or_admin = require_role("editor", "admin")
require_admin = require_role("admin")


# ── API keys (outside systems reading the data API) ──────────────────────────

API_KEY_HEADER = "X-API-Key"


def new_api_key() -> tuple:
    """-> (key, key_prefix, key_hash). Only the hash is stored; the key itself
    is shown to the admin once."""
    key = "mis_" + secrets.token_urlsafe(32)
    return key, key[:8], hash_api_key(key)


def hash_api_key(key: str) -> str:
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


def require_user_or_api_key(
    x_api_key: Optional[str] = Header(default=None),
    mis_session: Optional[str] = Cookie(default=None),
) -> dict:
    """A valid X-API-Key header (outside systems) or a logged-in session (the app)."""
    if x_api_key:
        if not rop.api_key_exists(hash_api_key(x_api_key.strip())):
            raise HTTPException(status_code=401, detail="Invalid API key.")
        return {"api_key": True}
    if not mis_session:
        raise HTTPException(status_code=401, detail=f"Log in, or send an API key in the {API_KEY_HEADER} header.")
    return get_current_user(mis_session)


# ── OTP passcodes ─────────────────────────────────────────────────────────────

# Wrong-guess counts per otp_codes.id. Kept in memory (the backend runs as a
# single process); a restart resets counts, which only ever lets a code get a
# few extra tries before it expires anyway.
_otp_failures: dict = {}
_otp_failures_lock = threading.Lock()


def _hash_code(code: str) -> str:
    return bcrypt.hashpw(code.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def generate_and_store_otp(email: str, purpose: str) -> str:
    """Creates a fresh 6-digit code, invalidates any earlier unused codes for
    the same email+purpose, stores the new one (hashed), and returns the
    plaintext code to be emailed."""
    code = f"{secrets.randbelow(1_000_000):06d}"
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(minutes=OTP_EXPIRE_MINUTES)

    conn = dbengine.connect()
    cur = conn.cursor()
    rop.otp_invalidate_unused(cur, email, purpose)
    rop.otp_insert(cur, email, purpose, _hash_code(code), expires_at.isoformat(), now.isoformat())
    conn.commit()
    conn.close()
    return code


def otp_resend_wait_seconds(email: str, purpose: str) -> int:
    """Seconds until another code may be emailed for email+purpose (0 = now)."""
    conn = dbengine.connect()
    cur = conn.cursor()
    row = rop.otp_latest_created_row(cur, email, purpose)
    conn.close()
    if not row:
        return 0
    try:
        elapsed = (datetime.now(timezone.utc) - datetime.fromisoformat(row[0])).total_seconds()
    except (TypeError, ValueError):
        return 0
    return max(0, int(OTP_RESEND_SECONDS - elapsed))


def verify_otp(email: str, purpose: str, code: str) -> bool:
    """Checks the code against the latest unused, unexpired OTP for
    email+purpose. Marks it used on success so it can't be replayed, and
    after OTP_MAX_ATTEMPTS wrong guesses so a 6-digit code can't be
    brute-forced within its lifetime."""
    conn = dbengine.connect()
    cur = conn.cursor()
    row = rop.otp_latest_unused_row(cur, email, purpose)
    if not row:
        conn.close()
        return False
    otp_id, code_hash, expires_at = row
    try:
        expired = datetime.fromisoformat(expires_at) < datetime.now(timezone.utc)
    except ValueError:
        expired = True
    if expired:
        conn.close()
        return False
    ok = bcrypt.checkpw((code or "").strip().encode("utf-8"), code_hash.encode("utf-8"))
    if ok:
        _otp_failures.pop(otp_id, None)
        rop.otp_mark_used(cur, otp_id)
        conn.commit()
    else:
        with _otp_failures_lock:
            _otp_failures[otp_id] = _otp_failures.get(otp_id, 0) + 1
            burned = _otp_failures[otp_id] >= OTP_MAX_ATTEMPTS
            if burned:
                _otp_failures.pop(otp_id, None)
        if burned:
            rop.otp_mark_used(cur, otp_id)
            conn.commit()
    conn.close()
    return ok


# ── email sending ─────────────────────────────────────────────────────────────

def send_email(to_email: str, subject: str, body: str) -> None:
    msg = EmailMessage()
    msg["From"] = SMTP_EMAIL
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.set_content(body)

    context = ssl.create_default_context()
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, context=context) as server:
        server.login(SMTP_EMAIL, SMTP_APP_PASSWORD)
        server.send_message(msg)


def send_otp_email(to_email: str, code: str, purpose: str) -> None:
    if purpose == "register":
        subject = "SAIL MIS Portal — Your registration passcode"
        action = "complete your registration"
    elif purpose == "login":
        subject = "SAIL MIS Portal — Your sign-in code"
        action = "finish signing in"
    else:
        subject = "SAIL MIS Portal — Your password reset passcode"
        action = "reset your password"
    body = (
        f"Your one-time passcode is: {code}\n\n"
        f"Enter this code to {action}. It expires in {OTP_EXPIRE_MINUTES} minutes.\n\n"
        + ("If you did not just try to sign in, someone may know your password — "
           "change it now from the portal's Forgot password page.\n"
           if purpose == "login" else
           "If you did not request this, you can ignore this email.")
    )
    send_email(to_email, subject, body)
