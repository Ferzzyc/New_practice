from typing import Optional
from pymysql import Connection
from fastapi import APIRouter, HTTPException, Depends, Query, BackgroundTasks
from pydantic import BaseModel, Field
from fastapi import APIRouter, HTTPException, Depends, Query, BackgroundTasks, Request
from application.services.resume_service import ResumeService

from infrastructure.db.mysql import mysql_conn
from infrastructure.email.smtp_sender import EmailSender
from domain.roles.permissions import Permissions
from application.services.vacancy_service import VacancyService
from .user_deps import require_permission, get_current_user

router = APIRouter(prefix="/vacancies", tags=["Вакансии"])


class VacancyCreateSchema(BaseModel):
    title: str = Field(..., min_length=1, max_length=150, example="Python Backend Developer")
    topic: str = Field(..., min_length=1, max_length=100, example="IT")
    description: Optional[str] = Field(None, example="Разработка API на FastAPI и MySQL")
    salary: Optional[str] = Field(None, example="от 150 000 руб.")


class VacancyUpdateSchema(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=150)
    topic: Optional[str] = Field(None, min_length=1, max_length=100)
    description: Optional[str] = None
    salary: Optional[str] = None
    is_archived: Optional[bool] = None


class VacancyApplySchema(BaseModel):
    resume_id: int = Field(..., example=1, description="ID вашего резюме")
    cover_letter: Optional[str] = Field(None, max_length=2000, example="Здравствуйте! Хочу откликнуться на вакансию.")



@router.get("/", summary="Получить список вакансий (доступно всем)")
async def get_all_vacancies(
    topic: Optional[str] = Query(None, description="Фильтр по теме (например: IT, Бухгалтерия, Производство)"),
    include_archived: bool = Query(False, description="Показывать ли архивные вакансии"),
    page: int = Query(1, ge=1, description="Номер страницы"),
    limit: int = Query(10, ge=1, le=100, description="Количество вакансий на странице"),
    conn: Connection = Depends(mysql_conn)
):
    service = VacancyService(conn)
    return service.get_vacancies(
        topic=topic,
        include_archived=include_archived,
        page=page,
        limit=limit
    )


@router.post(
    "/",
    status_code=201,
    summary="Создать вакансию (требует vacancy:create)",
    dependencies=[Depends(require_permission(Permissions.VacancyCreate))]
)
async def create_vacancy(
    vacancy: VacancyCreateSchema,
    current_user: dict = Depends(get_current_user),
    conn: Connection = Depends(mysql_conn)
):
    service = VacancyService(conn)
    created = service.create_vacancy(
        title=vacancy.title,
        topic=vacancy.topic,
        created_by=current_user["user_id"],
        description=vacancy.description,
        salary=vacancy.salary
    )
    return created


@router.post(
    "/{vacancy_id}/apply",
    status_code=201,
    summary="Откликнуться на вакансию с указанием резюме"
)
async def apply_to_vacancy(
    vacancy_id: int,
    application_data: VacancyApplySchema,
    request: Request,
    background_tasks: BackgroundTasks,
    current_user: dict = Depends(get_current_user),
    conn: Connection = Depends(mysql_conn)
):
    vacancy_service = VacancyService(conn)
    vacancy = vacancy_service.get_vacancy_by_id(vacancy_id)

    if not vacancy:
        raise HTTPException(status_code=404, detail="Вакансия не найдена")
    if vacancy["is_archived"]:
        raise HTTPException(status_code=400, detail="Нельзя откликнуться на архивную вакансию")

    resume_service = ResumeService(conn)
    resume = resume_service.get_resume_by_id(application_data.resume_id)
    if not resume:
        raise HTTPException(status_code=404, detail="Резюме не найдено")
    if resume["user_id"] != current_user["user_id"]:
        raise HTTPException(status_code=403, detail="Вы можете прикрепить только своё резюме")

    try:
        application = vacancy_service.apply_to_vacancy(
            vacancy_id=vacancy_id,
            applicant_id=current_user["user_id"],
            resume_id=application_data.resume_id,
            cover_letter=application_data.cover_letter
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    base_url = str(request.base_url).rstrip("/")
    resume_url = f"{base_url}/resume/{application_data.resume_id}"

    creator_email = vacancy.get("creator_email")
    if creator_email:
        email_sender = EmailSender()
        background_tasks.add_task(
            email_sender.send_vacancy_application_email,
            recipient_email=creator_email,
            vacancy_title=vacancy["title"],
            applicant_id=current_user["user_id"],
            applicant_login=current_user["user_login"],
            resume_url=resume_url,
            cover_letter=application_data.cover_letter
        )

    return {
        "message": "Отклик успешно отправлен",
        "application": application,
        "resume_url": resume_url,
        "email_notification_queued": bool(creator_email)
    }


@router.patch(
    "/{vacancy_id}",
    summary="Обновить вакансию (требует vacancy:update)",
    dependencies=[Depends(require_permission(Permissions.VacancyUpdate))]
)
async def update_vacancy(
    vacancy_id: int,
    vacancy_data: VacancyUpdateSchema,
    conn: Connection = Depends(mysql_conn)
):
    service = VacancyService(conn)
    fields = vacancy_data.model_dump(exclude_unset=True)
    updated = service.update_vacancy_partial(vacancy_id, fields)
    if updated is None:
        raise HTTPException(status_code=404, detail="Вакансия не найдена")
    return updated


@router.patch(
    "/{vacancy_id}/archive",
    summary="Перенести вакансию в архив (требует vacancy:update)",
    dependencies=[Depends(require_permission(Permissions.VacancyUpdate))]
)
async def archive_vacancy(
    vacancy_id: int,
    conn: Connection = Depends(mysql_conn)
):
    service = VacancyService(conn)
    archived = service.archive_vacancy(vacancy_id)
    if archived is None:
        raise HTTPException(status_code=404, detail="Вакансия не найдена")
    return {"message": "Вакансия перенесена в архив", "vacancy": archived}


@router.delete(
    "/{vacancy_id}",
    summary="Удалить вакансию навсегда (требует vacancy:delete)",
    dependencies=[Depends(require_permission(Permissions.VacancyDelete))]
)
async def delete_vacancy(
    vacancy_id: int,
    conn: Connection = Depends(mysql_conn)
):
    service = VacancyService(conn)
    deleted = service.delete_vacancy(vacancy_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Вакансия не найдена")
    return {"message": f"Вакансия {vacancy_id} удалена"}
