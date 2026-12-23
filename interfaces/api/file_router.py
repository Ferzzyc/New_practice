from fastapi import APIRouter, Depends, File, UploadFile, status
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


@router.get(
    "/",
    response_model=list[UserFileOut],
    summary="Список файлов текущего пользователя",
    description="Возвращает все файлы, загруженные авторизованным пользователем.",
)
def get_my_files(
    conn: Connection = Depends(mysql_conn),
    current_user: dict = Depends(get_current_user),
):
    service = FileService(conn)
    user_id = current_user["user_id"] if isinstance(current_user, dict) else current_user.user_id
    return service.get_user_files(user_id)


@router.post(
    "/upload",
    response_model=UserFileOut,
    status_code=status.HTTP_201_CREATED,
    summary="Загрузить файл",
    description="Сохраняет файл на диск и привязывает его к текущему авторизованному пользователю.",
)
def upload_file(
    file: UploadFile = File(...),
    conn: Connection = Depends(mysql_conn),
    current_user: dict = Depends(get_current_user),
):
    service = FileService(conn)
    user_id = current_user["user_id"] if isinstance(current_user, dict) else current_user.user_id
    return service.upload_user_file(user_id=user_id, file=file)