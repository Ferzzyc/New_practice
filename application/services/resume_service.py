import json
from typing import Optional
import pymysql
from pymysql import Connection

class ResumeService:
    def __init__(self, conn: Connection):
        self.connection = conn

    def _deserialize_resume(self, row: dict | None) -> dict | None:
        if not row:
            return None
        if isinstance(row.get("work_experience"), str):
            row["work_experience"] = json.loads(row["work_experience"])
        if isinstance(row.get("skills"), str):
            row["skills"] = json.loads(row["skills"])
        return row

    def get_resume_by_id(self, resume_id: int) -> dict | None:
        cursor = self.connection.cursor(cursor=pymysql.cursors.DictCursor)
        cursor.execute(
            """
            SELECT resume_id, user_id, full_name, phone, email, work_experience, skills, created_at
            FROM resumes
            WHERE resume_id = %s
            """,
            (resume_id,)
        )
        row = cursor.fetchone()
        cursor.close()
        return self._deserialize_resume(row)

    def get_all_resumes(self) -> list[dict]:
        cursor = self.connection.cursor(cursor=pymysql.cursors.DictCursor)
        cursor.execute(
            """
            SELECT resume_id, user_id, full_name, phone, email, work_experience, skills, created_at
            FROM resumes
            ORDER BY resume_id DESC
            """
        )
        rows = cursor.fetchall()
        cursor.close()
        return [self._deserialize_resume(row) for row in rows]

    def create_resume(
        self,
        user_id: int,
        full_name: str,
        phone: str,
        email: str,
        work_experience: list[dict],
        skills: list[str]
    ) -> dict:
        cursor = self.connection.cursor()
        cursor.execute(
            """
            INSERT INTO resumes (user_id, full_name, phone, email, work_experience, skills)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (
                user_id,
                full_name,
                phone,
                email,
                json.dumps(work_experience, ensure_ascii=False),
                json.dumps(skills, ensure_ascii=False)
            )
        )
        self.connection.commit()
        resume_id = cursor.lastrowid
        cursor.close()
        return self.get_resume_by_id(resume_id)

    def update_resume_partial(self, resume_id: int, fields_to_update: dict) -> dict | None:
        if not fields_to_update:
            return self.get_resume_by_id(resume_id)

        allowed_columns = {"full_name", "phone", "email", "work_experience", "skills"}
        set_clauses = []
        values = []

        for key, value in fields_to_update.items():
            if key in allowed_columns and value is not None:
                set_clauses.append(f"{key} = %s")
                if key in {"work_experience", "skills"}:
                    values.append(json.dumps(value, ensure_ascii=False))
                else:
                    values.append(value)

        if not set_clauses:
            return self.get_resume_by_id(resume_id)

        values.append(resume_id)
        query = f"UPDATE resumes SET {', '.join(set_clauses)} WHERE resume_id = %s"

        cursor = self.connection.cursor()
        cursor.execute(query, tuple(values))
        self.connection.commit()
        cursor.close()
        return self.get_resume_by_id(resume_id)

    def delete_resume(self, resume_id: int) -> bool:
        cursor = self.connection.cursor()
        cursor.execute("DELETE FROM resumes WHERE resume_id = %s", (resume_id,))
        self.connection.commit()
        affected = cursor.rowcount
        cursor.close()
        return affected > 0