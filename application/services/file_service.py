import os
import shutil
import uuid
import pymysql
from pymysql import Connection
from fastapi import UploadFile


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
