from typing import Union
from fastapi import Cookie, HTTPException, Depends
from infrastructure.db.mysql import get_async_conn
from application.services.session_service import SessionService
from domain.roles.permissions import Permissions


def check_session(session_id: str | None = Cookie(default=None, alias="session_id")) -> str:
    if session_id is None:
        raise HTTPException(status_code=401, detail="User is not logged in")

    with get_async_conn() as conn:
        if SessionService(conn).check_session(session_id):
            return session_id
        else:
            raise HTTPException(status_code=401, detail="Invalid or expired session")


def require_permission(required_permissions: Union[Permissions, list[Permissions]]):
    if isinstance(required_permissions, Permissions):
        perms_list = [required_permissions]
    else:
        perms_list = required_permissions

    allowed_perm_names = [perm.value for perm in perms_list]

    def permission_checker(session_id: str = Depends(check_session)) -> str:
        with get_async_conn() as conn:
            with conn.cursor() as cursor:
                placeholders = ", ".join(["%s"] * len(allowed_perm_names))
                sql = f"""
                    SELECT 1
                    FROM users_sessions s
                    JOIN user_roles ur ON s.user_id = ur.user_id
                    JOIN role_permissions rp ON ur.role_id = rp.role_id
                    JOIN permission p ON rp.permission_id = p.permission_id
                    WHERE s.user_session_id = %s
                    AND s.expires_at > UTC_TIMESTAMP()
                    AND p.permission_name IN ({placeholders})
                    LIMIT 1
                """
                cursor.execute(sql, [session_id, *allowed_perm_names])
                if not cursor.fetchone():
                    raise HTTPException(
                        status_code=403,
                        detail="Access denied. Insufficient permissions."
                    )
        return session_id

    return permission_checker
