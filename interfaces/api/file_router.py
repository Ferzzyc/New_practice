from datetime import datetime
from enum import Enum
from fastapi import APIRouter, Depends, File, Query, Request, UploadFile, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from pymysql import Connection

from infrastructure.db.mysql import mysql_conn
from application.services.file_service import FileService
from interfaces.api.user_deps import get_current_user

router = APIRouter(prefix="/files", tags=["Файлы пользователей"])

class LinkFilterEnum(str, Enum):
    permanent = "permanent"
    one_time = "one_time"
    expired_one_time = "expired_one_time"
    expired_time = "expired_time"


class UserFileOut(BaseModel):
    file_id: int
    file_name: str
    file_path: str
    user_id: int


class DownloadLinkOut(BaseModel):
    url: str


class TemporaryLinkCreate(BaseModel):
    expires_in_minutes: int = Field(
        ...,
        gt=0,
        le=525600,
        description="Время жизни ссылки в минутах",
        examples=[60],
    )


class FileLinkItemOut(BaseModel):
    link_id: int
    file_id: int
    file_name: str
    url: str
    is_one_time: bool
    download_count: int
    status: LinkFilterEnum
    expires_at: datetime | None
    created_at: datetime


def _extract_user_id(current_user) -> int:
    return current_user["user_id"] if isinstance(current_user, dict) else current_user.user_id

@router.get(
    "/",
    response_model=list[UserFileOut],
    summary="Список файлов текущего пользователя",
)
def get_my_files(
    conn: Connection = Depends(mysql_conn),
    current_user=Depends(get_current_user),
):
    service = FileService(conn)
    return service.get_user_files(_extract_user_id(current_user))


@router.post(
    "/upload",
    response_model=UserFileOut,
    status_code=status.HTTP_201_CREATED,
    summary="Загрузить файл",
)
def upload_file(
    file: UploadFile = File(...),
    conn: Connection = Depends(mysql_conn),
    current_user=Depends(get_current_user),
):
    service = FileService(conn)
    return service.upload_user_file(user_id=_extract_user_id(current_user), file=file)


@router.delete(
    "/{file_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Удалить файл из базы и с сервера",
)
def delete_file(
    file_id: int,
    conn: Connection = Depends(mysql_conn),
    current_user=Depends(get_current_user),
):
    service = FileService(conn)
    service.delete_user_file(user_id=_extract_user_id(current_user), file_id=file_id)


@router.post(
    "/{file_id}/one-time-link",
    response_model=DownloadLinkOut,
    summary="Создать одноразовую ссылку на скачивание",
)
def generate_one_time_link(
    file_id: int,
    request: Request,
    conn: Connection = Depends(mysql_conn),
    current_user=Depends(get_current_user),
):
    service = FileService(conn)
    token = service.create_download_link(
        user_id=_extract_user_id(current_user),
        file_id=file_id,
        is_one_time=True,
    )
    download_url = str(request.url_for("download_file_by_token", token=token))
    return {"url": download_url}

@router.post(
    "/{file_id}/permanent-link",
    response_model=DownloadLinkOut,
    summary="Создать постоянную ссылку на скачивание",
)
def generate_permanent_link(
    file_id: int,
    request: Request,
    conn: Connection = Depends(mysql_conn),
    current_user=Depends(get_current_user),
):
    service = FileService(conn)
    token = service.create_download_link(
        user_id=_extract_user_id(current_user),
        file_id=file_id,
        is_one_time=False,
    )
    download_url = str(request.url_for("download_file_by_token", token=token))
    return {"url": download_url}


@router.post(
    "/{file_id}/temporary-link",
    response_model=DownloadLinkOut,
    summary="Создать ссылку с ограниченным сроком действия",
)
def generate_temporary_link(
    file_id: int,
    payload: TemporaryLinkCreate,
    request: Request,
    conn: Connection = Depends(mysql_conn),
    current_user=Depends(get_current_user),
):
    service = FileService(conn)
    token = service.create_download_link(
        user_id=_extract_user_id(current_user),
        file_id=file_id,
        is_one_time=False,
        expires_in_minutes=payload.expires_in_minutes,
    )
    download_url = str(request.url_for("download_file_by_token", token=token))
    return {"url": download_url}

@router.get(
    "/links",
    response_model=list[FileLinkItemOut],
    summary="Получить сгенерированные ссылки с фильтрацией",
)
def get_generated_links(
    request: Request,
    file_id: int | None = Query(default=None, description="Фильтр по ID файла"),
    link_type: LinkFilterEnum | None = Query(
        default=None,
        description="Фильтр по типу/статусу: permanent, one_time, expired_one_time, expired_time",
    ),
    conn: Connection = Depends(mysql_conn),
    current_user=Depends(get_current_user),
):
    service = FileService(conn)
    links = service.get_user_links(
        user_id=_extract_user_id(current_user),
        file_id=file_id,
        link_filter=link_type.value if link_type else None,
    )
    for item in links:
        item["url"] = str(request.url_for("download_file_by_token", token=item.pop("token")))
    return links


@router.delete(
    "/links/{link_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Удалить существующую ссылку",
)
def delete_link(
    link_id: int,
    conn: Connection = Depends(mysql_conn),
    current_user=Depends(get_current_user),
):
    service = FileService(conn)
    service.delete_download_link(user_id=_extract_user_id(current_user), link_id=link_id)


@router.get(
    "/download/{token}",
    name="download_file_by_token",
    summary="Скачать файл по UUID-ссылке",
)
def download_file_by_token(
    token: str,
    conn: Connection = Depends(mysql_conn),
):
    service = FileService(conn)
    file_info = service.consume_download_link(token)
    return FileResponse(
        path=file_info["file_path"],
        filename=file_info["file_name"],
        media_type="application/octet-stream",
    )