from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from config.admin_mixins import PaginatedAdminMixin
from .models import CustomUser, SavedAddress


class SavedAddressInline(admin.TabularInline):
    model = SavedAddress
    extra = 0
    fields = ("label", "street_address", "apartment_suite", "city", "state", "postal_code", "is_default")


@admin.register(CustomUser)
class CustomUserAdmin(PaginatedAdminMixin, UserAdmin):
    model = CustomUser
    list_display = ("email", "full_name", "phone_number", "is_staff", "is_active", "date_joined")
    list_filter = ("is_staff", "is_active", "date_joined")
    search_fields = ("email", "full_name", "phone_number", "google_sub")
    ordering = ("-date_joined",)
    inlines = [SavedAddressInline]

    # Email-based user admin has no username field
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Personal info", {"fields": ("full_name", "phone_number", "avatar_url", "google_sub")}),
        ("Permissions", {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")}),
        ("Important dates", {"fields": ("last_login", "date_joined")}),
    )
    add_fieldsets = (
        (None, {
            "classes": ("wide",),
            "fields": ("email", "full_name", "phone_number", "password"),
        }),
    )


@admin.register(SavedAddress)
class SavedAddressAdmin(PaginatedAdminMixin, admin.ModelAdmin):
    list_display = ("user", "label", "street_address", "city", "postal_code", "is_default", "created_at")
    list_filter = ("city", "state", "is_default")
    search_fields = ("user__email", "street_address", "postal_code", "delivery_notes")
