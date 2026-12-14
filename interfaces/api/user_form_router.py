from fastapi import APIRouter, Depends
from fastapi.responses import HTMLResponse

from domain.roles.permissions import Permissions
from .user_deps import require_permission

router = APIRouter(prefix="/create-user", tags=["Формы"])

create_user_html = """
<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <title>Создание пользователя</title>
    <style>
        body { font-family: Arial, sans-serif; max-width: 420px; margin: 40px auto; padding: 20px; }
        .form-group { margin-bottom: 14px; }
        label { display: block; margin-bottom: 5px; font-weight: bold; }
        input { width: 100%; padding: 8px; box-sizing: border-box; border: 1px solid #ccc; border-radius: 4px; }
        button { width: 100%; padding: 10px; background: #007bff; color: #fff; border: none; border-radius: 4px; cursor: pointer; font-size: 16px; }
        button:hover { background: #0056b3; }
        #result { margin-top: 15px; padding: 10px; border-radius: 4px; display: none; }
        .success { background: #d4edda; color: #155724; border: 1px solid #c3e6cb; }
        .error { background: #f8d7da; color: #721c24; border: 1px solid #f5c6cb; }
    </style>
</head>
<body>
    <h2>Создать пользователя</h2>
    <form id="createUserForm" onsubmit="submitForm(event)">
        <div class="form-group">
            <label for="first_name">Имя</label>
            <input type="text" id="first_name" required>
        </div>
        <div class="form-group">
            <label for="last_name">Фамилия</label>
            <input type="text" id="last_name" required>
        </div>
        <div class="form-group">
            <label for="login">Логин</label>
            <input type="text" id="login" required>
        </div>
        <div class="form-group">
            <label for="email">Email</label>
            <input type="email" id="email" required>
        </div>
        <div class="form-group">
            <label for="password">Пароль</label>
            <input type="password" id="password" required>
        </div>
        <button type="submit">Создать</button>
    </form>
    <div id="result"></div>

    <script>
        async function submitForm(event) {
            event.preventDefault();
            const resultDiv = document.getElementById('result');
            resultDiv.style.display = 'none';

            const payload = {
                first_name: document.getElementById('first_name').value,
                last_name: document.getElementById('last_name').value,
                login: document.getElementById('login').value,
                email: document.getElementById('email').value,
                password: document.getElementById('password').value
            };

            try {
                const response = await fetch('/user/create_user', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    credentials: 'include',
                    body: JSON.stringify(payload)
                });

                const data = await response.json();
                resultDiv.style.display = 'block';

                if (response.ok) {
                    resultDiv.className = 'success';
                    resultDiv.textContent = `Пользователь ${data.login} (${data.first_name} ${data.last_name}) создан!`;
                    document.getElementById('createUserForm').reset();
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


@router.get(
    "/",
    response_class=HTMLResponse,
    summary="HTML-форма создания пользователя (требует user:create)",
    dependencies=[Depends(require_permission(Permissions.UserCreate))]
)
async def get_create_user_form():
    return HTMLResponse(content=create_user_html)