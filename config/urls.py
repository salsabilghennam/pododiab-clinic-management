"""URL configuration for the Pododiab project."""

from django.contrib import admin
from django.urls import include, path

from apps.core.views import home

urlpatterns = [
    path("", home, name="home"),
    path("tableau-de-bord/", include("apps.core.urls")),
    path("", include("apps.accounts.urls")),
    path("patients/", include("apps.patients.urls")),
    path("admin/", admin.site.urls),
]

handler403 = "apps.core.views.permission_denied"
