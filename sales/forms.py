from django import forms

from .models import Category, Product, Sale


class CategoryForm(forms.ModelForm):
    class Meta:
        model = Category
        fields = ["name"]


class ProductForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = ["name", "category", "price"]


class SaleForm(forms.ModelForm):
    quantity = forms.IntegerField(min_value=1, label="Количество")
    unit_price = forms.DecimalField(
        required=False,
        max_digits=10,
        decimal_places=2,
        min_value=0,
        label="Цена за единицу, ₽",
        help_text="Оставь пустым — подставится текущая цена товара.",
    )

    class Meta:
        model = Sale
        fields = ["product", "quantity", "unit_price", "sale_date", "region"]
        widgets = {"sale_date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")}

    def clean(self):
        cleaned = super().clean()
        product = cleaned.get("product")
        if product and cleaned.get("unit_price") is None:
            cleaned["unit_price"] = product.price
        return cleaned
