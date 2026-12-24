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
            SELECT 
                file_id,
                file_name,
                file_path,
                user_id
            FROM user_files
            WHERE user_id = %s
            ORDER BY file_id DESC
            """,
            (user_id,),
        )
        files = cursor.fetchall()
        cursor.close()
        return list(files)

    def create_download_link(self, user_id: int, file_id: int, is_one_time: bool) -> str:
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

            token = str(uuid.uuid4())
            cursor.execute(
                """
                INSERT INTO file_links (token, file_id, is_one_time, download_count)
                VALUES (%s, %s, %s, 0)
                """,
                (token, file_id, is_one_time),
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

            if link["is_one_time"] and link["download_count"] >= 1:
                raise HTTPException(
                    status_code=status.HTTP_410_GONE,
                    detail="Срок действия одноразовой ссылки истёк (файл уже был скачан)",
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