from django.urls import path

from apps.medical import views as medical_views

from . import views

app_name = "patients"

urlpatterns = [
    path("", views.patient_list, name="list"),
    path("nouveau/", views.patient_create, name="create"),
    path("verifier-telephone/", views.phone_check, name="phone_check"),
    path("<int:pk>/", views.patient_detail, name="detail"),
    path("<int:pk>/modifier/", views.patient_update, name="update"),
    path("<int:pk>/resume/", medical_views.summary_update, name="summary_update"),
    path("<int:pk>/medicaments/", medical_views.medication_create, name="medication_create"),
    path(
        "<int:pk>/medicaments/<int:med_pk>/",
        medical_views.medication_update,
        name="medication_update",
    ),
    path(
        "<int:pk>/medicaments/<int:med_pk>/retirer/",
        medical_views.medication_remove,
        name="medication_remove",
    ),
]
