from enum import Enum


class Permissions(Enum):
    UserRead = "user:read"
    UserWrite = "user:write"
    UserUpdate = "user:update"
    UserDelete = "user:delete"