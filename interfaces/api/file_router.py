from fastapi import APIRouter, Depends, File, Request, UploadFile, status
from fastapi.responses import FileResponse
from pydantic import BaseModel
from pymysql import Connection

from infrastructure.db.mysql import mysql_conn
from application.services.file_service import FileService
from interfaces.api.user_deps import get_current_user

router = APIRouter(prefix="/files", tags=["Файлы пользователей"])


class UserFileOut(BaseModel):
    file_id: int
    file_name: str
    file_path: str
    user_id: int


class DownloadLinkOut(BaseModel):
    url: str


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