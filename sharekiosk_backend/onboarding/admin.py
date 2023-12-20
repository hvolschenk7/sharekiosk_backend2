from django.contrib import admin
from .models import Onboarding


@admin.register(Onboarding)
class OnboardingAdmin(admin.ModelAdmin):
    list_display = ("applicant_id", "username",  "email", "status", "synced",)
    list_filter = ("created", "modified", "status", "synced",)
