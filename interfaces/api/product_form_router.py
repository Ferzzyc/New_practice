from fastapi import APIRouter, Depends
from fastapi.responses import HTMLResponse

from domain.roles.permissions import Permissions
from .user_deps import require_permission

router = APIRouter(prefix="/product-forms", tags=["Формы товаров"])

create_product_html = """
<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <title>Создание товара</title>
    <style>
        body { font-family: Arial, sans-serif; max-width: 460px; margin: 40px auto; padding: 20px; background: #f9f9f9; }
        .card { background: #fff; padding: 24px; border-radius: 8px; box-shadow: 0 2px 8px rgba(0,0,0,0.1); }
        h2 { margin-top: 0; }
        .form-group { margin-bottom: 14px; }
        label { display: block; margin-bottom: 5px; font-weight: bold; }
        input, textarea { width: 100%; padding: 8px; box-sizing: border-box; border: 1px solid #ccc; border-radius: 4px; font-family: inherit; }
        textarea { resize: vertical; min-height: 80px; }
        button { width: 100%; padding: 10px; background: #28a745; color: #fff; border: none; border-radius: 4px; cursor: pointer; font-size: 16px; }
        button:hover { background: #218838; }
        #result { margin-top: 15px; padding: 10px; border-radius: 4px; display: none; }
        .success { background: #d4edda; color: #155724; border: 1px solid #c3e6cb; }
        .error { background: #f8d7da; color: #721c24; border: 1px solid #f5c6cb; }
    </style>
</head>
<body>
    <div class="card">
        <h2>Добавить товар в каталог</h2>
        <form id="createProductForm" onsubmit="createProduct(event)">
            <div class="form-group">
                <label for="product_name">Название товара</label>
                <input type="text" id="product_name" required>
            </div>
            <div class="form-group">
                <label for="category">Категория</label>
                <input type="text" id="category" required>
            </div>
            <div class="form-group">
                <label for="price">Цена</label>
                <input type="number" id="price" step="0.01" min="0.01" required>
            </div>
            <div class="form-group">
                <label for="stock_quantity">Количество на складе</label>
                <input type="number" id="stock_quantity" min="0" value="0" required>
            </div>
            <div class="form-group">
                <label for="description">Описание</label>
                <textarea id="description"></textarea>
            </div>
            <button type="submit">Создать товар</button>
        </form>
        <div id="result"></div>
    </div>

    <script>
        async function createProduct(event) {
            event.preventDefault();
            const resultDiv = document.getElementById('result');
            resultDiv.style.display = 'none';

            const descVal = document.getElementById('description').value.trim();

            const payload = {
                product_name: document.getElementById('product_name').value,
                category: document.getElementById('category').value,
                price: parseFloat(document.getElementById('price').value),
                stock_quantity: parseInt(document.getElementById('stock_quantity').value, 10),
                description: descVal ? descVal : null
            };

            try {
                const response = await fetch('/products/', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    credentials: 'include',
                    body: JSON.stringify(payload)
                });

                const data = await response.json();
                resultDiv.style.display = 'block';

                if (response.ok) {
                    resultDiv.className = 'success';
                    resultDiv.textContent = `${data.message} (ID: ${data.product_id})`;
                    document.getElementById('createProductForm').reset();
                } else {
                    resultDiv.className = 'error';
                    resultDiv.textContent = 'Ошибка: ' + (typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail));
                }
            } catch (err) {
                resultDiv.style.display = 'block';
                resultDiv.className = 'error';
                resultDiv.textContent = 'Ошибка сети: ' + err.message;
            }
        }
    </script>
</body>
</html>
"""

