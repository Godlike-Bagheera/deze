from django.db import models


class Category(models.Model):
    name = models.CharField("Название", max_length=100, unique=True)

    class Meta:
        verbose_name = "Категория"
        verbose_name_plural = "Категории"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Product(models.Model):
    name = models.CharField("Название", max_length=200)
    category = models.ForeignKey(
        Category, on_delete=models.PROTECT, related_name="products", verbose_name="Категория"
    )
    price = models.DecimalField("Цена, ₽", max_digits=10, decimal_places=2)

    class Meta:
        verbose_name = "Товар"
        verbose_name_plural = "Товары"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Sale(models.Model):
    REGION_CHOICES = [
        ("Москва", "Москва"),
        ("Санкт-Петербург", "Санкт-Петербург"),
        ("Новосибирск", "Новосибирск"),
        ("Екатеринбург", "Екатеринбург"),
        ("Казань", "Казань"),
        ("Нижний Новгород", "Нижний Новгород"),
    ]

    product = models.ForeignKey(
        Product, on_delete=models.PROTECT, related_name="sales", verbose_name="Товар"
    )
    quantity = models.PositiveIntegerField("Количество")
    unit_price = models.DecimalField("Цена за единицу, ₽", max_digits=10, decimal_places=2)
    sale_date = models.DateField("Дата продажи")
    region = models.CharField("Регион", max_length=100, choices=REGION_CHOICES)
    created_at = models.DateTimeField("Добавлено", auto_now_add=True)

    class Meta:
        verbose_name = "Продажа"
        verbose_name_plural = "Продажи"
        ordering = ["-sale_date", "-id"]

    def __str__(self):
        return f"{self.product} × {self.quantity} ({self.sale_date:%d.%m.%Y})"

    @property
    def revenue(self):
        return self.quantity * self.unit_price
