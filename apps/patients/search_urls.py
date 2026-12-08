from django.urls import path
from django.views.generic import RedirectView

from .search_views import patient_search

urlpatterns = [
    path("recherche/", patient_search, name="patient_search"),
    path("", RedirectView.as_view(pattern_name="patient_search", query_string=True)),
]
