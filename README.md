# Booking Service

Backend-сервис для записи на встречи: пользователь создаёт бронь через REST API, Django сохраняет её в PostgreSQL, Celery-воркер асинхронно подтверждает запись через mock-внешний сервис и пишет structured JSON-логи.

## Стек

- Python 3.12
- Django + Django REST Framework
- PostgreSQL
- Redis
- Celery
- pytest / pytest-django
- Ruff
- uv
- Docker Compose

## Быстрый запуск в Docker

Docker-вариант — основной для проверки всего сервиса: PostgreSQL, Redis, Django API и Celery worker поднимаются вместе.

Если доступен `make`, используйте:

```bash
make up
```

То же самое напрямую через Docker Compose:

```bash
docker compose up --build
```

Значения по умолчанию уже прописаны в `docker-compose.yml`, поэтому команда работает без ручной правки `.env`. При необходимости можно скопировать `.env.example` в `.env` и переопределить настройки.

Для окружений со старой CLI-командой можно использовать:

```bash
docker-compose up --build
```

После старта API будет доступен на `http://localhost:8000`.

Swagger UI доступен на `http://localhost:8000/api/docs/`, OpenAPI schema — на `http://localhost:8000/api/schema/`.

Проверка состояния:

```bash
curl http://localhost:8000/health
```

Для ручной проверки также есть Postman collection:

```text
postman/booking-service.postman_collection.json
```

В коллекции запрос `Create booking` автоматически сохраняет UUID из `response.id` в collection variable `booking_id`. API-префикс вынесен в collection variable `api_prefix`, по умолчанию `/api`. Запросы `Get booking by id` и `Delete booking if still pending` используют эти переменные как `{{api_prefix}}` и `{{booking_id}}`.

## Настройка окружения

Проект запускается с дефолтными значениями из `docker-compose.yml` и `config/settings/base.py`. Если нужно изменить секретный ключ, доступы к БД, Redis URL, вероятность ошибки mock-сервиса, retries или rate limit, скопируйте шаблон и отредактируйте `.env`.

Linux/macOS:

```bash
cp .env.example .env
```

Windows PowerShell:

```powershell
Copy-Item .env.example .env
```

После изменения `.env` перезапустите Docker Compose или локальные процессы.

Основные переменные:

- `DJANGO_SECRET_KEY`
- `DJANGO_DEBUG`
- `DJANGO_ALLOWED_HOSTS`
- `POSTGRES_DB`
- `POSTGRES_USER`
- `POSTGRES_PASSWORD`
- `DB_HOST`
- `DB_PORT`
- `REDIS_URL`
- `CELERY_BROKER_URL`
- `CELERY_RESULT_BACKEND`
- `BOOKING_EXTERNAL_FAILURE_PROBABILITY`
- `BOOKING_TASK_MAX_RETRIES`
- `BOOKING_POST_RATE_LIMIT`
- `TEST_ADMIN_USERNAME`
- `TEST_ADMIN_PASSWORD`
- `TEST_ADMIN_EMAIL`

## Локальная подготовка без Docker

Для локального запуска и тестов нужен Python 3.12 или 3.13. В командах ниже используется только `python3` для создания окружения; дальше вызывается Python из `.venv`, чтобы не зависеть от названия системной команды.

### Через Makefile

Подходит для Linux/macOS и Windows-окружений, где установлен `make`.

```bash
make setup
make install
```

`make setup` создаёт `.venv`, `make install` ставит зависимости для приложения, тестов и линтинга.

### Через uv без Makefile

Если установлен `uv`, можно создать `.venv` и поставить зависимости по `uv.lock` одной командой:

```bash
uv sync --extra dev
```

После этого команды можно запускать через `uv run` или напрямую из `.venv`.

### Linux/macOS без Makefile

```bash
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -e ".[dev]"
```

Активация окружения:

```bash
source .venv/bin/activate
```

### Windows PowerShell без Makefile

