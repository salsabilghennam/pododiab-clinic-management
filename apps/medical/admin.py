from django.contrib import admin

from .models import MedicalEntry, MedicalSummary, Medication


@admin.register(MedicalEntry)
class MedicalEntryAdmin(admin.ModelAdmin):
    list_display = ("patient", "category", "title", "is_active", "started_on")
    list_filter = ("category", "is_active")
    search_fields = ("title", "details", "patient__last_name", "patient__first_name")
    readonly_fields = ("created_at", "updated_at")
    autocomplete_fields = ("patient",)


@admin.register(MedicalSummary)
class MedicalSummaryAdmin(admin.ModelAdmin):
    list_display = ("patient", "updated_by", "updated_at")
    readonly_fields = ("updated_at",)
    autocomplete_fields = ("patient",)


@admin.register(Medication)
class MedicationAdmin(admin.ModelAdmin):
    list_display = ("patient", "name", "dosage", "frequency", "started_on", "removed_at")
    search_fields = ("name", "patient__last_name", "patient__first_name")
    readonly_fields = ("created_at", "updated_at")
    autocomplete_fields = ("patient",)
