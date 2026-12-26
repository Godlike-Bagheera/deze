"""Наполнение БД демо-данными: категории, товары и ~2 года продаж."""
import random
from datetime import date, timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction

from sales.models import Category, Product, Sale

CATALOG = {
    "Электроника": [
        ("Смартфон Poco X6", 27990), ("Ноутбук Honor MagicBook", 64990),
        ("Наушники JBL Tune", 5990), ("Мышь Logitech G102", 2490),
        ("Клавиатура Red Square", 4290), ('Монитор AOC 24"', 13990),
    ],
    "Бытовая техника": [
        ("Чайник Xiaomi", 2990), ("Пылесос Samsung", 12490),
        ("Микроволновка LG", 8990), ("Кофемашина DeLonghi", 34990),
    ],
    "Одежда и обувь": [
        ("Худи оверсайз", 3490), ("Кроссовки Demix", 4990),
        ("Джинсы slim", 3990), ("Куртка зимняя", 8990),
    ],
    "Дом и сад": [
        ("Набор посуды", 5490), ("Плед флисовый", 1290),
        ("Лампа настольная", 1990), ("Дрель Bosch", 6790),
    ],
    "Спорт": [
        ("Гантели 2×5 кг", 3290), ("Коврик для йоги", 990),
        ("Велосипед Stels", 18990), ("Мяч футбольный", 1790),
    ],
}
REGIONS = ["Москва", "Санкт-Петербург", "Новосибирск", "Екатеринбург", "Казань", "Нижний Новгород"]
REGION_WEIGHTS = [30, 20, 12, 12, 14, 12]


class Command(BaseCommand):
    help = "Наполняет БД демо-данными (категории, товары, продажи). Идемпотентно."

    def add_arguments(self, parser):
        parser.add_argument("--force", action="store_true", help="Пересоздать данные, даже если они уже есть")
        parser.add_argument("--months", type=int, default=24, help="За сколько последних месяцев генерировать продажи (по умолчанию 24)")

    @transaction.atomic
    def handle(self, *args, **options):
        if Sale.objects.exists() and not options["force"]:
            self.stdout.write(self.style.WARNING(
                "Данные уже есть — пропускаю. Для пересоздания: python manage.py seed_demo --force"
            ))
            return
        if options["force"]:
            Sale.objects.all().delete()
            Product.objects.all().delete()
            Category.objects.all().delete()

        rng = random.Random(42)
        products = []
        for cat_name, items in CATALOG.items():
            category = Category.objects.create(name=cat_name)
            for name, price in items:
                products.append(Product.objects.create(
                    name=name, category=category, price=Decimal(price)
                ))

        today = date.today()
        start = today - timedelta(days=30 * max(1, options["months"]))
        sales = []
        day = start
        while day <= today:
            # сезонность: ноябрь-декабрь и конец месяца — продаж больше
            base = 4 + (3 if day.month in (11, 12) else 0) + (2 if day.day >= 25 else 0)
            count = max(0, int(rng.gauss(base, 2)))
            for _ in range(count):
                product = rng.choice(products)
                quantity = rng.choices([1, 2, 3, 4, 5], weights=[50, 25, 13, 8, 4])[0]
                price = (product.price * Decimal(str(rng.uniform(0.9, 1.1)))).quantize(Decimal("0.01"))
                region = rng.choices(REGIONS, weights=REGION_WEIGHTS)[0]
                sales.append(Sale(
                    product=product, quantity=quantity, unit_price=price,
                    sale_date=day, region=region,
                ))
            day += timedelta(days=1)
        Sale.objects.bulk_create(sales, batch_size=1000)

        self.stdout.write(self.style.SUCCESS(
            f"Готово: категорий {Category.objects.count()}, "
            f"товаров {Product.objects.count()}, продаж {Sale.objects.count()}."
        ))