```powershell
python3 -m venv .venv
.\.venv\Scripts\python -m pip install --upgrade pip
.\.venv\Scripts\python -m pip install -e ".[dev]"
```

Активация окружения:

```powershell
.\.venv\Scripts\Activate.ps1
```

## Локальный запуск API без Docker Compose

Для полноценного локального запуска без Docker нужны запущенные PostgreSQL и Redis. Укажите их параметры в `.env`, затем примените миграции и запустите два процесса.

Через Makefile:

```bash
make migrate
make dev
```

Во втором терминале:

```bash
make worker
```

Linux/macOS напрямую:

```bash
.venv/bin/python manage.py migrate
.venv/bin/python manage.py runserver 0.0.0.0:8000
```

Во втором терминале:

```bash
.venv/bin/celery -A config worker --loglevel=info
```

Windows PowerShell напрямую:

```powershell
.\.venv\Scripts\python manage.py migrate
.\.venv\Scripts\python manage.py runserver 0.0.0.0:8000
```

Во втором терминале:

```powershell
.\.venv\Scripts\celery -A config worker --loglevel=info
```

## Тестовый админ

Для локальной проверки админки можно создать тестового суперпользователя. По умолчанию используются логин `admin` и пароль `123`; значения можно изменить в `.env` через `TEST_ADMIN_USERNAME`, `TEST_ADMIN_PASSWORD`, `TEST_ADMIN_EMAIL`.

Если сервис запущен через Docker Compose:

```bash
make admin
```

То же самое вручную:

```bash
docker compose exec -T web python manage.py create_test_admin
```

Для локального запуска без Docker:

```bash
make admin-local
```

Linux/macOS напрямую:

```bash
.venv/bin/python manage.py create_test_admin
```

Windows PowerShell напрямую:

```powershell
.\.venv\Scripts\python manage.py create_test_admin
```

После создания пользователь доступен в Django Admin:

```text
http://localhost:8000/admin/
```

## Документация API

Интерактивная Swagger-документация доступна после запуска сервиса:

```text
http://localhost:8000/api/docs/
```

OpenAPI schema:

```text
http://localhost:8000/api/schema/
```

## API

Все booking endpoints находятся под префиксом `/api`.

### Создать бронь

```bash
curl -X POST http://localhost:8000/api/bookings \
  -H "Content-Type: application/json" \
  -d '{
    "name": "FName LName",
    "datetime": "2030-01-01T10:00:00Z",
    "service_type": "consultation"
  }'
```

После создания бронь получает статус `pending`, а задача обработки отправляется в Celery через `transaction.on_commit()`.

### Получить бронь

```bash
curl http://localhost:8000/api/bookings/<booking_id>
```

### Получить список броней

```bash
curl "http://localhost:8000/api/bookings?status=confirmed&page=1&page_size=10"
```

Поддерживаемые статусы:

- `pending`
- `confirmed`
- `failed`

### Отменить бронь

```bash
curl -X DELETE http://localhost:8000/api/bookings/<booking_id>
```

Удаление разрешено только для броней в статусе `pending`. Для уже обработанных броней API возвращает `400 Bad Request`.

## Запуск тестов без Docker

Тесты используют отдельные Django settings и SQLite, поэтому PostgreSQL/Redis/Docker для них не нужны. Перед запуском тестов обязательно создайте `.venv` и установите зависимости одним из способов из раздела "Локальная подготовка без Docker".

Если доступен `make`:

```bash
make test
```

Linux/macOS напрямую:

```bash
.venv/bin/pytest
```

Windows PowerShell напрямую:

```powershell
.\.venv\Scripts\pytest
```

Если используете `uv` без предварительного `uv sync --extra dev`, можно запустить тесты одной командой:

```bash
uv run --extra dev pytest
```

Если `uv sync --extra dev` уже выполнялся, достаточно:

```bash
uv run pytest
```


