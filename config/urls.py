from django.conf import settings
from django.contrib import admin
from django.contrib.staticfiles import views as staticfiles_views
from django.urls import include, path, re_path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("sales.urls")),
]

# Отдаём статику (CSS/JS админки) и под gunicorn в DEBUG-режиме демо.
if settings.DEBUG:
    urlpatterns += [
        re_path(r"^static/(?P<path>.*)$", staticfiles_views.serve),
    ]
