from schemas.appointments import (
    AppointmentCreate,
    AppointmentOut,
    AppointmentUpdate,
    TimeSlotOut,
)
from schemas.auth import (
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    TokenPairOut,
    UserMeOut,
)
from schemas.common import ErrorDetail, ErrorResponse, MessageResponse, PaginatedResponse
from schemas.doctors import DoctorCreate, DoctorOut, DoctorUpdate
from schemas.drugs import DrugInfoOut
from schemas.medical_records import (
    MedicalRecordCreate,
    MedicalRecordOut,
    MedicalRecordUpdate,
)
from schemas.patients import PatientCreate, PatientOut, PatientUpdate
from schemas.users import UserCreate, UserOut, UserUpdate

__all__ = [
    "AppointmentCreate",
    "AppointmentOut",
    "AppointmentUpdate",
    "DoctorCreate",
    "DoctorOut",
    "DoctorUpdate",
    "DrugInfoOut",
    "ErrorDetail",
    "ErrorResponse",
    "LoginRequest",
    "MedicalRecordCreate",
    "MedicalRecordOut",
    "MedicalRecordUpdate",
    "MessageResponse",
    "PaginatedResponse",
    "PatientCreate",
    "PatientOut",
    "PatientUpdate",
    "RefreshRequest",
    "RegisterRequest",
    "TimeSlotOut",
    "TokenPairOut",
    "UserCreate",
    "UserMeOut",
    "UserOut",
    "UserUpdate",
]
