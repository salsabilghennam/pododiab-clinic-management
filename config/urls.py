
from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", RedirectView.as_view(pattern_name="patients:list"), name="home"),
    path("", include("apps.accounts.urls")),
    path("patients/", include("apps.patients.urls")),
]

handler403 = "apps.core.views.permission_denied"
