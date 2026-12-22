import json
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel
from pymysql import Connection

from infrastructure.db.mysql import mysql_conn
from application.services.group_service import GroupService

router = APIRouter(prefix="/groups", tags=["Группы"])


class GroupCreate(BaseModel):
    name: str
    description: Optional[str] = None


class GroupUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None


class GroupMembersUpdate(BaseModel):
    user_ids: list[int]


class GroupOut(BaseModel):
    id: int
    name: str
    description: Optional[str] = None


class GroupDetailOut(GroupOut):
    user_ids: list[int]


@router.get(
    "/",
    response_model=list[GroupOut],
    summary="Получить все группы",
    description="Возвращает список всех групп (только id, название и описание).",
)
def get_all_groups(conn: Connection = Depends(mysql_conn)):
    service = GroupService(conn)
    return service.get_all_groups()


@router.post(
    "/",
    response_model=GroupOut,
    status_code=status.HTTP_201_CREATED,
    summary="Создать группу",
    description="Создает новую группу с названием и опциональным описанием.",
)
def create_group(payload: GroupCreate, conn: Connection = Depends(mysql_conn)):
    service = GroupService(conn)
    return service.create_group(
        name=payload.name, description=payload.description
    )


@router.get(
    "/{group_id}",
    response_model=GroupDetailOut,
    summary="Получить группу по ID",
    description="Возвращает информацию о группе и массив user_id её участников.",
)
def get_group_by_id(group_id: int, conn: Connection = Depends(mysql_conn)):
    service = GroupService(conn)
    group = service.get_group_by_id(group_id)
    if not group:
        raise HTTPException(status_code=404, detail="Группа не найдена")
    return group


@router.patch(
    "/{group_id}",
    response_model=GroupOut,
    summary="Обновить информацию о группе",
    description="Частично обновляет название и/или описание группы.",
)
def update_group(
    group_id: int,
    payload: GroupUpdate,
    conn: Connection = Depends(mysql_conn),
):
    service = GroupService(conn)
    updated = service.update_group_partial(
        group_id, payload.model_dump(exclude_unset=True)
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Группа не найдена")
    return updated


@router.delete(
    "/{group_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Удалить группу",
    description="Удаляет саму группу и все связи пользователей с ней.",
)
def delete_group(group_id: int, conn: Connection = Depends(mysql_conn)):
    service = GroupService(conn)
    deleted = service.delete_group(group_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Группа не найдена")
    return None


@router.put(
    "/{group_id}/members",
    response_model=GroupDetailOut,
    summary="Обновить участников группы",
    description="Стирает всех текущих участников группы и записывает переданный массив user_id.",
)
def update_group_members(
    group_id: int,
    payload: GroupMembersUpdate,
    conn: Connection = Depends(mysql_conn),
):
    service = GroupService(conn)
    try:
        updated = service.update_group_members(group_id, payload.user_ids)
    except Exception as e:
        raise HTTPException(
            status_code=400,
            detail=f"Ошибка обновления участников (проверьте существование user_id): {e}",
        )

    if not updated:
        raise HTTPException(status_code=404, detail="Группа не найдена")
    return updated


@router.get(
    "/{group_id}/members/export",
    summary="Экспортировать участников группы",
    description="Формирует и скачивает JSON-файл со списком всех пользователей выбранной группы.",
    responses={
        200: {
            "content": {"application/json": {}},
            "description": "JSON-файл со списком участников группы",
        }
    },
)
def export_group_members(group_id: int, conn: Connection = Depends(mysql_conn)):
    service = GroupService(conn)
    users = service.get_group_members_export(group_id)
    if users is None:
        raise HTTPException(status_code=404, detail="Группа не найдена")

    payload = {"users": users}
    json_content = json.dumps(payload, ensure_ascii=False, indent=2)

    return Response(
        content=json_content,
        media_type="application/json",
        headers={
            "Content-Disposition": f'attachment; filename="group_{group_id}_members.json"'
        },
    )
