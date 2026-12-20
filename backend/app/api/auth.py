from datetime import datetime, timedelta, timezone
import secrets
from typing import List
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session, joinedload
from slowapi import Limiter
from slowapi.util import get_remote_address
from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import (
    create_access_token,
    get_current_user,
    hash_password,
    require_roles,
    verify_password,
)
from app.models.models import Department, Profile, User
from app.schemas.schemas import (
    ForgotPasswordRequest,
    LoginRequest,
    ProfileUpdateRequest,
    ResetPasswordRequest,
    UserCreateRequest,
)
from app.services.audit_service import record_audit

router = APIRouter(tags=["Authentication & Users"])
settings = get_settings()
limiter = Limiter(key_func=get_remote_address)


def _serialize_user(user: User) -> dict:
    profile = user.profile
    return {
        "id": str(user.id),
        "email": user.email,
        "role": user.role,
        "is_active": user.is_active,
        "is_demo": user.is_demo,
        "last_login_at": user.last_login_at.isoformat() if user.last_login_at else None,
        "profile": {
            "full_name": profile.full_name if profile else user.email.split("@")[0],
            "phone": profile.phone if profile else None,
            "designation": profile.designation if profile else None,
            "department_id": profile.department_id if profile else None,
            "department_name": profile.department.name if profile and profile.department else None,
            "preferences": profile.preferences if profile else {"theme": "light"},
        },
    }


@router.post("/auth/login")
@limiter.limit("20/minute")
def login(request: Request, payload: LoginRequest, db: Session = Depends(get_db)):
    user = (
        db.query(User)
        .options(joinedload(User.profile).joinedload(Profile.department))
        .filter(User.email == payload.email.lower().strip())
        .first()
    )
    if not user or not verify_password(payload.password, user.password_hash):
        record_audit(
            db,
            action="LOGIN_FAILED",
            entity_type="auth",
            entity_id=payload.email,
            details={"reason": "invalid_credentials"},
            ip_address=request.client.host if request.client else None,
        )
        db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.")

    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User account is deactivated.")

    if user.is_demo and not settings.demo_accounts_allowed:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Demonstration accounts are disabled in production mode.",
        )

    user.last_login_at = datetime.now(timezone.utc)
    record_audit(
        db,
        action="LOGIN_SUCCESS",
        entity_type="user",
        entity_id=str(user.id),
        user=user,
        details={"role": user.role},
        ip_address=request.client.host if request.client else None,
    )
    db.commit()

    token = create_access_token(user)
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": _serialize_user(user),
    }


