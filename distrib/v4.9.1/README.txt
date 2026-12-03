# ДокПоток IRIS v4.9.1 — дистрибутив и развёртывание

Дата сборки: 2026-11-17. Тег релиза: `v4.9.1` (GitHub: `i-minchuk/IRIS`).
Демо-прогон релиз-кандидата: 14/14 PASS.

## Состав дистрибутива

| Путь | Содержимое |
|---|---|
| `frontend-dist/` | Готовая production-сборка фронтенда (vite build, версия 4.9.1) |
| `requirements.txt` | Зависимости Python-бэкенда |
| `README.txt` (этот файл) | Инструкция по развёртыванию |

Бэкенд поставляется из репозитория по тегу (см. ниже) — он не входит в архив,
так как развёртывается с миграциями и конфигурацией под конкретный контур.

## Требования

- **Python** 3.12+
- **Node.js** 20+ (только если сборка фронтенда выполняется заново;
  из дистрибутива — не нужен)
- **PostgreSQL** 15 (рекомендуется) или SQLite (для локального запуска)
- **Redis** — опционально (кэш, rate limiting; без него используется память)
- **Nginx** — для отдачи статики фронтенда и проксирования API (production)

## Развёртывание с нуля (production)

```bash
# 1. Получить код релиза
git clone https://github.com/i-minchuk/IRIS.git
cd IRIS
git checkout v4.9.1

# 2. Бэкенд
cd project-root/backend
python -m venv .venv
# Windows: .venv\Scripts\activate
source .venv/bin/activate
pip install -r requirements.txt

# 3. Конфигурация: скопировать .env.example в .env и заполнить
#    SECRET_KEY — обязательно (минимум 32 символа, не дефолтный)
#    DATABASE_URL — строка подключения к PostgreSQL
cp .env.example .env

# 4. Миграции БД (таблица document_delegations и все прочие — из миграций)
alembic upgrade head

# 5. Запуск бэкенда
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Фронтенд (вариант А — из этого дистрибутива, без сборки):

```bash
# Скопировать frontend-dist в корень веб-сервера, например:
sudo cp -r distrib/v4.9.1/frontend-dist /var/www/iris
# Nginx: корень — /var/www/iris, проксирование /api, /docs, /openapi.json,
# /health, /ws на http://127.0.0.1:8000 (конфиг nginx в project-root/nginx/)
```

Фронтенд (вариант Б — сборка из исходников):

```bash
cd project-root/frontend
npm install
npm run build   # результат — та же папка dist/
```

## Первый запуск и администратор

После развёртывания БД пуста. Создать первого пользователя и назначить
администратора:

```bash
# 1. Регистрация первого пользователя через API
curl -X POST http://localhost:8000/api/v1/auth/register \
  -H "Content-Type: application/json" \
  -d '{"username": "admin", "email": "admin@example.com", "password": "ВАШ_ПАРОЛЬ"}'

# 2. Назначение роли администратора прямым SQL
psql -d iris -c "UPDATE users SET role = 'admin', is_superuser = true WHERE username = 'admin';"
```

Пароль хранится только в виде bcrypt-хэша (bcrypt хэширует на этапе
регистрации). Затем войти и проверить `GET /api/v1/meta`:

```json
{"mode": "prod", "version": "4.9.1", ...}
```

Дополнительные скрипты окружения — в `project-root/backend/scripts/`
(`generate_secret_key.py` — генерация SECRET_KEY, `smoke_modes.py` —
проверка режимов, `check_architecture.py` — аудит архитектуры).

## Windows (локальный контур)

Используются готовые скрипты из репозитория:

- `scripts/СТАРТ.bat` — запуск backend + frontend (dev-режим)
- `scripts/СТАРТ_ДЕМО.bat` — демо-режим с изолированной демо-БД
- `scripts/СТОП.bat` — остановка

Для локального запуска без Nginx фронтенд поднимается через `npm run dev`
(порт 5173, прокси на backend :8000).

## Проверка после развёртывания (чек-лист)

1. `GET /health` → 200.
2. `GET /api/v1/meta` → `"version": "4.9.1"`.
3. Вход администратором → профиль загружается.
4. Создать проект → создать документ → назначить исполнителей.
5. Вкладка «Согласование»: цепочка видна, кнопки «Согласовать» и
   «Напомнить согласующим» на месте, блок «Делегирование» открывается.
6. Вкладка «Документооборот»: фильтры «Все / Горит / Просрочено»,
   отчёт по эскалациям (пуст, пока нет просрочек — норма).
7. Лидерборд: колонки «Согласовано в срок», «С опозданием»,
   «Среднее время согласования, ч».

## Откат

```bash
git checkout v4.9.0          # предыдущий релиз
alembic downgrade -1         # при необходимости отката миграции
```

Миграция `ffe7d2ef422e` (таблица `document_delegations`) совместима с откатом
кода на 4.9.0 — лишняя таблица не мешает работе.
