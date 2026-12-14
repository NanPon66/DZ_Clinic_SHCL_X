from enum import Enum
from typing import Any


class ErrorCode(str, Enum):
    NOT_FOUND = "NOT_FOUND"
    DOCTOR_NOT_FOUND = "DOCTOR_NOT_FOUND"
    PATIENT_NOT_FOUND = "PATIENT_NOT_FOUND"
    APPOINTMENT_NOT_FOUND = "APPOINTMENT_NOT_FOUND"
    MEDICAL_RECORD_NOT_FOUND = "MEDICAL_RECORD_NOT_FOUND"
    USER_NOT_FOUND = "USER_NOT_FOUND"
    DRUG_NOT_FOUND = "DRUG_NOT_FOUND"
    LAB_RESULT_NOT_FOUND = "LAB_RESULT_NOT_FOUND"
    CONFLICT = "CONFLICT"
    SCHEDULE_CONFLICT = "SCHEDULE_CONFLICT"
    PATIENT_SCHEDULE_CONFLICT = "PATIENT_SCHEDULE_CONFLICT"
    DUPLICATE_ENTITY = "DUPLICATE_ENTITY"
    VALIDATION_ERROR = "VALIDATION_ERROR"
    SCHEDULE_OUT_OF_HOURS = "SCHEDULE_OUT_OF_HOURS"
    INVALID_APPOINTMENT_STATE = "INVALID_APPOINTMENT_STATE"
    DOCTOR_INACTIVE = "DOCTOR_INACTIVE"
    INVALID_FILE = "INVALID_FILE"
    UNAUTHORIZED = "UNAUTHORIZED"
    FORBIDDEN = "FORBIDDEN"
    EXTERNAL_SERVICE_ERROR = "EXTERNAL_SERVICE_ERROR"


class AppException(Exception):
    def __init__(
        self,
        status_code: int,
        error_code: ErrorCode | str,
        message: str,
        details: Any = None,
    ) -> None:
        self.status_code = status_code
        self.error_code = error_code.value if isinstance(error_code, ErrorCode) else error_code
        self.message = message
        self.details = details
        super().__init__(message)


class NotFoundException(AppException):
    def __init__(
        self,
        message: str = "Ресурс не найден",
        error_code: ErrorCode | str = ErrorCode.NOT_FOUND,
        details: Any = None,
    ) -> None:
        super().__init__(status_code=404, error_code=error_code, message=message, details=details)


class DoctorNotFoundException(NotFoundException):
    def __init__(self, message: str = "Врач не найден", details: Any = None) -> None:
        super().__init__(message=message, error_code=ErrorCode.DOCTOR_NOT_FOUND, details=details)


class PatientNotFoundException(NotFoundException):
    def __init__(self, message: str = "Пациент не найден", details: Any = None) -> None:
        super().__init__(message=message, error_code=ErrorCode.PATIENT_NOT_FOUND, details=details)


class AppointmentNotFoundException(NotFoundException):
    def __init__(self, message: str = "Запись на приём не найдена", details: Any = None) -> None:
        super().__init__(message=message, error_code=ErrorCode.APPOINTMENT_NOT_FOUND, details=details)


class MedicalRecordNotFoundException(NotFoundException):
    def __init__(self, message: str = "Медицинская запись не найдена", details: Any = None) -> None:
        super().__init__(message=message, error_code=ErrorCode.MEDICAL_RECORD_NOT_FOUND, details=details)


class UserNotFoundException(NotFoundException):
    def __init__(self, message: str = "Пользователь не найден", details: Any = None) -> None:
        super().__init__(message=message, error_code=ErrorCode.USER_NOT_FOUND, details=details)


class DrugNotFoundException(NotFoundException):
    def __init__(self, message: str = "Препарат не найден", details: Any = None) -> None:
        super().__init__(message=message, error_code=ErrorCode.DRUG_NOT_FOUND, details=details)


class ConflictException(AppException):
    def __init__(
        self,
        message: str = "Конфликт данных",
        error_code: ErrorCode | str = ErrorCode.CONFLICT,
        details: Any = None,
    ) -> None:
        super().__init__(status_code=409, error_code=error_code, message=message, details=details)


class ScheduleConflictException(ConflictException):
    def __init__(self, message: str = "Конфликт расписания врача", details: Any = None) -> None:
        super().__init__(message=message, error_code=ErrorCode.SCHEDULE_CONFLICT, details=details)


class PatientScheduleConflictException(ConflictException):
    def __init__(self, message: str = "Конфликт расписания пациента", details: Any = None) -> None:
        super().__init__(message=message, error_code=ErrorCode.PATIENT_SCHEDULE_CONFLICT, details=details)


class DuplicateEntityException(ConflictException):
    def __init__(self, message: str = "Запись уже существует", details: Any = None) -> None:
        super().__init__(message=message, error_code=ErrorCode.DUPLICATE_ENTITY, details=details)


class ValidationException(AppException):
    def __init__(
        self,
        message: str = "Ошибка валидации",
        error_code: ErrorCode | str = ErrorCode.VALIDATION_ERROR,
        details: Any = None,
    ) -> None:
        super().__init__(status_code=400, error_code=error_code, message=message, details=details)


class ScheduleOutOfHoursException(ValidationException):
    def __init__(
        self,
        message: str = "Время приёма выходит за пределы рабочего графика врача",
        details: Any = None,
    ) -> None:
        super().__init__(message=message, error_code=ErrorCode.SCHEDULE_OUT_OF_HOURS, details=details)


class InvalidAppointmentStateException(ValidationException):
    def __init__(
        self,
        message: str = "Недопустимое изменение статуса записи",
        details: Any = None,
    ) -> None:
        super().__init__(message=message, error_code=ErrorCode.INVALID_APPOINTMENT_STATE, details=details)


class DoctorInactiveException(ValidationException):
    def __init__(self, message: str = "Врач неактивен", details: Any = None) -> None:
        super().__init__(message=message, error_code=ErrorCode.DOCTOR_INACTIVE, details=details)


class InvalidFileException(ValidationException):
    def __init__(self, message: str = "Некорректный файл", details: Any = None) -> None:
        super().__init__(message=message, error_code=ErrorCode.INVALID_FILE, details=details)


class UnauthorizedException(AppException):
    def __init__(
        self,
        message: str = "Требуется авторизация",
        error_code: ErrorCode | str = ErrorCode.UNAUTHORIZED,
        details: Any = None,
    ) -> None:
        super().__init__(status_code=401, error_code=error_code, message=message, details=details)


class ForbiddenException(AppException):
    def __init__(
        self,
        message: str = "Недостаточно прав",
        error_code: ErrorCode | str = ErrorCode.FORBIDDEN,
        details: Any = None,
    ) -> None:
        super().__init__(status_code=403, error_code=error_code, message=message, details=details)


class ExternalServiceException(AppException):
    def __init__(
        self,
        message: str = "Внешний сервис недоступен",
        error_code: ErrorCode | str = ErrorCode.EXTERNAL_SERVICE_ERROR,
        details: Any = None,
    ) -> None:
        super().__init__(status_code=502, error_code=error_code, message=message, details=details)
