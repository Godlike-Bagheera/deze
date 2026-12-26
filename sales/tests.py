from datetime import date
from decimal import Decimal
from io import StringIO

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from .models import Category, Product, Sale


class SalesTestBase(TestCase):
    def setUp(self):
        self.cat = Category.objects.create(name="Электроника")
        self.product = Product.objects.create(
            name="Мышь Logitech", category=self.cat, price=Decimal("2490.00")
        )
        self.sale = Sale.objects.create(
            product=self.product, quantity=2, unit_price=Decimal("2490.00"),
            sale_date=date(2026, 1, 15), region="Москва",
        )


class ModelTests(SalesTestBase):
    def test_str(self):
        self.assertEqual(str(self.cat), "Электроника")
        self.assertEqual(str(self.product), "Мышь Logitech")
        self.assertIn("Мышь Logitech", str(self.sale))

    def test_revenue(self):
        self.assertEqual(self.sale.revenue, Decimal("4980.00"))


class PageTests(SalesTestBase):
    def test_healthz(self):
        response = self.client.get(reverse("healthz"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content, b"ok")

    def test_home(self):
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["revenue"], Decimal("4980.00"))

    def test_lists(self):
        for name in ("category_list", "product_list", "sale_list"):
            self.assertEqual(self.client.get(reverse(name)).status_code, 200)

    def test_sale_list_region_filter(self):
        Sale.objects.create(
            product=self.product, quantity=1, unit_price=Decimal("100"),
            sale_date=date(2026, 2, 1), region="Казань",
        )
        response = self.client.get(reverse("sale_list"), {"region": "Казань"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["page_obj"].object_list), 1)


class CrudTests(SalesTestBase):
    def test_category_crud(self):
        response = self.client.post(reverse("category_create"), {"name": "Спорт"})
        self.assertRedirects(response, reverse("category_list"))
        category = Category.objects.get(name="Спорт")
        response = self.client.post(
            reverse("category_update", args=[category.pk]), {"name": "Спорт и отдых"}
        )
        self.assertRedirects(response, reverse("category_list"))
        category.refresh_from_db()
        self.assertEqual(category.name, "Спорт и отдых")
        response = self.client.post(reverse("category_delete", args=[category.pk]))
        self.assertRedirects(response, reverse("category_list"))
        self.assertFalse(Category.objects.filter(pk=category.pk).exists())

    def test_product_crud(self):
        response = self.client.post(reverse("product_create"), {
            "name": "Гантели", "category": self.cat.pk, "price": "3290.00",
        })
        self.assertRedirects(response, reverse("product_list"))
        product = Product.objects.get(name="Гантели")
        self.client.post(reverse("product_update", args=[product.pk]), {
            "name": "Гантели 5 кг", "category": self.cat.pk, "price": "3490.00",
        })
        product.refresh_from_db()
        self.assertEqual(product.name, "Гантели 5 кг")
        self.assertEqual(product.price, Decimal("3490.00"))
        self.client.post(reverse("product_delete", args=[product.pk]))
        self.assertFalse(Product.objects.filter(pk=product.pk).exists())

    def test_sale_crud_autofill_price(self):
        response = self.client.post(reverse("sale_create"), {
            "product": self.product.pk, "quantity": 3, "unit_price": "",
            "sale_date": "2026-03-01", "region": "Казань",
        })
        self.assertRedirects(response, reverse("sale_list"))
        sale = Sale.objects.get(sale_date=date(2026, 3, 1))
        self.assertEqual(sale.unit_price, self.product.price)
        self.client.post(reverse("sale_update", args=[sale.pk]), {
            "product": self.product.pk, "quantity": 5, "unit_price": "2000.00",
            "sale_date": "2026-03-02", "region": "Москва",
        })
        sale.refresh_from_db()
        self.assertEqual(sale.quantity, 5)
        self.assertEqual(sale.unit_price, Decimal("2000.00"))
        self.client.post(reverse("sale_delete", args=[sale.pk]))
        self.assertFalse(Sale.objects.filter(pk=sale.pk).exists())

    def test_get_forms_render(self):
        urls = [
            reverse("category_create"), reverse("product_create"), reverse("sale_create"),
            reverse("category_update", args=[self.cat.pk]),
            reverse("sale_delete", args=[self.sale.pk]),
        ]
        for url in urls:
            self.assertEqual(self.client.get(url).status_code, 200)

    def test_protected_delete_category(self):
        self.client.post(reverse("category_delete", args=[self.cat.pk]))
        self.assertTrue(Category.objects.filter(pk=self.cat.pk).exists())

    def test_protected_delete_product(self):
        self.client.post(reverse("product_delete", args=[self.product.pk]))
        self.assertTrue(Product.objects.filter(pk=self.product.pk).exists())

    def test_sale_zero_price_preserved(self):
        response = self.client.post(reverse("sale_create"), {
            "product": self.product.pk, "quantity": 1, "unit_price": "0",
            "sale_date": "2026-04-01", "region": "Москва",
        })
        self.assertRedirects(response, reverse("sale_list"))
        sale = Sale.objects.get(sale_date=date(2026, 4, 1))
        self.assertEqual(sale.unit_price, Decimal("0"))

    def test_invalid_form(self):
        response = self.client.post(reverse("sale_create"), {
            "product": self.product.pk, "quantity": 0,
            "sale_date": "2026-03-01", "region": "Москва",
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Sale.objects.count(), 1)


class SeedTests(TestCase):
    def test_seed_and_idempotent(self):
        out = StringIO()
        call_command("seed_demo", months=2, stdout=out)
        count = Sale.objects.count()
        self.assertGreater(count, 0)
        self.assertEqual(Category.objects.count(), 5)
        self.assertIn("Готово", out.getvalue())
        call_command("seed_demo", months=2, stdout=StringIO())
        self.assertEqual(Sale.objects.count(), count)
        call_command("seed_demo", months=2, force=True, stdout=StringIO())
        self.assertGreater(Sale.objects.count(), 0)
