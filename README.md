# deze — Django CRUD → PostgreSQL → Metabase

[![CI](https://github.com/Godlike-Bagheera/deze/actions/workflows/ci.yml/badge.svg)](https://github.com/Godlike-Bagheera/deze/actions/workflows/ci.yml)

Учебный проект: **CRUD на Django**, **Postgres и Metabase в Docker**, **дашборд по данным,
которые добавляются через Django**. База сама наполняется демо-данными, а дашборд в Metabase
создаётся одним скриптом — руками ничего кликать не нужно.

## Как это работает

```
 Django CRUD (:8000)  -->  PostgreSQL (:5432)  <--  Metabase (:3000)
   формы + админка            база deze              дашборд «Продажи — обзор»
```

Все три сервиса поднимаются одной командой `docker compose up`. Metabase хранит свои настройки
в отдельной базе `metabase` в том же Postgres, а данные для графиков читает из базы `deze`,
куда пишет Django. Добавил/изменил/удалил запись в Django -> обновил дашборд -> увидел изменения.

## Что внутри

- **CRUD** для трёх сущностей: категории, товары, продажи. Списки, создание, редактирование,
  удаление, фильтр по региону, пагинация + Django-админка. Тёмная CRT-тема, русские подписи.
- **Демо-данные**: 5 категорий, 22 товара, ~3500 продаж за последние 24 месяца с сезонностью
  (команда `seed_demo`, идемпотентная — повторно не дублирует).
- **Дашборд Metabase** (создаётся скриптом): 4 карточки-счётчика (выручка, число продаж,
  средний чек, товары), выручка по месяцам (линия), выручка по категориям (бары),
  доля регионов (пирог), топ-10 товаров, последние 20 продаж.
- **CI** на каждый push: тесты на sqlite, тесты на реальном Postgres 16 и полный e2e в Docker
  (поднимается весь стек, гоняется CRUD, скрипт создаёт дашборд, проверка по API).

## Требования

- Docker и Docker Compose v2 (Docker Desktop на Windows/macOS, docker-ce + compose-plugin на Linux)
- Python 3.8+ на хосте — только для `scripts/setup_metabase.py` (без сторонних зависимостей)
- Свободные порты **8000**, **3000**, **5432** (меняются в `.env`)

## Быстрый старт

```bash
git clone https://github.com/Godlike-Bagheera/deze.git
cd deze
docker compose up -d --build
```

Подожди 1–3 минуты (Metabase стартует дольше всех; прогресс: `docker compose logs -f metabase`).
При первом старте Django сам применит миграции, создаст админа и наполнит БД демо-данными.

Теперь настрой Metabase одной командой:

```bash
python3 scripts/setup_metabase.py        # Windows: python scripts/setup_metabase.py
```

Скрипт сам создаст админа, подключит Postgres, создаст 9 вопросов и дашборд и напечатает ссылку.
Повторный запуск безопасен — существующий дашборд не дублируется.

### Адреса и доступы

| Что | URL | Логин | Пароль |
|---|---|---|---|
| Django CRUD | http://localhost:8000 | — | — |
| Django-админка | http://localhost:8000/admin/ | `admin` | `admin123` |
| Metabase | http://localhost:3000 | `admin@deze.local` | `DezeAdmin123!` |
| Postgres | `localhost:5432`, база `deze` | `deze` | `deze_password` |

## Проверка связки CRUD -> дашборд

1. Открой http://localhost:8000/sales/new/ и добавь продажу
   (например, 10 x «Ноутбук Honor MagicBook», регион Москва).
2. Открой дашборд «Продажи — обзор» в Metabase и нажми обновление — выручка и графики обновятся.
3. Измени или удали продажу в Django — обнови дашборд — изменения там же.

## Управление данными

```bash
# наполнить демо-данными (если уже есть — пропустит)
docker compose exec web python manage.py seed_demo
# пересоздать демо-данные начисто
docker compose exec web python manage.py seed_demo --force
# только N последних месяцев
docker compose exec web python manage.py seed_demo --months 6
```

Отключить автонаполнение при старте: `SEED_ON_START=0` в `.env`.
Свои данные добавляй через UI (`/`) или админку (`/admin/`).

## Полезные команды

| Команда | Что делает |
|---|---|
| `make up` / `docker compose up -d --build` | поднять весь стек |
| `make down` / `docker compose down` | остановить (данные сохраняются) |
| `make reset` / `docker compose down -v` | снести вместе с данными |
| `make logs` | логи всех сервисов |
| `make seed` / `make seed-force` | демо-данные / пересоздать |
| `make metabase` | настроить Metabase (скрипт) |
| `make test` | тесты на sqlite |
| `make psql` | консоль Postgres |

Полный сброс и пересборка:

```bash
docker compose down -v
docker compose up -d --build
python3 scripts/setup_metabase.py
```

## Переменные окружения

Скопируй `.env.example` в `.env` — compose подхватит автоматически. Главное:

| Переменная | По умолчанию | Назначение |
|---|---|---|
| `POSTGRES_DB` / `POSTGRES_USER` / `POSTGRES_PASSWORD` | `deze` / `deze` / `deze_password` | доступ к Postgres |
| `WEB_PORT` / `METABASE_PORT` / `POSTGRES_PORT` | `8000` / `3000` / `5432` | внешние порты |
| `DEBUG` / `SECRET_KEY` | `1` / dev-key | режим Django |
| `SEED_ON_START` | `1` | автонаполнение при старте |
| `DJANGO_SUPERUSER_USERNAME` / `DJANGO_SUPERUSER_PASSWORD` | `admin` / `admin123` | админ Django |
| `METABASE_TAG` | `v0.66.2.3` | версия образа Metabase |
| `MB_ADMIN_EMAIL` / `MB_ADMIN_PASSWORD` | `admin@deze.local` / `DezeAdmin123!` | админ Metabase (для скрипта) |
| `MB_DB_HOST_FOR_METABASE` | `db` | хост БД глазами контейнера Metabase |

## Запуск без Docker (только Django на sqlite)

```bash
pip install -r requirements.txt
USE_SQLITE=1 python manage.py migrate
USE_SQLITE=1 python manage.py seed_demo
USE_SQLITE=1 python manage.py runserver
```

Metabase всё равно удобнее поднять в Docker.

## Тесты

```bash
USE_SQLITE=1 python manage.py test -v 2
```

CI (`.github/workflows/ci.yml`) на каждый push гоняет: тесты на sqlite, тесты на Postgres 16
и полный e2e в Docker с проверкой дашборда через API Metabase.

## Структура репозитория

```
deze/
├── config/               # настройки Django (settings, urls, wsgi/asgi)
├── sales/                # приложение CRUD
│   ├── models.py         # Category, Product, Sale
│   ├── views.py          # списки/создание/редактирование/удаление
│   ├── forms.py, urls.py, admin.py
│   ├── tests.py          # тесты моделей и CRUD
│   ├── migrations/
│   └── management/commands/seed_demo.py   # генератор демо-данных
├── templates/            # тёмная CRT-тема, русские подписи
├── scripts/setup_metabase.py   # авто-настройка Metabase (stdlib)
├── docker/initdb/01-create-metabase-db.sql
├── docker-compose.yml    # db + web + metabase
├── Dockerfile, entrypoint.sh
├── requirements.txt, Makefile, .env.example
└── .github/workflows/ci.yml
```

## Если что-то пошло не так

- **Metabase долго стартует** (1–3 мин) — это нормально. Смотри `docker compose logs -f metabase`,
  жди строку `Metabase Initialization COMPLETE`.
- **Порт занят** — поменяй `WEB_PORT` / `METABASE_PORT` / `POSTGRES_PORT` в `.env`.
- **Скрипт не может подключить БД из Metabase** — `MB_DB_HOST_FOR_METABASE` должен быть `db`
  (имя сервиса в docker-сети), а не `localhost`.
- **Менял `POSTGRES_PASSWORD` со старым томом** — `docker compose down -v` (удалит данные!).
- **Windows** — используй `python` вместо `python3`; команды compose те же.
- **Снести всё полностью** — `docker compose down -v --rmi local`.

## Безопасность

Демо-пароли и `DEBUG=1` — только для локалки. Для продакшена: свой `SECRET_KEY`, `DEBUG=0`,
нормальные пароли, не публикуй порты наружу.


## Скриншоты и отчёт

Готовый отчёт: [docs/REPORT.docx](docs/REPORT.docx) (Word) и [docs/REPORT.html](docs/REPORT.html) (браузер → печать в PDF). Скриншоты: [docs/screenshots/](docs/screenshots/).

![Главная](docs/screenshots/01_home.png)

![Дашборд Metabase](docs/screenshots/06_metabase_dashboard.png)