update_product_html = '''
<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <title>Обновление товара</title>
    <style>
        body { font-family: Arial, sans-serif; max-width: 460px; margin: 40px auto; padding: 20px; background: #f9f9f9; }
        .card { background: #fff; padding: 24px; border-radius: 8px; box-shadow: 0 2px 8px rgba(0,0,0,0.1); }
        h2 { margin-top: 0; }
        .form-group { margin-bottom: 14px; }
        label { display: block; margin-bottom: 5px; font-weight: bold; }
        input, select, textarea { width: 100%; padding: 8px; box-sizing: border-box; border: 1px solid #ccc; border-radius: 4px; font-family: inherit; }
        textarea { resize: vertical; min-height: 80px; }
        button { width: 100%; padding: 10px; background: #007bff; color: #fff; border: none; border-radius: 4px; cursor: pointer; font-size: 16px; }
        button:hover { background: #0056b3; }
        button:disabled { background: #ccc; cursor: not-allowed; }
        #result { margin-top: 15px; padding: 10px; border-radius: 4px; display: none; }
        .success { background: #d4edda; color: #155724; border: 1px solid #c3e6cb; }
        .error { background: #f8d7da; color: #721c24; border: 1px solid #f5c6cb; }
    </style>
</head>
<body>
    <div class="card">
        <h2>Обновить данные товара</h2>
        
        <div class="form-group">
            <label for="product_select">Выберите товар из каталога</label>
            <select id="product_select" onchange="fillForm()">
                <option value="">Загрузка товаров...</option>
            </select>
        </div>

        <form id="updateProductForm" onsubmit="updateProduct(event)">
            <div class="form-group">
                <label for="product_name">Название товара</label>
                <input type="text" id="product_name" required>
            </div>
            <div class="form-group">
                <label for="category">Категория</label>
                <input type="text" id="category" required>
            </div>
            <div class="form-group">
                <label for="price">Цена</label>
                <input type="number" id="price" step="0.01" min="0.01" required>
            </div>
            <div class="form-group">
                <label for="stock_quantity">Количество на складе</label>
                <input type="number" id="stock_quantity" min="0" required>
            </div>
            <div class="form-group">
                <label for="description">Описание</label>
                <textarea id="description"></textarea>
            </div>
            <button type="submit" id="submitBtn" disabled>Сохранить изменения</button>
        </form>
        <div id="result"></div>
    </div>

    <script>
        let productsMap = {};

        async function loadProducts() {
            const select = document.getElementById('product_select');
            try {
                const response = await fetch('/products/', { credentials: 'include' });
                if (!response.ok) {
                    select.innerHTML = '<option value="">Ошибка загрузки списка товаров</option>';
                    return;
                }
                const products = await response.json();
                select.innerHTML = '<option value="">-- Выберите товар --</option>';
                productsMap = {};

                products.forEach(p => {
                    productsMap[p.product_id] = p;
                    const opt = document.createElement('option');
                    opt.value = p.product_id;
                    opt.textContent = '[ID: ' + p.product_id + '] ' + p.product_name + ' (' + p.price + ' руб.)';
                    select.appendChild(opt);
                });
            } catch (err) {
                select.innerHTML = '<option value="">Ошибка сети</option>';
            }
        }

        function fillForm() {
            const selectedId = document.getElementById('product_select').value;
            const submitBtn = document.getElementById('submitBtn');
            document.getElementById('result').style.display = 'none';

            if (!selectedId || !productsMap[selectedId]) {
                document.getElementById('updateProductForm').reset();
                submitBtn.disabled = true;
                return;
            }

            const p = productsMap[selectedId];
            document.getElementById('product_name').value = p.product_name;
            document.getElementById('category').value = p.category;
            document.getElementById('price').value = p.price;
            document.getElementById('stock_quantity').value = p.stock_quantity;
            document.getElementById('description').value = p.description || '';
            submitBtn.disabled = false;
        }

        async function updateProduct(event) {
            event.preventDefault();
            const selectedId = document.getElementById('product_select').value;
            if (!selectedId) return;

            const resultDiv = document.getElementById('result');
            resultDiv.style.display = 'none';
            const descVal = document.getElementById('description').value.trim();

            const payload = {
                product_name: document.getElementById('product_name').value,
                category: document.getElementById('category').value,
                price: parseFloat(document.getElementById('price').value),
                stock_quantity: parseInt(document.getElementById('stock_quantity').value, 10),
                description: descVal ? descVal : null
            };

            try {
                const response = await fetch('/products/' + selectedId, {
                    method: 'PUT',
                    headers: { 'Content-Type': 'application/json' },
                    credentials: 'include',
                    body: JSON.stringify(payload)
                });

                const data = await response.json();
                resultDiv.style.display = 'block';

                if (response.ok) {
                    resultDiv.className = 'success';
                    resultDiv.textContent = data.message;
                    await loadProducts();
                    document.getElementById('product_select').value = selectedId;
                } else {
                    resultDiv.className = 'error';
                    resultDiv.textContent = 'Ошибка: ' + (typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail));
                }
            } catch (err) {
                resultDiv.style.display = 'block';
                resultDiv.className = 'error';
                resultDiv.textContent = 'Ошибка сети: ' + err.message;
            }
        }

        loadProducts();
    </script>
</body>
</html>
'''

@router.get(
    "/create",
    response_class=HTMLResponse,
    summary="HTML-форма создания товара (требует product:create)",
    dependencies=[Depends(require_permission(Permissions.ProductCreate))]
)
async def get_create_product_form():
    return HTMLResponse(content=create_product_html)

@router.get(
    "/update",
    response_class=HTMLResponse,
    summary="HTML-форма обновления товара (требует product:update)",
    dependencies=[Depends(require_permission(Permissions.ProductUpdate))]
)
async def get_update_product_form():
    return HTMLResponse(content=update_product_html)

index_product_html = '''
<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <title>Управление товарами</title>
    <style>
        body { font-family: Arial, sans-serif; max-width: 460px; margin: 60px auto; padding: 20px; background: #f9f9f9; }
        .card { background: #fff; padding: 28px; border-radius: 8px; box-shadow: 0 2px 8px rgba(0,0,0,0.1); text-align: center; }
        h2 { margin-top: 0; margin-bottom: 24px; }
        .btn { display: block; width: 100%; padding: 12px; margin-bottom: 12px; box-sizing: border-box; text-decoration: none; color: #fff; border-radius: 4px; font-size: 16px; font-weight: bold; }
        .btn-create { background: #28a745; }
        .btn-create:hover { background: #218838; }
        .btn-update { background: #007bff; }
        .btn-update:hover { background: #0056b3; }
    </style>
</head>
<body>
    <div class="card">
        <h2>Управление каталогом товаров</h2>
        <a href="/product-forms/create" class="btn btn-create">+ Создать новый товар</a>
        <a href="/product-forms/update" class="btn btn-update">✎ Обновить существующий товар</a>
    </div>
</body>
</html>
'''

@router.get(
    "/",
    response_class=HTMLResponse,
    summary="Главная страница форм товаров (требует product:read)",
    dependencies=[Depends(require_permission(Permissions.ProductRead))]
)
async def get_product_forms_index():
    return HTMLResponse(content=index_product_html)
