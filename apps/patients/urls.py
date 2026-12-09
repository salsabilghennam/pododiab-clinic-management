from django.urls import path

from . import views

app_name = "patients"

urlpatterns = [
    path("", views.patient_list, name="list"),
    path("nouveau/", views.patient_create, name="create"),
    path("verifier-telephone/", views.phone_check, name="phone_check"),
    path("<int:pk>/", views.patient_detail, name="detail"),
    path("<int:pk>/modifier/", views.patient_update, name="update"),
]
