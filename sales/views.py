import os

from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Count, DecimalField, ExpressionWrapper, F, Sum
from django.db.models.deletion import ProtectedError
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render

from .forms import CategoryForm, ProductForm, SaleForm
from .models import Category, Product, Sale

REVENUE_EXPR = ExpressionWrapper(
    F("quantity") * F("unit_price"),
    output_field=DecimalField(max_digits=14, decimal_places=2),
)


def healthz(request):
    return HttpResponse("ok")


def home(request):
    totals = Sale.objects.aggregate(revenue=Sum(REVENUE_EXPR), sales_count=Count("id"))
    context = {
        "revenue": totals["revenue"] or 0,
        "sales_count": totals["sales_count"],
        "products_count": Product.objects.count(),
        "categories_count": Category.objects.count(),
        "recent_sales": Sale.objects.select_related("product", "product__category")[:10],
        "metabase_url": os.environ.get("METABASE_PUBLIC_URL", "http://localhost:3000"),
    }
    return render(request, "home.html", context)


def _edit(request, form_class, instance, title, list_url_name):
    form = form_class(request.POST or None, instance=instance)
    if request.method == "POST" and form.is_valid():
        obj = form.save()
        messages.success(request, f"Сохранено: {obj}")
        return redirect(list_url_name)
    return render(request, "sales/form.html", {"form": form, "title": title, "back_url": list_url_name})


def _delete(request, obj, list_url_name, protected_msg):
    if request.method == "POST":
        name = str(obj)
        try:
            obj.delete()
        except ProtectedError:
            messages.error(request, protected_msg)
        else:
            messages.success(request, f"Удалено: {name}")
        return redirect(list_url_name)
    return render(request, "sales/confirm_delete.html", {"object": obj, "back_url": list_url_name})


# --- Категории ---

def category_list(request):
    categories = Category.objects.annotate(products_count=Count("products"))
    return render(request, "sales/category_list.html", {"categories": categories})


def category_create(request):
    return _edit(request, CategoryForm, None, "Новая категория", "category_list")


def category_update(request, pk):
    obj = get_object_or_404(Category, pk=pk)
    return _edit(request, CategoryForm, obj, f"Категория: {obj.name}", "category_list")


def category_delete(request, pk):
    obj = get_object_or_404(Category, pk=pk)
    return _delete(
        request, obj, "category_list",
        "Нельзя удалить категорию: к ней привязаны товары. Сначала удали или перенеси товары.",
    )


# --- Товары ---

def product_list(request):
    products = Product.objects.select_related("category").annotate(sales_count=Count("sales"))
    return render(request, "sales/product_list.html", {"products": products})


def product_create(request):
    return _edit(request, ProductForm, None, "Новый товар", "product_list")


def product_update(request, pk):
    obj = get_object_or_404(Product, pk=pk)
    return _edit(request, ProductForm, obj, f"Товар: {obj.name}", "product_list")


def product_delete(request, pk):
    obj = get_object_or_404(Product, pk=pk)
    return _delete(
        request, obj, "product_list",
        "Нельзя удалить товар: по нему есть продажи. Сначала удали продажи этого товара.",
    )


# --- Продажи ---

def sale_list(request):
    sales = Sale.objects.select_related("product", "product__category")
    region = request.GET.get("region", "")
    if region:
        sales = sales.filter(region=region)
    page_obj = Paginator(sales, 25).get_page(request.GET.get("page"))
    return render(request, "sales/sale_list.html", {
        "page_obj": page_obj,
        "region": region,
        "regions": [value for value, _label in Sale.REGION_CHOICES],
    })


def sale_create(request):
    return _edit(request, SaleForm, None, "Новая продажа", "sale_list")


def sale_update(request, pk):
    obj = get_object_or_404(Sale, pk=pk)
    return _edit(request, SaleForm, obj, f"Продажа #{obj.pk}", "sale_list")


def sale_delete(request, pk):
    obj = get_object_or_404(Sale, pk=pk)
    return _delete(request, obj, "sale_list", "Не удалось удалить продажу.")
