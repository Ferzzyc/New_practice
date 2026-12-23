from fastapi import FastAPI
from interfaces.api.user_router import router as user_router
from interfaces.api.menu_router import router as menu_router
from interfaces.api.role_router import router as role_router
from interfaces.api.product_router import router as product_router
from interfaces.api.cart_router import router as cart_router
from interfaces.api.chat_router import router as chat_router
from interfaces.api.user_form_router import router as user_form_router
from interfaces.api.product_form_router import router as product_form_router
from interfaces.api.vacancy_router import router as vacancy_router
from interfaces.api.resume_router import router as resume_router
from interfaces.api.group_router import router as group_router
from interfaces.api.file_router import router as file_router

app = FastAPI(title="Sakovskii API")

app.include_router(user_router)
app.include_router(menu_router)
app.include_router(role_router)
app.include_router(product_router)
app.include_router(cart_router)
app.include_router(chat_router)
app.include_router(user_form_router)
app.include_router(product_form_router)
app.include_router(vacancy_router)
app.include_router(resume_router)
app.include_router(group_router)
app.include_router(file_router)

#uvicorn main:app --reload
#uv run fastapi dev