@router.post("/auth/logout")
def logout(request: Request, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    record_audit(
        db,
        action="LOGOUT",
        entity_type="user",
        entity_id=str(current_user.id),
        user=current_user,
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    return {"message": "Logged out successfully."}


@router.post("/auth/forgot-password")
@limiter.limit("10/minute")
def forgot_password(request: Request, payload: ForgotPasswordRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower().strip()).first()
    reset_token_preview = None
    if user:
        token = secrets.token_urlsafe(24)
        user.reset_token = token
        user.reset_token_expires_at = datetime.now(timezone.utc) + timedelta(hours=1)
        record_audit(
            db,
            action="PASSWORD_RESET_REQUESTED",
            entity_type="user",
            entity_id=str(user.id),
            user=user,
            ip_address=request.client.host if request.client else None,
        )
        db.commit()
        if settings.demo_accounts_allowed:
            reset_token_preview = token

    resp = {"message": "If an account with that email exists, password reset instructions have been issued."}
    if reset_token_preview:
        resp["dev_reset_token"] = reset_token_preview
    return resp


@router.post("/auth/reset-password")
@limiter.limit("10/minute")
def reset_password(request: Request, payload: ResetPasswordRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.reset_token == payload.token).first()
    if not user or not user.reset_token_expires_at or user.reset_token_expires_at < datetime.now(timezone.utc):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired reset token.")

    user.password_hash = hash_password(payload.new_password)
    user.reset_token = None
    user.reset_token_expires_at = None
    record_audit(
        db,
        action="PASSWORD_RESET_COMPLETED",
        entity_type="user",
        entity_id=str(user.id),
        user=user,
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    return {"message": "Password reset successfully. You may now sign in."}


@router.get("/auth/demo-status")
def get_demo_status():
    return {
        "demo_enabled": settings.demo_accounts_allowed,
        "environment": settings.APP_ENV,
    }


@router.get("/auth/me")
def get_me(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    user = (
        db.query(User)
        .options(joinedload(User.profile).joinedload(Profile.department))
        .filter(User.id == current_user.id)
        .first()
    )
    return _serialize_user(user)


@router.get("/profile")
def get_profile(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    user = (
        db.query(User)
        .options(joinedload(User.profile).joinedload(Profile.department))
        .filter(User.id == current_user.id)
        .first()
    )
    return _serialize_user(user)


@router.patch("/profile")
def update_profile(
    payload: ProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = db.query(Profile).filter(Profile.user_id == current_user.id).first()
    if not profile:
        profile = Profile(user_id=current_user.id, full_name=payload.full_name or current_user.email)
        db.add(profile)

    if payload.full_name is not None:
        profile.full_name = payload.full_name
    if payload.phone is not None:
        profile.phone = payload.phone
    if payload.designation is not None:
        profile.designation = payload.designation
    if payload.department_id is not None:
        profile.department_id = payload.department_id
    if payload.preferences is not None:
        merged = dict(profile.preferences or {})
        merged.update(payload.preferences)
        profile.preferences = merged

    record_audit(db, action="PROFILE_UPDATED", entity_type="profile", entity_id=str(current_user.id), user=current_user)
    db.commit()
    db.refresh(profile)
    return _serialize_user(current_user)


@router.get("/users")
def list_users(
    role: str | None = None,
    _: User = Depends(require_roles(["admin", "hod"])),
    db: Session = Depends(get_db),
):
    q = db.query(User).options(joinedload(User.profile).joinedload(Profile.department))
    if role:
        q = q.filter(User.role == role)
    users = q.order_by(User.created_at.desc()).all()
    return [_serialize_user(u) for u in users]


@router.post("/users", status_code=status.HTTP_201_CREATED)
def create_user_by_admin(
    payload: UserCreateRequest,
    admin_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    email_clean = payload.email.lower().strip()
    if db.query(User).filter(User.email == email_clean).first():
        raise HTTPException(status_code=400, detail="A user with this email already exists.")

    if payload.department_id and not db.query(Department).filter(Department.id == payload.department_id).first():
        raise HTTPException(status_code=404, detail="Department not found.")

    user = User(
        email=email_clean,
        password_hash=hash_password(payload.password),
        role=payload.role,
        is_active=True,
        is_demo=False,
    )
    db.add(user)
    db.flush()

    profile = Profile(
        user_id=user.id,
        full_name=payload.full_name,
        designation=payload.designation or payload.role.title(),
        department_id=payload.department_id,
        phone=payload.phone,
    )
    db.add(profile)
    record_audit(
        db,
        action="USER_CREATED",
        entity_type="user",
        entity_id=str(user.id),
        user=admin_user,
        details={"email": email_clean, "role": payload.role},
    )
    db.commit()
    db.refresh(user)
    return _serialize_user(user)


@router.patch("/users/{user_id}/toggle-active")
def toggle_user_active(
    user_id: UUID,
    admin_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    target = db.query(User).filter(User.id == user_id).first()
    if not target:
        raise HTTPException(status_code=404, detail="User not found.")
    if target.id == admin_user.id:
        raise HTTPException(status_code=400, detail="Cannot deactivate your own active admin account.")
    target.is_active = not target.is_active
    record_audit(
        db,
        action="USER_STATUS_TOGGLED",
        entity_type="user",
        entity_id=str(target.id),
        user=admin_user,
        details={"is_active": target.is_active},
    )
    db.commit()
    return {"id": str(target.id), "is_active": target.is_active}
