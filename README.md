# 💅 Manicure Master Bot

Telegram-бот для мастера маникюра с онлайн-записью, портфолио, системой отзывов и административной панелью.

---

## Возможности

### Для клиента
- 📸 **Портфолио** — галерея работ по категориям (маникюр, педикюр, дизайн, наращивание)
- 💅 **Услуги и цены** — полный список с описанием и длительностью
- 📅 **Онлайн-запись** — выбор услуги → дата (только рабочие дни со свободными слотами) → время → подтверждение
- 🗓 **Мои записи** — просмотр, отмена и перенос предстоящих записей
- ⭐ **Отзывы** — оценка и текстовый отзыв после завершённого визита
- ⏰ **Напоминания** — автоматически за 24 часа и за 2 часа до визита

### Для администратора (`/admin`)
- 📊 **Статистика** — записи, отмены, выручка, топ услуг (день/неделя/месяц)
- 📅 **Записи** — фильтрация по периоду, завершение и отмена
- 💅 **Услуги** — добавление, редактирование, скрытие/показ, удаление
- 📸 **Портфолио** — загрузка/удаление фото, редактирование описаний
- 📢 **Рассылка** — текст или фото всем пользователям
- ⚙️ **Настройки** — рабочие часы, рабочие дни, блокировка интервалов

---

## Технологический стек

| Слой | Технология |
|------|-----------|
| Bot framework | Aiogram 3.x |
| Database | PostgreSQL 16 + asyncpg |
| ORM | SQLAlchemy 2.x (async) |
| Migrations | Alembic |
| FSM storage | Redis 7 |
| Scheduler | APScheduler 3.x |
| Config | Pydantic Settings |
| Containers | Docker + Docker Compose |

---

## Архитектура

```
app/
├── config.py              # Pydantic Settings (env vars)
├── main.py                # Точка входа, сборка dispatcher
├── database/
│   ├── base.py            # SQLAlchemy Base
│   └── session.py         # Async engine + session factory
├── models/                # SQLAlchemy ORM модели
├── repositories/          # Repository Pattern — CRUD над моделями
├── services/              # Service Layer — бизнес-логика
├── handlers/
│   ├── *.py               # Клиентские хэндлеры (роутеры)
│   └── admin/             # Административные хэндлеры
├── keyboards/             # Inline и Reply клавиатуры + CallbackData
├── states/                # FSM States (booking, admin flows)
├── middlewares/           # DB injection, авто-регистрация пользователя
├── filters/               # IsAdmin filter
└── utils/
    └── scheduler.py       # APScheduler — напоминания и запросы отзывов
```

---

## ER-диаграмма

```
users
  id, telegram_id, username, first_name, phone, created_at

services
  id, title, description, duration_minutes, price, is_active

bookings
  id, user_id → users, service_id → services
  start_time, end_time, status (pending|confirmed|cancelled|completed)
  reminder_24h_sent, reminder_2h_sent, review_requested, created_at

portfolio
  id, category (manicure|pedicure|design|extension)
  photo_file_id, description, created_at

reviews
  id, booking_id → bookings (unique), user_id → users
  rating (1-5), text, created_at

blocked_slots
  id, start_time, end_time, reason

app_settings
  id, key (unique), value
  (working_days, work_start_hour, work_end_hour, slot_step_minutes)
```

---

## Быстрый старт

### 1. Клонировать репозиторий

```bash
git clone <repo-url>
cd manicure-bot
```

### 2. Создать файл `.env`

```bash
cp .env.example .env
```

Заполнить обязательные поля:

```env
BOT_TOKEN=your_telegram_bot_token
ADMIN_IDS=123456789        # ваш Telegram ID (несколько: 123,456)
POSTGRES_PASSWORD=my_secret_password
DATABASE_URL=postgresql+asyncpg://postgres:my_secret_password@postgres:5432/manicure_bot
```

### 3. Запустить

```bash
docker compose up -d
```

Бот автоматически применит миграции при старте.

---

## Переменные окружения

| Переменная | Обязательна | Описание |
|-----------|-------------|----------|
| `BOT_TOKEN` | ✅ | Токен бота от @BotFather |
| `ADMIN_IDS` | ✅ | Telegram ID администраторов (через запятую) |
| `DATABASE_URL` | ✅ | DSN PostgreSQL (asyncpg) |
| `POSTGRES_DB` | — | Имя БД (default: `manicure_bot`) |
| `POSTGRES_USER` | — | Пользователь БД (default: `postgres`) |
| `POSTGRES_PASSWORD` | ✅ | Пароль БД |
| `REDIS_URL` | — | URL Redis (default: `redis://redis:6379/0`) |
| `MASTER_NAME` | — | Имя мастера |
| `MASTER_PHONE` | — | Телефон мастера |
| `MASTER_ADDRESS` | — | Адрес приёма |
| `MASTER_INSTAGRAM` | — | Instagram |
| `MASTER_TELEGRAM` | — | Telegram |
| `MASTER_ABOUT` | — | Текст раздела «О мастере» |
| `MASTER_LATITUDE` | — | Широта для геометки |
| `MASTER_LONGITUDE` | — | Долгота для геометки |

---

## Локальная разработка

```bash
# Создать виртуальное окружение
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate

# Установить зависимости
pip install -r requirements.txt

# Запустить PostgreSQL и Redis (через docker)
docker compose up postgres redis -d

# Применить миграции
alembic upgrade head

# Запустить бота
python -m app.main
```

---

## Команды бота

| Команда | Описание |
|---------|----------|
| `/start` | Главное меню |
| `/admin` | Войти в панель администратора |

---

## Структура напоминаний

Планировщик запускается каждые 10 минут и:
- Ищет записи в окне `[now+23:50, now+24:10]` → отправляет напоминание за 24 часа
- Ищет записи в окне `[now+1:50, now+2:10]` → отправляет напоминание за 2 часа
- Ищет завершённые записи без запроса отзыва → просит оставить оценку

---

## Docker-контейнеры

| Контейнер | Образ | Порт |
|-----------|-------|------|
| `manicure_bot` | Python 3.12 (custom) | — |
| `manicure_postgres` | postgres:16-alpine | 5432 |
| `manicure_redis` | redis:7-alpine | 6379 |
