import pymysql
from pymysql import Connection
from fastapi import APIRouter, HTTPException, Depends, Request
from pydantic import BaseModel, Field

from infrastructure.db.mysql import mysql_conn

router = APIRouter(prefix="/cart", tags=["Корзина"])

def get_current_user_id(request: Request) -> int:
    user_id = request.session.get("user_id")
    if not user_id:
        raise HTTPException(
            status_code=401,
            detail="Пользователь не авторизован"
        )
    return user_id

class CartAddSchema(BaseModel):
    product_id: int = Field(..., example=1)
    count: int = Field(default=1, gt=0, example=1)

class CartUpdateCountSchema(BaseModel):
    count: int = Field(..., gt=0, example=2)

@router.get("/", summary="Получить корзину пользователя")
async def get_user_cart(
    user_id: int = Depends(get_current_user_id),
    conn: Connection = Depends(mysql_conn)
):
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

@router.post("/", status_code=201, summary="Добавить товар в корзину")
async def add_to_cart(
    item: CartAddSchema,
    user_id: int = Depends(get_current_user_id),
    conn: Connection = Depends(mysql_conn)
):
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

@router.put("/{cart_id}", summary="Изменить количество товара в корзине")
async def update_cart_item_count(
    cart_id: int,
    data: CartUpdateCountSchema,
    user_id: int = Depends(get_current_user_id),
    conn: Connection = Depends(mysql_conn)
):
    with conn.cursor() as cursor:
        sql = "UPDATE Cart SET count = %s WHERE cart_id = %s AND user_id = %s"
        affected = cursor.execute(sql, (data.count, cart_id, user_id))
        conn.commit()
        if affected == 0:
            raise HTTPException(status_code=404, detail="Позиция в корзине не найдена")
        return {"message": "Количество товара обновлено"}

@router.delete("/{cart_id}", summary="Удалить позицию из корзины")
async def delete_cart_item(
    cart_id: int,
    user_id: int = Depends(get_current_user_id),
    conn: Connection = Depends(mysql_conn)
):
    with conn.cursor() as cursor:
        sql = "DELETE FROM Cart WHERE cart_id = %s AND user_id = %s"
        affected = cursor.execute(sql, (cart_id, user_id))
        conn.commit()
        if affected == 0:
            raise HTTPException(status_code=404, detail="Позиция в корзине не найдена")
        return {"message": "Позиция удалена из корзины"}