После `pip install -e` setuptools может создать metadata-директорию `booking_service.egg-info`. Это служебные файлы editable-install; они добавлены в `.gitignore`, а `make clean` удаляет их вместе с кэшами.

## Линтинг и форматирование

Через Makefile:

```bash
make lint
make format
```

Или напрямую:

Linux/macOS:

```bash
.venv/bin/ruff check .
.venv/bin/ruff check . --fix
.venv/bin/ruff format .
```

Windows PowerShell:

```powershell
.\.venv\Scripts\ruff check .
.\.venv\Scripts\ruff check . --fix
.\.venv\Scripts\ruff format .
```

Через `uv`:

```bash
uv run ruff check .
uv run ruff format --check .
```

Ruff настроен в `pyproject.toml`. Для docstring используется Google-style convention.

## Makefile-команды

```bash
make setup         # создать .venv и обновить pip
make install       # установить зависимости в .venv
make test          # запустить pytest из .venv
make lint          # ruff check из .venv
make format-check  # проверить форматирование ruff
make format        # ruff fix + format
make up            # поднять Docker Compose стек
make logs          # смотреть логи Docker Compose стека
make down          # остановить Docker Compose стек
make dev           # локальный Django runserver из .venv
make worker        # локальный Celery worker из .venv
make migrate       # миграции из .venv
make admin         # создать тестового админа в Docker Compose web container
make admin-local   # создать тестового админа через локальный .venv
make shell         # подключиться к локальной консоли shell из manage.py
make clean         # удалить кэши, __pycache__ и egg-info
```

## Технические решения

### Почему Django REST Framework

DRF хорошо подходит для компактного CRUD/API-сервиса: быстро закрывает сериализацию, валидацию, ViewSet-структуру, пагинацию и HTTP-ответы. Для тестового задания это позволяет не добавлять лишнюю архитектурную сложность, но сохранить читаемость и предсказуемость кода.

### Почему Celery + Redis

Celery используется для фоновой обработки брони после создания. Redis выступает broker и result backend. Задача отправляется только после успешного коммита транзакции создания брони, чтобы воркер не получил `booking_id`, которого ещё нет в базе.

### Почему uv в Docker

Dockerfile использует `uv sync --locked` и `uv.lock`, чтобы сборка контейнера получала воспроизводимый набор зависимостей. Виртуальное окружение создаётся в `/opt/venv`, а не в `/app/.venv`, поэтому bind mount проекта в Docker Compose не перекрывает зависимости из образа.

### Идемпотентность задачи

`process_booking` безопасен для повторного запуска с тем же `booking_id`:

1. Если бронь не найдена, задача завершается как `not_found`.
2. Если статус уже не `pending`, задача ничего не меняет и возвращает `already_processed`.
3. Для pending-брони используется `select_for_update()` внутри `transaction.atomic()`, чтобы два воркера не обработали одну бронь параллельно.

### Mock-внешний сервис и ошибки

`BookingConfirmationClient` имитирует внешний сервис подтверждения брони. С вероятностью из `BOOKING_EXTERNAL_FAILURE_PROBABILITY` он выбрасывает `ExternalServiceError`.

Если ошибка произошла не на последней попытке, Celery планирует retry с экспоненциальным backoff. Если исчерпаны все попытки, бронь получает статус `failed` и сохраняет текст ошибки.

### Structured logging

Логи пишутся в JSON через кастомный `JsonFormatter`. Это удобно для Docker-окружения и дальнейшей отправки в системы логирования.

### Rate limiting

На `POST /api/bookings` включён простой scoped rate limit через DRF throttle. Значение задаётся переменной `BOOKING_POST_RATE_LIMIT`, по умолчанию `10/minute`.

## Проверка вручную

1. Запустить стек:

```bash
make up
```

Если `make` недоступен, используйте `docker compose up --build`.

2. Создать бронь через `POST /api/bookings`.
3. Посмотреть логи `worker` — там будет обработка задачи и mock-уведомление.
4. Проверить статус через `GET /api/bookings/<booking_id>`.
