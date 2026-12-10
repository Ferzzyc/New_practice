import pymysql
from pymysql import Connection
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field

from infrastructure.db.mysql import mysql_conn
from domain.roles.permissions import Permissions
from .user_deps import require_permission

router = APIRouter(prefix="/cart", tags=["Корзина"])


def get_user_id_by_session(
    session_id: str,
    conn: Connection
) -> int:
    with conn.cursor() as cursor:
        sql = """
            SELECT user_id
            FROM users_sessions
            WHERE user_session_id = %s
              AND expires_at > UTC_TIMESTAMP()
            LIMIT 1
        """
        cursor.execute(sql, (session_id,))
        row = cursor.fetchone()
        if not row:
            raise HTTPException(status_code=401, detail="Invalid or expired session")
        return row["user_id"] if isinstance(row, dict) else row[0]


class CartAddSchema(BaseModel):
    product_id: int = Field(..., example=1)
    count: int = Field(default=1, gt=0, example=1)


class CartUpdateCountSchema(BaseModel):
    count: int = Field(..., gt=0, example=2)


@router.get("/", summary="Получить корзину пользователя (требует cart:read)")
async def get_user_cart(
    session_id: str = Depends(require_permission(Permissions.CartRead)),
    conn: Connection = Depends(mysql_conn)
):
    user_id = get_user_id_by_session(session_id, conn)
    with conn.cursor() as cursor:
        sql = """
            SELECT
                c.cart_id,
                c.product_id,
                p.product_name,
                p.price,
                c.count,
                (p.price * c.count) AS total_price
            FROM Cart c
            JOIN products p ON c.product_id = p.product_id
            WHERE c.user_id = %s
            ORDER BY c.cart_id DESC
        """
        cursor.execute(sql, (user_id,))
        return cursor.fetchall()


@router.post("/", status_code=201, summary="Добавить товар в корзину (требует cart:create)")
async def add_to_cart(
    item: CartAddSchema,
    session_id: str = Depends(require_permission(Permissions.CartCreate)),
    conn: Connection = Depends(mysql_conn)
):
    user_id = get_user_id_by_session(session_id, conn)
    try:
        with conn.cursor() as cursor:
            sql = """
                INSERT INTO Cart (user_id, product_id, count)
                VALUES (%s, %s, %s)
                ON DUPLICATE KEY UPDATE count = count + VALUES(count)
            """
            cursor.execute(sql, (user_id, item.product_id, item.count))
            conn.commit()
            return {"message": "Товар добавлен в корзину"}
    except pymysql.IntegrityError:
        raise HTTPException(status_code=404, detail="Товар не найден")


@router.put("/{cart_id}", summary="Изменить количество товара в корзине (требует cart:update)")
async def update_cart_item_count(
    cart_id: int,
    data: CartUpdateCountSchema,
    session_id: str = Depends(require_permission(Permissions.CartUpdate)),
    conn: Connection = Depends(mysql_conn)
):
    user_id = get_user_id_by_session(session_id, conn)
    with conn.cursor() as cursor:
        sql = "UPDATE Cart SET count = %s WHERE cart_id = %s AND user_id = %s"
        affected = cursor.execute(sql, (data.count, cart_id, user_id))
        conn.commit()
        if affected == 0:
            raise HTTPException(status_code=404, detail="Позиция в корзине не найдена")
        return {"message": "Количество товара обновлено"}


@router.delete("/{cart_id}", summary="Удалить позицию из корзины (требует cart:delete)")
async def delete_cart_item(
    cart_id: int,
    session_id: str = Depends(require_permission(Permissions.CartDelete)),
    conn: Connection = Depends(mysql_conn)
):
    user_id = get_user_id_by_session(session_id, conn)
    with conn.cursor() as cursor:
        sql = "DELETE FROM Cart WHERE cart_id = %s AND user_id = %s"
        affected = cursor.execute(sql, (cart_id, user_id))
        conn.commit()
        if affected == 0:
            raise HTTPException(status_code=404, detail="Позиция в корзине не найдена")
        return {"message": "Позиция удалена из корзины"}