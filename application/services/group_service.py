from typing import Optional
import pymysql
from pymysql import Connection


class GroupService:
    def __init__(self, conn: Connection):
        self.connection = conn

    def get_all_groups(self) -> list[dict]:
        cursor = self.connection.cursor(cursor=pymysql.cursors.DictCursor)
        cursor.execute(
            """
            SELECT 
                group_id AS id,
                group_name AS name,
                group_description AS description
            FROM `groups`
            ORDER BY group_id DESC
            """
        )
        groups = cursor.fetchall()
        cursor.close()
        return list(groups)

    def get_group_by_id(self, group_id: int) -> dict | None:
        cursor = self.connection.cursor(cursor=pymysql.cursors.DictCursor)
        cursor.execute(
            """
            SELECT 
                group_id AS id,
                group_name AS name,
                group_description AS description
            FROM `groups`
            WHERE group_id = %s
            """,
            (group_id,)
        )
        group = cursor.fetchone()
        if not group:
            cursor.close()
            return None

        cursor.execute(
            """
            SELECT user_id
            FROM group_users
            WHERE group_id = %s
            """,
            (group_id,)
        )
        members = cursor.fetchall()
        cursor.close()

        group["user_ids"] = [row["user_id"] for row in members]
        return group

    def create_group(self, name: str, description: Optional[str] = None) -> dict:
        cursor = self.connection.cursor(cursor=pymysql.cursors.DictCursor)
        cursor.execute(
            """
            INSERT INTO `groups` (group_name, group_description)
            VALUES (%s, %s)
            """,
            (name, description)
        )
        self.connection.commit()
        group_id = cursor.lastrowid
        cursor.close()

        return {
            "id": group_id,
            "name": name,
            "description": description
        }

    def update_group_partial(self, group_id: int, fields_to_update: dict) -> dict | None:
        existing = self.get_group_by_id(group_id)
        if not existing:
            return None

        column_map = {
            "name": "group_name",
            "description": "group_description"
        }

        set_clauses = []
        values = []

        for key, value in fields_to_update.items():
            if key in column_map and value is not None:
                set_clauses.append(f"{column_map[key]} = %s")
                values.append(value)

        if not set_clauses:
            return {
                "id": existing["id"],
                "name": existing["name"],
                "description": existing["description"]
            }

        values.append(group_id)
        query = f"UPDATE `groups` SET {', '.join(set_clauses)} WHERE group_id = %s"

        cursor = self.connection.cursor()
        cursor.execute(query, tuple(values))
        self.connection.commit()
        cursor.close()

        updated = self.get_group_by_id(group_id)
        return {
            "id": updated["id"],
            "name": updated["name"],
            "description": updated["description"]
        }

    def update_group_members(self, group_id: int, user_ids: list[int]) -> dict | None:
        if not self.get_group_by_id(group_id):
            return None

        cursor = self.connection.cursor()
        try:
            cursor.execute("DELETE FROM group_users WHERE group_id = %s", (group_id,))

            unique_ids = list(set(user_ids))
            if unique_ids:
                cursor.executemany(
                    "INSERT INTO group_users (group_id, user_id) VALUES (%s, %s)",
                    [(group_id, uid) for uid in unique_ids]
                )

            self.connection.commit()
        except Exception:
            self.connection.rollback()
            raise
        finally:
            cursor.close()

        return self.get_group_by_id(group_id)

    def delete_group(self, group_id: int) -> bool:
        if not self.get_group_by_id(group_id):
            return False

        cursor = self.connection.cursor()
        cursor.execute("DELETE FROM group_users WHERE group_id = %s", (group_id,))
        cursor.execute("DELETE FROM `groups` WHERE group_id = %s", (group_id,))
        self.connection.commit()
        cursor.close()
        return True

    def get_group_members_export(self, group_id: int) -> list[dict] | None:
        cursor = self.connection.cursor(cursor=pymysql.cursors.DictCursor)

        cursor.execute("SELECT group_id FROM `groups` WHERE group_id = %s", (group_id,))
        if not cursor.fetchone():
            cursor.close()
            return None

        cursor.execute(
            """
            SELECT 
                u.user_id,
                u.user_first_name,
                u.user_last_name,
                u.user_login,
                u.user_email
            FROM users u
            INNER JOIN group_users gu ON u.user_id = gu.user_id
            WHERE gu.group_id = %s
            ORDER BY u.user_id ASC
            """,
            (group_id,)
        )
        users = cursor.fetchall()
        cursor.close()
        return list(users)
