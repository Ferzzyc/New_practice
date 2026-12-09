from enum import Enum

class Permissions(Enum):
    UserRead = "user:read"
    UserCreate = "user:create"
    UserUpdate = "user:update"
    UserDelete = "user:delete"