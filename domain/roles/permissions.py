from enum import Enum

class Permissions(Enum):
    #User
    UserRead = "user:read"
    UserCreate = "user:create"
    UserUpdate = "user:update"
    UserDelete = "user:delete"

    #Role
    RoleRead = "role:read"
    RoleCreate = "role:create"
    RoleUpdate = "role:update"
    RoleDelete = "role:delete"

    #Menu
    MenuRead = "menu:read"
    MenuCreate = "menu:create"
    MenuUpdate = "menu:update"
    MenuDelete = "menu:delete"

    #Product
    ProductRead = "product:read"
    ProductCreate = "product:create"
    ProductUpdate = "product:update"
    ProductDelete = "product:delete"

    #Cart
    CartRead = "cart:read"
    CartCreate = "cart:create"
    CartUpdate = "cart:update"
    CartDelete = "cart:delete"

    #Vacancy
    VacancyCreate = "vacancy:create"
    VacancyUpdate = "vacancy:update"
    VacancyDelete = "vacancy:delete"