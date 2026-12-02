import pymysql
from typing import Optional
from pymysql import Connection
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field

from infrastructure.db.mysql import mysql_conn
from .role_router import require_role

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

@router.get("/", summary="Получить все товары")
async def get_all_products(conn: Connection = Depends(mysql_conn)):
    with conn.cursor() as cursor:
        cursor.execute("SELECT * FROM products ORDER BY product_id DESC")
        return cursor.fetchall()

@router.post(
    "/",
    status_code=201,
    summary="Создать товар",
    dependencies=[Depends(require_role("admin"))]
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
    summary="Обновить товар",
    dependencies=[Depends(require_role("admin"))]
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
    summary="Удалить товар",
    dependencies=[Depends(require_role("admin"))]
)
async def delete_product(product_id: int, conn: Connection = Depends(mysql_conn)):
    with conn.cursor() as cursor:
        affected = cursor.execute("DELETE FROM products WHERE product_id = %s", (product_id,))
        conn.commit()
        if affected == 0:
            raise HTTPException(status_code=404, detail="Товар не найден")
        return {"message": "Товар удален из каталога"}

class AssignProductRoleSchema(BaseModel):
    product_id: int
    role_id: int

@router.post(
    "/assign-role",
    status_code=201,
    summary="Присвоить роль товару",
    dependencies=[Depends(require_role("admin"))]
)
async def assign_role_to_product(
    data: AssignProductRoleSchema,
    conn: Connection = Depends(mysql_conn)
):
    try:
        with conn.cursor() as cursor:
            sql = "INSERT INTO product_roles (product_id, role_id) VALUES (%s, %s)"
            cursor.execute(sql, (data.product_id, data.role_id))
            conn.commit()
            return {"message": "Роль успешно присвоена товару"}
    except pymysql.IntegrityError:
        raise HTTPException(
            status_code=400,
            detail="Товар или роль не найдены, либо эта роль уже присвоена товару"
        )

@router.get("/{product_id}/roles", summary="Узнать роли товара")
async def get_product_roles(product_id: int, conn: Connection = Depends(mysql_conn)):
    with conn.cursor() as cursor:
        # Проверяем, существует ли сам товар
        cursor.execute("SELECT 1 FROM products WHERE product_id = %s", (product_id,))
        if not cursor.fetchone():
            raise HTTPException(status_code=404, detail="Товар не найден")

        sql = """
            SELECT r.role_id, r.role_name
            FROM roles r
            JOIN product_roles pr ON r.role_id = pr.role_id
            WHERE pr.product_id = %s
            ORDER BY r.role_id ASC
        """
        cursor.execute(sql, (product_id,))
        return cursor.fetchall()
