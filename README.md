# Clinic REST API («Клиника»)

Асинхронный REST API для автоматизации работы клиники: управление врачами, пациентами, запись на приём с проверкой расписания, ведение истории болезней, поиск информации о лекарствах через OpenFDA и загрузка результатов анализов (PDF) в S3-хранилище MinIO.

## Стек технологий

- **Python 3.12** & **FastAPI** (полный `async/await`, Swagger UI `/docs`, ReDoc `/redoc`)
- **PostgreSQL** + **SQLAlchemy 2.0 (asyncpg)**
- **Pydantic v2** & **pydantic-settings** (валидация запросов/ответов и конфигурация)
- **JWT (`PyJWT`)** + **bcrypt** (Access/Refresh токены, отзыв токенов, RBAC-роли `admin`, `doctor`, `patient`)
- **Redis** (кэширование GET-запросов и чёрный список отозванных refresh-токенов с мягким fallback)
- **MinIO (S3)** через **aioboto3** (адаптер для загрузки и скачивания PDF-анализов)
- **OpenFDA API** через **httpx** (адаптер для поиска информации о препаратах)
- **Docker** & **Docker Compose**

## Архитектура проекта

Проект построен по слоистой архитектуре с внедрением зависимостей через `Depends()`:

```text
Роуты (api/) → Сервисы (services/) → Репозитории (repositories/) → БД (models/)
                                  ↘ Адаптеры (adapters/drug_api, adapters/file_storage)
```

- `api/` — обработка HTTP-запросов, валидация параметров и проверка прав доступа.
- `services/` — вся бизнес-логика (проверка расписания, пересечений, прав владения, кэширование).
- `repositories/` — инкапсуляция SQLAlchemy-запросов к PostgreSQL (без бизнес-логики).
- `models/` — ORM-модели (`User`, `Doctor`, `Patient`, `Appointment`, `MedicalRecord`) со связями через `ForeignKey`.
- `schemas/` — Pydantic-схемы входных и выходных данных.
- `adapters/` — внешние интеграции через паттерн Adapter (OpenFDA, MinIO S3).
- `core/` — настройки, подключение к БД, безопасность (`bcrypt`, JWT), кэш, кастомные исключения, единый обработчик ошибок, CORS и middleware логирования с `X-Request-ID`.

## Структура папок

```text
clinic-api/
├── adapters/
│   ├── drug_api/          # Адаптер внешнего API лекарств (OpenFDA)
│   └── file_storage/      # Адаптер S3-хранилища (MinIO)
├── api/                   # Роутеры FastAPI (/api/v1/...)
├── core/                  # Конфиг, БД, DI, безопасность, исключения, middleware, кэш
├── models/                # SQLAlchemy ORM-модели
├── repositories/          # Репозитории для работы с БД
├── schemas/               # Pydantic-модели
├── services/              # Бизнес-логика
├── main.py                # Точка входа FastAPI
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
└── .env.example
```

## Переменные окружения

Скопируйте `.env.example` в `.env` и при необходимости измените значения:

```bash
cp .env.example .env
```

| Переменная | Описание | Значение по умолчанию |
|---|---|---|
| `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME` | Параметры подключения к PostgreSQL | `localhost`, `5432`, `postgres`, `postgres`, `clinic_db` |
| `SECRET_KEY`, `TOKEN_ALGORITHM` | Секрет и алгоритм подписи JWT | `HS256` |
| `ACCESS_TOKEN_EXPIRE_MINUTES`, `REFRESH_TOKEN_EXPIRE_DAYS` | Время жизни Access и Refresh токенов | `15` мин / `7` дней |
| `INITIAL_ADMIN_USERNAME`, `INITIAL_ADMIN_EMAIL`, `INITIAL_ADMIN_PASSWORD` | Опциональный автосидинг первого администратора при старте | — |
| `S3_ACCESS_KEY`, `S3_SECRET_KEY`, `S3_BUCKET`, `S3_REGION`, `S3_URL` | Параметры MinIO / S3 | `minioadmin`, `clinic-lab-results`, `http://localhost:9000` |
| `REDIS_URL` | Адрес Redis | `redis://localhost:6379/0` |
| `DRUG_API_BASE_URL` | Базовый URL внешнего API OpenFDA | `https://api.fda.gov/drug/label.json` |
| `CORS_ORIGINS` | Разрешённые домены для CORS | `["*"]` |

