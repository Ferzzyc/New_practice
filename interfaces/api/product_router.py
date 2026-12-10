from typing import Optional
from pymysql import Connection
from fastapi import APIRouter, HTTPException, Depends, Query
from pydantic import BaseModel, Field

from infrastructure.db.mysql import mysql_conn
from domain.roles.permissions import Permissions
from .user_deps import require_permission

router = APIRouter(prefix="/products", tags=["Каталог товаров"])


class ProductCreateSchema(BaseModel):
    product_name: str = Field(..., example="Механическая клавиатура Keychron K2")
    category: str = Field(..., example="Периферия")
    price: float = Field(..., gt=0, example=8990.00)
    stock_quantity: int = Field(default=0, ge=0, example=15)
    description: Optional[str] = Field(None, example="Беспроводная механическая клавиатура с подсветкой")


class ProductUpdateSchema(BaseModel):
    product_name: str
    category: str
    price: float = Field(..., gt=0)
    stock_quantity: int = Field(..., ge=0)
    description: Optional[str] = None


@router.get(
    "/",
    summary="Получить все товары (требует product:read)",
    dependencies=[Depends(require_permission(Permissions.ProductRead))]
)
async def get_all_products(
    name: Optional[str] = Query(None, description="Фильтр по названию товара"),
    conn: Connection = Depends(mysql_conn)
):
    with conn.cursor() as cursor:
        if name:
            sql = "SELECT * FROM products WHERE product_name LIKE %s ORDER BY product_id DESC"
            cursor.execute(sql, (f"%{name}%",))
        else:
            sql = "SELECT * FROM products ORDER BY product_id DESC"
            cursor.execute(sql)
        return cursor.fetchall()


@router.post(
    "/",
    status_code=201,
    summary="Создать товар (требует product:create)",
    dependencies=[Depends(require_permission(Permissions.ProductCreate))]
)
async def create_product(product: ProductCreateSchema, conn: Connection = Depends(mysql_conn)):
    with conn.cursor() as cursor:
        sql = """
            INSERT INTO products (product_name, category, price, stock_quantity, description)
            VALUES (%s, %s, %s, %s, %s)
        """
        cursor.execute(sql, (
            product.product_name,
            product.category,
            product.price,
            product.stock_quantity,
            product.description
        ))
        conn.commit()
        return {
            "product_id": cursor.lastrowid,
            "message": "Товар успешно добавлен в каталог"
        }


@router.put(
    "/{product_id}",
    summary="Обновить товар (требует product:update)",
    dependencies=[Depends(require_permission(Permissions.ProductUpdate))]
)
async def update_product(
    product_id: int,
    product: ProductUpdateSchema,
    conn: Connection = Depends(mysql_conn)
):
    with conn.cursor() as cursor:
        sql = """
            UPDATE products SET
                product_name = %s,
                category = %s,
                price = %s,
                stock_quantity = %s,
                description = %s
            WHERE product_id = %s
        """
        affected = cursor.execute(sql, (
            product.product_name,
            product.category,
            product.price,
            product.stock_quantity,
            product.description,
            product_id
        ))
        conn.commit()
        if affected == 0:
            raise HTTPException(status_code=404, detail="Товар не найден")
        return {"message": "Данные товара обновлены"}


@router.delete(
    "/{product_id}",
    summary="Удалить товар (требует product:delete)",
    dependencies=[Depends(require_permission(Permissions.ProductDelete))]
)
async def delete_product(product_id: int, conn: Connection = Depends(mysql_conn)):
    with conn.cursor() as cursor:
        affected = cursor.execute("DELETE FROM products WHERE product_id = %s", (product_id,))
        conn.commit()
        if affected == 0:
            raise HTTPException(status_code=404, detail="Товар не найден")
        return {"message": "Товар удален из каталога"}