from collections.abc import Callable

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.enums import UserRole
from app.database.session import get_db
from app.modules.auth.models import AuditLog, GymMember, User
from app.modules.auth.tokens import TokenError, verify_token

bearer = HTTPBearer(auto_error=False)

ROLE_RANK = {UserRole.USER: 0, UserRole.MODERATOR: 1, UserRole.ADMIN: 2}


def current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> User:
    if creds is None:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        claims = verify_token(creds.credentials)
    except TokenError:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, "Invalid token", headers={"WWW-Authenticate": "Bearer"}
        ) from None
    user = db.get(User, claims["sub"])
    email = claims.get("email")
    if user is None:
        # First login: provision a local profile. Roles are never taken from the token.
        admins = {e.lower() for e in get_settings().admin_emails}
        role = UserRole.ADMIN if email and email.lower() in admins else UserRole.USER
        user = User(
            id=claims["sub"],
            email=email,
            role=role,
            display_name=(claims.get("user_metadata") or {}).get("name"),
        )
        db.add(user)
        try:
            db.commit()
        except IntegrityError:
            # a parallel first request provisioned the same user a moment earlier
            db.rollback()
            user = db.get(User, claims["sub"])
            if user is None:
                raise
    elif email and user.email != email:
        user.email = email
        db.commit()
    return user


def require_role(role: UserRole) -> Callable[[User], User]:
    def dep(user: User = Depends(current_user)) -> User:
        if ROLE_RANK[UserRole(user.role)] < ROLE_RANK[role]:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Insufficient role")
        return user

    return dep


def can_manage_gym(db: Session, user: User, gym_id: int) -> bool:
    if user.role == UserRole.ADMIN:
        return True
    return (
        db.scalar(
            select(GymMember.id).where(GymMember.user_id == user.id, GymMember.gym_id == gym_id)
        )
        is not None
    )


def ensure_gym_access(db: Session, user: User, gym_id: int) -> None:
    if not can_manage_gym(db, user, gym_id):
        # 404 rather than 403: don't reveal which resources exist to non-members.
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not found")


def audit(db: Session, actor: User | None, action: str, entity_type: str, entity_id, data=None):
    db.add(
        AuditLog(
            actor_id=actor.id if actor else None,
            action=action,
            entity_type=entity_type,
            entity_id=str(entity_id),
            data=data or {},
        )
    )
