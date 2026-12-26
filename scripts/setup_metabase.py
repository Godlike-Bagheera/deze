#!/usr/bin/env python3
"""
Автоматическая настройка Metabase для проекта deze (только стандартная библиотека Python).

Что делает:
  1. Ждёт запуска Metabase (/api/health).
  2. Создаёт админа (или логинится, если Metabase уже настроен).
  3. Подключает Postgres с данными Django (сервис db внутри docker-сети).
  4. Создаёт 9 вопросов (native SQL) и дашборд «Продажи — обзор».

Запуск:      python3 scripts/setup_metabase.py
Повторный запуск безопасен: если дашборд уже есть, скрипт просто выведет ссылку.

Переменные окружения (дефолты совпадают с docker-compose.yml):
  METABASE_URL             (http://localhost:3000)
  MB_ADMIN_EMAIL           (admin@deze.local)
  MB_ADMIN_PASSWORD        (DezeAdmin123!)
  POSTGRES_DB / POSTGRES_USER / POSTGRES_PASSWORD
  MB_DB_HOST_FOR_METABASE  (db — имя сервиса Postgres в docker-сети, не localhost!)
  MB_DB_PORT_FOR_METABASE  (5432)
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request

BASE = os.environ.get("METABASE_URL", "http://localhost:3000").rstrip("/")
ADMIN_EMAIL = os.environ.get("MB_ADMIN_EMAIL", "admin@deze.local")
ADMIN_PASSWORD = os.environ.get("MB_ADMIN_PASSWORD", "DezeAdmin123!")
DB_NAME = os.environ.get("POSTGRES_DB", "deze")
DB_USER = os.environ.get("POSTGRES_USER", "deze")
DB_PASSWORD = os.environ.get("POSTGRES_PASSWORD", "deze_password")
DB_HOST = os.environ.get("MB_DB_HOST_FOR_METABASE", "db")
DB_PORT = int(os.environ.get("MB_DB_PORT_FOR_METABASE", "5432"))
DB_DISPLAY_NAME = "Deze Postgres"
DASHBOARD_NAME = "Продажи — обзор"

SESSION = None

# Сетка дашборда Metabase — 24 колонки. row/col/size_x/size_y задают раскладку.
CARDS = [
    {
        "name": "Выручка (всего)", "display": "scalar",
        "row": 0, "col": 0, "size_x": 6, "size_y": 4,
        "sql": 'SELECT ROUND(SUM(quantity * unit_price), 2) AS "Выручка, ₽" FROM sales_sale',
    },
    {
        "name": "Продаж (всего)", "display": "scalar",
        "row": 0, "col": 6, "size_x": 6, "size_y": 4,
        "sql": 'SELECT COUNT(*) AS "Продаж" FROM sales_sale',
    },
    {
        "name": "Средний чек", "display": "scalar",
        "row": 0, "col": 12, "size_x": 6, "size_y": 4,
        "sql": 'SELECT ROUND(AVG(quantity * unit_price), 2) AS "Средний чек, ₽" FROM sales_sale',
    },
    {
        "name": "Товаров в каталоге", "display": "scalar",
        "row": 0, "col": 18, "size_x": 6, "size_y": 4,
        "sql": 'SELECT COUNT(*) AS "Товаров" FROM sales_product',
    },
    {
        "name": "Выручка по месяцам", "display": "line",
        "row": 4, "col": 0, "size_x": 24, "size_y": 7,
        "sql": """
            SELECT date_trunc('month', sale_date)::date AS "Месяц",
                   ROUND(SUM(quantity * unit_price), 2) AS "Выручка, ₽"
            FROM sales_sale
            GROUP BY 1
            ORDER BY 1
        """,
    },
    {
        "name": "Выручка по категориям", "display": "bar",
        "row": 11, "col": 0, "size_x": 12, "size_y": 7,
        "sql": """
            SELECT c.name AS "Категория",
                   ROUND(SUM(s.quantity * s.unit_price), 2) AS "Выручка, ₽"
            FROM sales_sale s
            JOIN sales_product p ON p.id = s.product_id
            JOIN sales_category c ON c.id = p.category_id
            GROUP BY c.name
            ORDER BY 2 DESC
        """,
    },
    {
        "name": "Доля регионов по выручке", "display": "pie",
        "row": 11, "col": 12, "size_x": 12, "size_y": 7,
        "sql": """
            SELECT region AS "Регион",
                   ROUND(SUM(quantity * unit_price), 2) AS "Выручка, ₽"
            FROM sales_sale
            GROUP BY region
            ORDER BY 2 DESC
        """,
    },
    {
        "name": "Топ-10 товаров по выручке", "display": "row",
        "row": 18, "col": 0, "size_x": 12, "size_y": 7,
        "sql": """
            SELECT p.name AS "Товар",
                   ROUND(SUM(s.quantity * s.unit_price), 2) AS "Выручка, ₽"
            FROM sales_sale s
            JOIN sales_product p ON p.id = s.product_id
            GROUP BY p.name
            ORDER BY 2 DESC
            LIMIT 10
        """,
    },
    {
        "name": "Последние 20 продаж", "display": "table",
        "row": 18, "col": 12, "size_x": 12, "size_y": 7,
        "sql": """
            SELECT s.sale_date AS "Дата",
                   p.name AS "Товар",
                   s.region AS "Регион",
                   s.quantity AS "Кол-во",
                   s.unit_price AS "Цена, ₽",
                   ROUND(s.quantity * s.unit_price, 2) AS "Сумма, ₽"
            FROM sales_sale s
            JOIN sales_product p ON p.id = s.product_id
            ORDER BY s.sale_date DESC, s.id DESC
            LIMIT 20
        """,
    },
]


class ApiError(RuntimeError):
    def __init__(self, method, path, code, body):
        super().__init__(f"{method} {path} -> HTTP {code}: {body[:500]}")
        self.code = code
        self.body = body


def api(method, path, payload=None, timeout=90, auth=True):
    headers = {"Content-Type": "application/json"}
    if auth and SESSION:
        headers["X-Metabase-Session"] = SESSION
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    request = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read().decode("utf-8")
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        raise ApiError(method, path, exc.code, exc.read().decode("utf-8", "replace")) from None


def as_items(response):
    if isinstance(response, dict):
        return response.get("data", [])
    return response


def wait_health(timeout=600):
    print(f"Жду Metabase на {BASE} ... (первый старт занимает 1-3 минуты)", flush=True)
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(BASE + "/api/health", timeout=5) as response:
                if response.status == 200:
                    print("Metabase запущен.")
                    return
        except Exception:
            pass
        time.sleep(5)
    sys.exit("Metabase не поднялся за отведённое время. Смотри: docker compose logs metabase")


def login_or_setup():
    global SESSION
    props = api("GET", "/api/session/properties", auth=False)
    if props.get("has-user-setup"):
        response = api("POST", "/api/session",
                       {"username": ADMIN_EMAIL, "password": ADMIN_PASSWORD}, auth=False)
        SESSION = response["id"]
        print("Metabase уже настроен — вошёл под существующим админом.")
        return
    token = props.get("setup-token")
    if not token:
        sys.exit("Нет setup-token, но и пользователей нет — непонятное состояние Metabase.")
    payload = {
        "token": token,
        "user": {
            "first_name": "Deze",
            "last_name": "Admin",
            "email": ADMIN_EMAIL,
            "password": ADMIN_PASSWORD,
        },
        "prefs": {"site_name": "Deze Analytics", "site_locale": "ru", "allow_tracking": False},
    }
    try:
        response = api("POST", "/api/setup", payload, auth=False)
    except ApiError as exc:
        if exc.code == 400:
            # некоторые сборки не принимают локаль ru — повторяем с en
            payload["prefs"]["site_locale"] = "en"
            response = api("POST", "/api/setup", payload, auth=False)
        else:
            raise
    SESSION = response["id"]
    print(f"Админ Metabase создан: {ADMIN_EMAIL}")


def find_dashboard():
    for dash in as_items(api("GET", "/api/dashboard")):
        if dash.get("name") == DASHBOARD_NAME:
            return dash
    return None


def get_or_create_database():
    for db in as_items(api("GET", "/api/database")):
        details = db.get("details") or {}
        if db.get("engine") == "postgres" and (
            details.get("dbname") == DB_NAME or db.get("name") == DB_DISPLAY_NAME
        ):
            print(f"Postgres уже подключён к Metabase: id={db['id']}")
            return db["id"]
    payload = {
        "name": DB_DISPLAY_NAME,
        "engine": "postgres",
        "details": {
            "host": DB_HOST,
            "port": DB_PORT,
            "dbname": DB_NAME,
            "user": DB_USER,
            "password": DB_PASSWORD,
            "ssl": False,
        },
        "is_full_sync": True,
        "is_on_demand": False,
    }
    db = api("POST", "/api/database", payload)
    print(f"Postgres подключён: id={db['id']} ({DB_HOST}:{DB_PORT}/{DB_NAME})")
    return db["id"]


def sync_and_wait(db_id, timeout=180):
    try:
        api("POST", f"/api/database/{db_id}/sync_schema")
    except ApiError as exc:
        print("sync_schema не запустился (не критично):", exc)
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            meta = api("GET", f"/api/database/{db_id}/metadata")
            names = [t.get("name") for t in meta.get("tables", [])]
            if "sales_sale" in names:
                print("Схема синхронизирована: Metabase видит таблицы Django.")
                return
        except ApiError:
            pass
        time.sleep(5)
    print("Не дождался синхронизации схемы — продолжаю, native SQL работает и без неё.")


def card_payload(card, db_id, dashboard_id=None):
    payload = {
        "name": card["name"],
        "display": card["display"],
        "visualization_settings": {},
        "dataset_query": {
            "type": "native",
            "database": db_id,
            "native": {"query": card["sql"], "template-tags": {}},
        },
    }
    if dashboard_id is not None:
        payload["dashboard_id"] = dashboard_id
    return payload


def create_dashboard(db_id):
    dash = api("POST", "/api/dashboard", {
        "name": DASHBOARD_NAME,
        "description": "Данные из Django CRUD (Postgres). Создано scripts/setup_metabase.py",
    })
    dash_id = dash["id"]
    card_ids = []
    for card in CARDS:
        created = api("POST", "/api/card", card_payload(card, db_id))
        card_ids.append(created["id"])
        print(f"Вопрос создан: {card['name']} (id={created['id']})")
    dashcards = [
        {
            "id": -(index + 1),
            "card_id": card_id,
            "row": card["row"],
            "col": card["col"],
            "size_x": card["size_x"],
            "size_y": card["size_y"],
            "series": [],
            "visualization_settings": {},
        }
        for index, (card, card_id) in enumerate(zip(CARDS, card_ids))
    ]
    try:
        api("PUT", f"/api/dashboard/{dash_id}", {"dashcards": dashcards})
    except ApiError as exc:
        print("PUT /api/dashboard не сработал, пробую запасной способ:", exc)
        # Запасной вариант: пересоздать вопросы с dashboard_id —
        # Metabase сам разместит их на сетке дашборда.
        for card_id in card_ids:
            try:
                api("DELETE", f"/api/card/{card_id}")
            except ApiError:
                pass
        for card in CARDS:
            api("POST", "/api/card", card_payload(card, db_id, dashboard_id=dash_id))
    return dash_id


def main():
    wait_health()
    login_or_setup()
    existing = find_dashboard()
    if existing:
        print(f"Дашборд уже существует: {BASE}/dashboard/{existing['id']} — ничего не меняю.")
        return
    db_id = get_or_create_database()
    sync_and_wait(db_id)
    dash_id = create_dashboard(db_id)
    print()
    print("Готово!")
    print(f"  Дашборд: {BASE}/dashboard/{dash_id}")
    print(f"  Вход:    {ADMIN_EMAIL} / {ADMIN_PASSWORD}")


if __name__ == "__main__":
    try:
        main()
    except ApiError as exc:
        sys.exit(f"Ошибка Metabase API: {exc}")
    except KeyboardInterrupt:
        sys.exit(130)
