"""Password verification, login sessions and request-scoped company roles."""

import hashlib
import secrets
from types import SimpleNamespace
from datetime import timedelta
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError, InvalidHashError
from fastapi import Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from .db import database
from .models import User, LoginSession, LoginAttempt, now

password_hasher = PasswordHasher()
dummy_hash = password_hasher.hash(secrets.token_urlsafe(32))


def hash_password(password):
    if not 12 <= len(password) <= 128:
        raise ValueError("Use a password of 12–128 characters.")
    return password_hasher.hash(password)


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def attempt_lock(db, email):
    key = digest(email.casefold())
    db.execute(insert(LoginAttempt).values(key=key, failures=0, window_start=now()).on_conflict_do_nothing())
    attempt = db.scalar(select(LoginAttempt).where(LoginAttempt.key == key).with_for_update())
    if attempt.window_start < now() - timedelta(minutes=15):
        attempt.failures, attempt.window_start = 0, now()
    if attempt.failures >= 10:
        db.commit()
        raise HTTPException(429, "Too many attempts. Try again in 15 minutes.")
    return attempt


def password_valid(user, password):
    try:
        valid = password_hasher.verify(user.password_hash if user else dummy_hash, password)
    except (VerificationError, InvalidHashError):
        valid = False
    return bool(user and user.active and valid)


def authenticate(db, email, password, code=""):
    from .mfa import verify_factor

    attempt = attempt_lock(db, email)
    user = db.scalar(select(User).where(User.email == email.casefold()).with_for_update())
    if not password_valid(user, password) or not verify_factor(user, code):
        attempt.failures += 1
        db.commit()
        raise HTTPException(401, "Invalid credentials. Include an authenticator or recovery code if enabled.")
    attempt.failures = 0
    token = secrets.token_urlsafe(48)
    db.add(LoginSession(token_hash=digest(token), user_id=user.id, expires_at=now() + timedelta(hours=8)))
    db.commit()
    return user, token


def current_user(request: Request, db=Depends(database)):
    token = request.cookies.get("lubriflow_session", "")
    session = db.get(LoginSession, digest(token)) if token else None
    user = db.get(User, session.user_id) if session and session.expires_at > now() else None
    if not user or not user.active:
        raise HTTPException(401, "Sign in required.")
    if user.role != 'supplier':
        from .company_access import company_role
        # Enforce explicit revocation on every authenticated request, including legacy home access.
        company_role(db, user, user.tenant_id)
    return user


def staff(request: Request, user=Depends(current_user), db=Depends(database)):
    if user.role == "supplier":
        raise HTTPException(403, "Supplier access is restricted to the portal.")
    from .company_access import company_role
    tenant_id = request.headers.get('x-lubriflow-company', user.tenant_id)
    selected_role = company_role(db, user, tenant_id)
    from .config import settings
    cfg = settings()
    if (cfg.environment == 'production' or cfg.require_privileged_mfa) and selected_role in {'admin', 'finance'} and not user.mfa_secret:
        raise HTTPException(403, 'MFA enrollment required before privileged company access.')
    from .team_access import policy
    from .visibility import restrictions
    from .workflow_steps import effect_digest
    from .models import TeamEntry
    access=restrictions(db,tenant_id,user.id,selected_role)
    from .access_reports import check_report
    check_report(access,request.scope["route"].path if request.scope.get("route") else request.url.path)
    profile=db.get(TeamEntry,(tenant_id,"person",user.id))
    rights=effect_digest([selected_role,access,profile.data if profile else None])
    route=request.scope.get("route")
    private_edit=access.get("automate") and route and route.path in {"/api/assist/workflow","/api/assist/plans/{plan_id}/confirm"}
    if not private_edit and access.get("scope","standard")!="standard" and request.url.path not in ("/api/corrections", "/api/workspace","/api/export","/api/team/clock","/api/team/events"):
        raise HTTPException(403,"Restricted purchasing view.")
    custom = policy(db, tenant_id, user.id, selected_role)
    agent = bool(access.get("automate")) and request.scope.get("route") is not None and request.scope["route"].path in {
        "/api/assist/workflow", "/api/assist/plans/{plan_id}/confirm", "/api/assist/recipes"}
    if custom is not None and not agent and request.method != "GET" and request.url.path not in ("/api/corrections", "/api/workspace", "/api/team"):
        raise HTTPException(403,"This custom role cannot run separate automation or administrative operations.")
    # Request-local authorization context; never assign tenant/role on the persistent identity.
    return SimpleNamespace(access=access,rights=rights,custom=custom,id=user.id, name=user.name, email=user.email,
                           tenant_id=tenant_id, role=selected_role, active=user.active,
                           supplier_id=None, home_tenant_id=user.tenant_id)


def actor(user):
    return dict(id=user.id, name=user.name, role=user.role, **({"custom":user.custom} if getattr(user,"custom",None) is not None else {}))


def role(user, *roles):
    if user.role not in roles:
        raise HTTPException(403, "Your role cannot perform this action.")

def verify_current_rights(db, user):
    """Recheck access after waiting for a workspace lock, before loading records."""
    from .company_access import company_role
    from .models import TeamEntry
    from .visibility import restrictions
    from .workflow_steps import effect_digest

    db.expire_all()
    current = db.get(User, user.id)
    if not current or not current.active or current.role=="supplier":
        raise HTTPException(401, "Sign in required.")
    company_role(db,current,current.tenant_id)
    selected=company_role(db,current,user.tenant_id)
    access=restrictions(db,user.tenant_id,user.id,selected)
    profile=db.get(TeamEntry,(user.tenant_id,"person",user.id))
    if effect_digest([selected,access,profile.data if profile else None])!=user.rights:
        raise HTTPException(403,"Access changed. Refresh your workspace.")
