from datetime import datetime, timedelta, timezone
import os
import shutil
import uuid
import pymysql
from pymysql import Connection
from fastapi import HTTPException, UploadFile, status

UPLOAD_DIR = "uploads/user_files"


class FileService:
    def __init__(self, conn: Connection):
        self.connection = conn
        os.makedirs(UPLOAD_DIR, exist_ok=True)

    def upload_user_file(self, user_id: int, file: UploadFile) -> dict:
        original_name = file.filename or "unnamed_file"
        unique_filename = f"{uuid.uuid4().hex}_{original_name}"
        file_path = os.path.join(UPLOAD_DIR, unique_filename)

        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        cursor = self.connection.cursor(cursor=pymysql.cursors.DictCursor)
        try:
            cursor.execute(
                """
                INSERT INTO user_files (file_name, file_path, user_id)
                VALUES (%s, %s, %s)
                """,
                (original_name, file_path, user_id),
            )
            self.connection.commit()
            file_id = cursor.lastrowid
        except Exception:
            self.connection.rollback()
            if os.path.exists(file_path):
                os.remove(file_path)
            raise
        finally:
            cursor.close()

        return {
            "file_id": file_id,
            "file_name": original_name,
            "file_path": file_path,
            "user_id": user_id,
        }

    def get_user_files(self, user_id: int) -> list[dict]:
        cursor = self.connection.cursor(cursor=pymysql.cursors.DictCursor)
        cursor.execute(
            """
            SELECT file_id, file_name, file_path, user_id
            FROM user_files
            WHERE user_id = %s
            ORDER BY file_id DESC
            """,
            (user_id,),
        )
        files = cursor.fetchall()
        cursor.close()
        return list(files)

    def delete_user_file(self, user_id: int, file_id: int) -> None:
        cursor = self.connection.cursor(cursor=pymysql.cursors.DictCursor)
        try:
            cursor.execute(
                "SELECT file_path FROM user_files WHERE file_id = %s AND user_id = %s",
                (file_id, user_id),
            )
            file_record = cursor.fetchone()
            if not file_record:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Файл не найден или у вас нет к нему доступа",
                )

            cursor.execute("DELETE FROM user_files WHERE file_id = %s", (file_id,))
            self.connection.commit()

            file_path = file_record["file_path"]
            if file_path and os.path.exists(file_path):
                os.remove(file_path)
        except Exception:
            self.connection.rollback()
            raise
        finally:
            cursor.close()

    def create_download_link(
        self,
        user_id: int,
        file_id: int,
        is_one_time: bool = False,
        expires_in_minutes: int | None = None,
    ) -> str:
        cursor = self.connection.cursor(cursor=pymysql.cursors.DictCursor)
        try:
            cursor.execute(
                "SELECT file_id FROM user_files WHERE file_id = %s AND user_id = %s",
                (file_id, user_id),
            )
            if not cursor.fetchone():
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Файл не найден или у вас нет к нему доступа",
                )

            expires_at = None
            if expires_in_minutes is not None:
                expires_at = (
                    datetime.now(timezone.utc) + timedelta(minutes=expires_in_minutes)
                ).replace(tzinfo=None)

            token = str(uuid.uuid4())
            cursor.execute(
                """
                INSERT INTO file_links (token, file_id, is_one_time, download_count, expires_at)
                VALUES (%s, %s, %s, 0, %s)
                """,
                (token, file_id, is_one_time, expires_at),
            )
            self.connection.commit()
            return token
        except Exception:
            self.connection.rollback()
            raise
        finally:
            cursor.close()

    def consume_download_link(self, token: str) -> dict:
        cursor = self.connection.cursor(cursor=pymysql.cursors.DictCursor)
        try:
            cursor.execute(
                """
                SELECT 
                    fl.link_id,
                    fl.is_one_time,
                    fl.download_count,
                    fl.expires_at,
                    uf.file_name,
                    uf.file_path
                FROM file_links fl
                JOIN user_files uf ON fl.file_id = uf.file_id
                WHERE fl.token = %s
                FOR UPDATE
                """,
                (token,),
            )
            link = cursor.fetchone()

            if not link:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Ссылка недействительна или не существует",
                )

            now_utc = datetime.now(timezone.utc).replace(tzinfo=None)

            if link["expires_at"] is not None and link["expires_at"] <= now_utc:
                raise HTTPException(
                    status_code=status.HTTP_410_GONE,
                    detail="Срок действия ссылки истёк",
                )

            if link["is_one_time"] and link["download_count"] >= 1:
                raise HTTPException(
                    status_code=status.HTTP_410_GONE,
                    detail="Одноразовая ссылка уже была использована",
                )

            if not os.path.exists(link["file_path"]):
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Файл отсутствует на сервере",
                )

            cursor.execute(
                """
                UPDATE file_links
                SET download_count = download_count + 1
                WHERE link_id = %s
                """,
                (link["link_id"],),
            )
            self.connection.commit()

            return {
                "file_name": link["file_name"],
                "file_path": link["file_path"],
            }
        except Exception:
            self.connection.rollback()
            raise
        finally:
            cursor.close()

    def delete_download_link(self, user_id: int, link_id: int) -> None:
        cursor = self.connection.cursor(cursor=pymysql.cursors.DictCursor)
        try:
            cursor.execute(
                """
                SELECT fl.link_id
                FROM file_links fl
                JOIN user_files uf ON fl.file_id = uf.file_id
                WHERE fl.link_id = %s AND uf.user_id = %s
                """,
                (link_id, user_id),
            )
            if not cursor.fetchone():
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Ссылка не найдена или у вас нет прав на её удаление",
                )

            cursor.execute("DELETE FROM file_links WHERE link_id = %s", (link_id,))
            self.connection.commit()
        except Exception:
            self.connection.rollback()
            raise
        finally:
            cursor.close()

    def get_user_links(
        self,
        user_id: int,
        file_id: int | None = None,
        link_filter: str | None = None,
    ) -> list[dict]:
        cursor = self.connection.cursor(cursor=pymysql.cursors.DictCursor)
        now_utc = datetime.now(timezone.utc).replace(tzinfo=None)

        conditions = ["uf.user_id = %s"]
        params: list = [user_id]

        if file_id is not None:
            conditions.append("fl.file_id = %s")
            params.append(file_id)

        if link_filter == "permanent":
            conditions.append("fl.is_one_time = FALSE")
            conditions.append("(fl.expires_at IS NULL OR fl.expires_at > %s)")
            params.append(now_utc)
        elif link_filter == "one_time":
            conditions.append("fl.is_one_time = TRUE")
            conditions.append("fl.download_count = 0")
            conditions.append("(fl.expires_at IS NULL OR fl.expires_at > %s)")
            params.append(now_utc)
        elif link_filter == "expired_one_time":
            conditions.append("fl.is_one_time = TRUE")
            conditions.append("fl.download_count >= 1")
        elif link_filter == "expired_time":
            conditions.append("fl.expires_at IS NOT NULL")
            conditions.append("fl.expires_at <= %s")
            params.append(now_utc)

        where_clause = " AND ".join(conditions)
        query = f"""
            SELECT 
                fl.link_id,
                fl.token,
                fl.file_id,
                uf.file_name,
                fl.is_one_time,
                fl.download_count,
                fl.expires_at,
                fl.created_at
            FROM file_links fl
            JOIN user_files uf ON fl.file_id = uf.file_id
            WHERE {where_clause}
            ORDER BY fl.link_id DESC
        """

        cursor.execute(query, tuple(params))
        rows = cursor.fetchall()
        cursor.close()

        result = []
        for row in rows:
            if row["expires_at"] is not None and row["expires_at"] <= now_utc:
                link_status = "expired_time"
            elif row["is_one_time"] and row["download_count"] >= 1:
                link_status = "expired_one_time"
            elif row["is_one_time"]:
                link_status = "one_time"
            else:
                link_status = "permanent"

            row["status"] = link_status
            result.append(row)

        return result