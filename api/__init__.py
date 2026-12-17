from api.appointments import router as appointments_router
from api.auth import router as auth_router
from api.doctors import router as doctors_router
from api.drugs import router as drugs_router
from api.medical_records import router as medical_records_router
from api.patients import router as patients_router
from api.users import router as users_router

__all__ = [
    "appointments_router",
    "auth_router",
    "doctors_router",
    "drugs_router",
    "medical_records_router",
    "patients_router",
    "users_router",
]
