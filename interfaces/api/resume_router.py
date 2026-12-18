from typing import Optional
from pymysql import Connection
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field, EmailStr

from infrastructure.db.mysql import mysql_conn
from application.services.resume_service import ResumeService
from .user_deps import get_current_user

router = APIRouter(prefix="/resume", tags=["Резюме"])

class WorkExperienceItem(BaseModel):
    period: str = Field(..., example="2022–2024")
    position: str = Field(..., example="Python Developer")
    responsibilities: str = Field(..., example="Разработка REST API на FastAPI, оптимизация SQL-запросов")

class ResumeCreateSchema(BaseModel):
    full_name: str = Field(..., min_length=1, max_length=200, example="Иванов Иван Иванович")
    phone: str = Field(..., min_length=5, max_length=50, example="+7 999 123-45-67")
    email: EmailStr = Field(..., example="ivanov@example.com")
    work_experience: list[WorkExperienceItem] = Field(default_factory=list)
    skills: list[str] = Field(default_factory=list, example=["Python", "FastAPI", "MySQL", "Git"])

class ResumeUpdateSchema(BaseModel):
    full_name: Optional[str] = Field(None, min_length=1, max_length=200)
    phone: Optional[str] = Field(None, min_length=5, max_length=50)
    email: Optional[EmailStr] = None
    work_experience: Optional[list[WorkExperienceItem]] = None
    skills: Optional[list[str]] = None

@router.post(
    "/",
    status_code=201,
    summary="Создать резюме (только для авторизованных пользователей)"
)
async def create_resume(
    resume_data: ResumeCreateSchema,
    current_user: dict = Depends(get_current_user),
    conn: Connection = Depends(mysql_conn)
):
    service = ResumeService(conn)
    exp_list = [item.model_dump() for item in resume_data.work_experience]
    return service.create_resume(
        user_id=current_user["user_id"],
        full_name=resume_data.full_name,
        phone=resume_data.phone,
        email=str(resume_data.email),
        work_experience=exp_list,
        skills=resume_data.skills
    )

@router.get(
    "/",
    summary="Получить список всех резюме (для авторизованных пользователей)",
    dependencies=[Depends(get_current_user)]
)
async def get_all_resumes(conn: Connection = Depends(mysql_conn)):
    service = ResumeService(conn)
    return {"resumes": service.get_all_resumes()}

@router.get(
    "/{resume_id}",
    summary="Просмотр резюме по ID (доступно всем пользователям)"
)
async def get_resume_by_id(
    resume_id: int,
    conn: Connection = Depends(mysql_conn)
):
    service = ResumeService(conn)
    resume = service.get_resume_by_id(resume_id)
    if not resume:
        raise HTTPException(status_code=404, detail="Резюме не найдено")
    return resume

@router.patch(
    "/{resume_id}",
    summary="Обновить своё резюме"
)
async def update_resume(
    resume_id: int,
    resume_data: ResumeUpdateSchema,
    current_user: dict = Depends(get_current_user),
    conn: Connection = Depends(mysql_conn)
):
    service = ResumeService(conn)
    existing = service.get_resume_by_id(resume_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Резюме не найдено")
    if existing["user_id"] != current_user["user_id"]:
        raise HTTPException(status_code=403, detail="Вы можете редактировать только своё резюме")

    fields = resume_data.model_dump(exclude_unset=True)
    if "email" in fields and fields["email"] is not None:
        fields["email"] = str(fields["email"])

    return service.update_resume_partial(resume_id, fields)

@router.delete(
    "/{resume_id}",
    summary="Удалить своё резюме"
)
async def delete_resume(
    resume_id: int,
    current_user: dict = Depends(get_current_user),
    conn: Connection = Depends(mysql_conn)
):
    service = ResumeService(conn)
    existing = service.get_resume_by_id(resume_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Резюме не найдено")
    if existing["user_id"] != current_user["user_id"]:
        raise HTTPException(status_code=403, detail="Вы можете удалить только своё резюме")

    service.delete_resume(resume_id)
    return {"message": f"Резюме {resume_id} удалено"}
