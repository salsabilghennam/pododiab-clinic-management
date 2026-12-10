from django.urls import path

from . import views

app_name = "patients"

urlpatterns = [
    path("", views.patient_list, name="list"),
    path("<int:pk>/", views.patient_detail, name="detail"),
    path("<int:pk>/modifier/", views.patient_edit, name="edit"),
    # Clinical URLs: doctor only (assistant -> 403)
    path("<int:pk>/consultations/", views.patient_consultations, name="consultations"),
    path("<int:pk>/documents/", views.patient_documents, name="documents"),
    path("<int:pk>/archiver/", views.patient_archive, name="archive"),
]
