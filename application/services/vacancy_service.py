from typing import Optional
import pymysql
from pymysql import Connection


class VacancyService:
    def __init__(self, conn: Connection):
        self.connection = conn

    def get_vacancy_by_id(self, vacancy_id: int) -> dict | None:
        cursor = self.connection.cursor(cursor=pymysql.cursors.DictCursor)
        cursor.execute(
            """
            SELECT 
                v.vacancy_id, v.title, v.topic, v.description, v.salary, 
                v.created_by, v.is_archived, v.created_at,
                u.user_email AS creator_email
            FROM vacancies v
            LEFT JOIN users u ON v.created_by = u.user_id
            WHERE v.vacancy_id = %s
            """,
            (vacancy_id,)
        )
        item = cursor.fetchone()
        cursor.close()
        return item

    def get_vacancies(
        self,
        topic: Optional[str] = None,
        include_archived: bool = False,
        page: int = 1,
        limit: int = 10
    ) -> dict:
        offset = (page - 1) * limit
        conditions = []
        params = []

        if not include_archived:
            conditions.append("v.is_archived = 0")

        if topic:
            conditions.append("v.topic = %s")
            params.append(topic)

        where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""

        cursor = self.connection.cursor(cursor=pymysql.cursors.DictCursor)
        cursor.execute(f"SELECT COUNT(*) AS total FROM vacancies v {where_clause}", tuple(params))
        total = cursor.fetchone()["total"]

        sql = f"""
            SELECT 
                v.vacancy_id, v.title, v.topic, v.description, v.salary, 
                v.created_by, v.is_archived, v.created_at
            FROM vacancies v
            {where_clause}
            ORDER BY v.vacancy_id DESC
            LIMIT %s OFFSET %s
        """
        cursor.execute(sql, tuple([*params, limit, offset]))
        items = list(cursor.fetchall())
        cursor.close()

        return {
            "vacancies": items,
            "total": total,
            "page": page,
            "limit": limit
        }

    def create_vacancy(
        self,
        title: str,
        topic: str,
        created_by: int,
        description: Optional[str] = None,
        salary: Optional[str] = None
    ) -> dict:
        cursor = self.connection.cursor(cursor=pymysql.cursors.DictCursor)
        cursor.execute(
            """
            INSERT INTO vacancies (title, topic, description, salary, created_by, is_archived)
            VALUES (%s, %s, %s, %s, %s, 0)
            """,
            (title, topic, description, salary, created_by)
        )
        self.connection.commit()
        vacancy_id = cursor.lastrowid
        cursor.close()
        return self.get_vacancy_by_id(vacancy_id)

    def apply_to_vacancy(
        self,
        vacancy_id: int,
        applicant_id: int,
        resume_id: int,
        cover_letter: Optional[str] = None
    ) -> dict:
        cursor = self.connection.cursor(cursor=pymysql.cursors.DictCursor)

        cursor.execute(
            "SELECT application_id FROM vacancy_applications WHERE vacancy_id = %s AND user_id = %s",
            (vacancy_id, applicant_id)
        )
        if cursor.fetchone():
            cursor.close()
            raise ValueError("Вы уже откликались на эту вакансию")

        cursor.execute(
            """
            INSERT INTO vacancy_applications (vacancy_id, user_id, resume_id, cover_letter)
            VALUES (%s, %s, %s, %s)
            """,
            (vacancy_id, applicant_id, resume_id, cover_letter)
        )
        self.connection.commit()
        app_id = cursor.lastrowid
        cursor.close()
        return {
            "application_id": app_id,
            "vacancy_id": vacancy_id,
            "user_id": applicant_id,
            "resume_id": resume_id
        }

    def update_vacancy_partial(self, vacancy_id: int, fields_to_update: dict) -> dict | None:
        if not self.get_vacancy_by_id(vacancy_id):
            return None
        if not fields_to_update:
            return self.get_vacancy_by_id(vacancy_id)

        allowed_columns = {"title", "topic", "description", "salary", "is_archived"}
        set_clauses = []
        values = []

        for key, value in fields_to_update.items():
            if key in allowed_columns and value is not None:
                set_clauses.append(f"{key} = %s")
                values.append(int(bool(value)) if key == "is_archived" else value)

        if not set_clauses:
            return self.get_vacancy_by_id(vacancy_id)

        values.append(vacancy_id)
        query = f"UPDATE vacancies SET {', '.join(set_clauses)} WHERE vacancy_id = %s"

        cursor = self.connection.cursor()
        cursor.execute(query, tuple(values))
        self.connection.commit()
        cursor.close()
        return self.get_vacancy_by_id(vacancy_id)

    def archive_vacancy(self, vacancy_id: int) -> dict | None:
        return self.update_vacancy_partial(vacancy_id, {"is_archived": True})

    def delete_vacancy(self, vacancy_id: int) -> bool:
        if not self.get_vacancy_by_id(vacancy_id):
            return False
        cursor = self.connection.cursor()
        cursor.execute("DELETE FROM vacancies WHERE vacancy_id = %s", (vacancy_id,))
        self.connection.commit()
        cursor.close()
        return True