## Запуск

### Вариант 1: Docker Compose (весь стек: API + PostgreSQL + MinIO + Redis)

```bash
docker compose up --build
```

После запуска доступны:
- **API & Swagger UI:** http://localhost:8000/docs
- **MinIO Console:** http://localhost:9001 (логин/пароль: `minioadmin` / `minioadmin`)
- **Healthcheck:** http://localhost:8000/health

> При старте в Docker Compose автоматически создаётся администратор (`admin` / `admin123`, если не переопределено в `.env`) и бакет `clinic-lab-results` в MinIO.

### Вариант 2: Локальный запуск без Docker

1. Создайте виртуальное окружение и установите зависимости:
   ```bash
   python -m venv .venv
   # Windows:
   .venv\Scripts\activate
   # Linux/macOS:
   source .venv/bin/activate

   pip install -r requirements.txt
   ```
2. Поднимите PostgreSQL, MinIO и Redis (или укажите свои адреса в `.env`).
3. Запустите сервер:
   ```bash
   uvicorn main:app --reload --host 0.0.0.0 --port 8000
   ```

## Примеры работы с API (`curl`)

### 1. Вход администратора (или регистрация пациента)

```bash
# Регистрация нового пациента
curl -X POST http://localhost:8000/api/v1/auth/register \
  -H "Content-Type: application/json" \
  -d '{"username": "ivan_p", "email": "ivan@example.com", "password": "secret123"}'

# Вход (получение access_token и refresh_token через OAuth2 form-data)
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=admin&password=admin123"
```

Сохраните токен:
```bash
TOKEN="<ваш_access_token>"
```

### 2. Создание врача и пациента

```bash
# Создание врача (только admin)
curl -X POST http://localhost:8000/api/v1/doctors \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "full_name": "Смирнов Алексей Петрович",
    "specialization": "Терапевт",
    "license_number": "LIC-1001",
    "work_start_time": "09:00:00",
    "work_end_time": "18:00:00",
    "slot_duration_minutes": 30
  }'

# Создание пациента
curl -X POST http://localhost:8000/api/v1/patients \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "full_name": "Иванов Иван Иванович",
    "birth_date": "1995-05-14",
    "phone": "+79991234567",
    "insurance_policy": "OMS-987654"
  }'
```

### 3. Проверка расписания и запись на приём

```bash
# Свободные слоты врача на дату
curl -X GET "http://localhost:8000/api/v1/doctors/1/slots?date=2027-01-15" \
  -H "Authorization: Bearer $TOKEN"

# Запись на приём (end_time рассчитается автоматически по длительности слота)
curl -X POST http://localhost:8000/api/v1/appointments \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "doctor_id": 1,
    "patient_id": 1,
    "start_time": "2027-01-15T10:00:00Z",
    "reason": "Плановый осмотр"
  }'
```

### 4. Поиск информации о лекарстве (OpenFDA Adapter)

```bash
curl -X GET "http://localhost:8000/api/v1/drugs/search?name=ibuprofen&limit=3" \
  -H "Authorization: Bearer $TOKEN"
```

### 5. Медкарта, история болезней и загрузка PDF-анализа в S3

```bash
# Создание записи в медкарте (с подтягиванием данных о препарате)
curl -X POST http://localhost:8000/api/v1/medical-records \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "patient_id": 1,
    "doctor_id": 1,
    "appointment_id": 1,
    "diagnosis": "ОРВИ",
    "treatment_plan": "Покой, обильное питьё, жаропонижающее при температуре > 38.5",
    "prescribed_drug_name": "ibuprofen",
    "fetch_drug_info": true
  }'

# История болезней пациента
curl -X GET "http://localhost:8000/api/v1/patients/1/medical-records?page=1&size=20" \
  -H "Authorization: Bearer $TOKEN"

# Загрузка результата анализа (PDF) в S3
curl -X POST http://localhost:8000/api/v1/medical-records/1/lab-result \
  -H "Authorization: Bearer $TOKEN" \
  -F "file=@analysis.pdf;type=application/pdf"

# Скачивание результата анализа (PDF)
curl -X GET http://localhost:8000/api/v1/medical-records/1/lab-result \
  -H "Authorization: Bearer $TOKEN" \
  --output downloaded_analysis.pdf
```
