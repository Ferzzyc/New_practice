import pymysql
from pymysql.cursors import DictCursor
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel

from domain.roles.permissions import Permissions
from .user_deps import require_permission

router = APIRouter(tags=["Roles"])

DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": "Admin123",
    "database": "primer_db",
    "charset": "utf8mb4",
    "cursorclass": DictCursor
}

def get_db_connection():
    return pymysql.connect(**DB_CONFIG)

class RoleSchema(BaseModel):
    role_name: str

class AssignRoleSchema(BaseModel):
    user_id: int
    role_id: int

@router.get(
    "/api/roles",
    summary="Получить все роли (требует role:read)",
    dependencies=[Depends(require_permission(Permissions.RoleRead))]
)
def get_all_roles():
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT * FROM roles ORDER BY role_id ASC")
            return cursor.fetchall()
    finally:
        conn.close()

@router.post(
    "/api/roles",
    status_code=201,
    summary="Создать роль (требует role:create)",
    dependencies=[Depends(require_permission(Permissions.RoleCreate))]
)
def create_role(role: RoleSchema):
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("INSERT INTO roles (role_name) VALUES (%s)", (role.role_name,))
            conn.commit()
            return {"role_id": cursor.lastrowid, "role_name": role.role_name}
    except pymysql.IntegrityError:
        raise HTTPException(status_code=400, detail="Роль с таким именем уже существует")
    finally:
        conn.close()

@router.put(
    "/api/roles/{role_id}",
    summary="Обновить роль (требует role:update)",
    dependencies=[Depends(require_permission(Permissions.RoleUpdate))]
)
def update_role(role_id: int, role: RoleSchema):
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            affected = cursor.execute(
                "UPDATE roles SET role_name = %s WHERE role_id = %s",
                (role.role_name, role_id)
            )
            conn.commit()
            if affected == 0:
                raise HTTPException(status_code=404, detail="Роль не найдена")
            return {"message": "Роль обновлена"}
    finally:
        conn.close()

@router.delete(
    "/api/roles/{role_id}",
    summary="Удалить роль (требует role:delete)",
    dependencies=[Depends(require_permission(Permissions.RoleDelete))]
)
def delete_role(role_id: int):
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            affected = cursor.execute("DELETE FROM roles WHERE role_id = %s", (role_id,))
            conn.commit()
            if affected == 0:
                raise HTTPException(status_code=404, detail="Роль не найдена")
            return {"message": "Роль удалена"}
    finally:
        conn.close()

@router.post(
    "/api/users/assign-role",
    status_code=201,
    summary="Присвоить роль пользователю (требует role:update)",
    dependencies=[Depends(require_permission(Permissions.RoleUpdate))]
)
def assign_role_to_user(data: AssignRoleSchema):
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            sql = "INSERT INTO user_roles (user_id, role_id) VALUES (%s, %s)"
            cursor.execute(sql, (data.user_id, data.role_id))
            conn.commit()
            return {"message": "Роль успешно назначена пользователю"}
    except pymysql.IntegrityError:
        raise HTTPException(status_code=400, detail="Пользователь/роль не найдены или роль уже назначена")
    finally:
        conn.close()
