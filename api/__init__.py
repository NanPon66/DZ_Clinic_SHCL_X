from api.auth import router as auth_router
from api.doctors import router as doctors_router
from api.patients import router as patients_router
from api.users import router as users_router

__all__ = ["auth_router", "doctors_router", "patients_router", "users_router"]
