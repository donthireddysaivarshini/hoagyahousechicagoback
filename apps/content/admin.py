from django import forms
from django.contrib import admin
from django.utils.html import format_html
from content.models import (
    SiteSettings,
    HomepageHero,
    HomepageAbout,
    HomepageCategoryCard,
    AnnouncementBanner,
)


class SiteSettingsAdminForm(forms.ModelForm):
    delivery_fee_dollars = forms.DecimalField(
        label="Delivery Fee ($)",
        min_value=0,
        decimal_places=2,
        help_text="Local delivery fee in dollars (e.g. 3.99 for $3.99).",
    )
    min_delivery_dollars = forms.DecimalField(
        label="Min Delivery Order ($)",
        min_value=0,
        decimal_places=2,
        help_text="Minimum order subtotal in dollars for delivery (e.g. 15.00).",
    )

    class Meta:
        model = SiteSettings
        fields = (
            "brand_name",
            "tagline",
            "phone_display",
            "phone_href",
            "email",
            "address_line",
            "mon_thu_hours",
            "fri_sat_hours",
            "sunday_hours",
            "doordash_url",
            "ubereats_url",
            "tax_rate_percent",
            "delivery_fee_dollars",
            "local_delivery_radius_miles",
            "min_delivery_dollars",
        )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk:
            self.fields["delivery_fee_dollars"].initial = round(self.instance.local_delivery_fee_cents / 100.0, 2)
            self.fields["min_delivery_dollars"].initial = round(self.instance.min_delivery_subtotal_cents / 100.0, 2)
        else:
            self.fields["delivery_fee_dollars"].initial = 3.99
            self.fields["min_delivery_dollars"].initial = 15.00

    def save(self, commit=True):
        instance = super().save(commit=False)
        instance.local_delivery_fee_cents = int(round(float(self.cleaned_data.get("delivery_fee_dollars") or 0) * 100))
        instance.min_delivery_subtotal_cents = int(round(float(self.cleaned_data.get("min_delivery_dollars") or 0) * 100))
        if commit:
            instance.save()
        return instance


@admin.register(SiteSettings)
class SiteSettingsAdmin(admin.ModelAdmin):
    form = SiteSettingsAdminForm
    list_display = (
        "brand_name",
        "tax_rate_display",
        "delivery_fee_display",
        "local_delivery_radius_miles",
        "phone_display",
    )
    fieldsets = (
        ("Tax, Delivery Fee & Radius (Live Checkout)", {
            "fields": (
                "tax_rate_percent",
                "delivery_fee_dollars",
                "local_delivery_radius_miles",
                "min_delivery_dollars",
            )
        }),
        ("Store Identity & Contact", {
            "fields": ("brand_name", "tagline", "phone_display", "phone_href", "email", "address_line")
        }),
        ("Store Hours", {
            "fields": ("mon_thu_hours", "fri_sat_hours", "sunday_hours")
        }),
        ("External Ordering Links", {
            "fields": ("doordash_url", "ubereats_url")
        }),
    )

    def tax_rate_display(self, obj):
        return f"{float(obj.tax_rate_percent or 0):g}%"
    tax_rate_display.short_description = "Meal Tax"

    def delivery_fee_display(self, obj):
        return f"${obj.local_delivery_fee_cents / 100:.2f}"
    delivery_fee_display.short_description = "Delivery Fee"

    def has_add_permission(self, request):
        return SiteSettings.objects.count() == 0


@admin.register(HomepageHero)
class HomepageHeroAdmin(admin.ModelAdmin):
    list_display = ("heading_lead", "heading_accent", "hero_preview", "is_active")
    list_editable = ("is_active",)
    readonly_fields = ("hero_preview",)

    def hero_preview(self, obj):
        if obj.hero_image:
            return format_html(
                '<img src="{}" style="width:72px;height:48px;object-fit:cover;border-radius:6px;" />',
                obj.hero_image.url,
            )
        return obj.legacy_hero_image or "—"
    hero_preview.short_description = "Hero Photo"


@admin.register(HomepageAbout)
class HomepageAboutAdmin(admin.ModelAdmin):
    list_display = ("heading", "eyebrow", "about_preview", "is_active")
    list_editable = ("is_active",)
    readonly_fields = ("about_preview",)

    def about_preview(self, obj):
        if obj.about_image:
            return format_html(
                '<img src="{}" style="width:72px;height:48px;object-fit:cover;border-radius:6px;" />',
                obj.about_image.url,
            )
        return obj.legacy_about_image or "—"
    about_preview.short_description = "About Photo"


@admin.register(HomepageCategoryCard)
class HomepageCategoryCardAdmin(admin.ModelAdmin):
    list_display = (
        "card_preview",
        "display_order",
        "title_line_1",
        "title_line_2",
        "target_category",
        "target_sub_category",
        "is_visible",
    )
    list_display_links = ("card_preview", "title_line_1", "title_line_2")
    list_editable = ("display_order", "is_visible")
    list_filter = ("is_visible", "target_category")
    search_fields = ("title_line_1", "title_line_2", "full_name")
    readonly_fields = ("card_preview",)

    def card_preview(self, obj):
        if obj.image:
            return format_html(
                '<img src="{}" style="width:52px;height:52px;object-fit:cover;border-radius:6px;" />',
                obj.image.url,
            )
        return obj.legacy_image or "—"
    card_preview.short_description = "Image"


@admin.register(AnnouncementBanner)
class AnnouncementBannerAdmin(admin.ModelAdmin):
    list_display = ("banner_preview", "title", "message", "sort_order", "is_active")
    list_editable = ("sort_order", "is_active")
    readonly_fields = ("banner_preview",)

    def banner_preview(self, obj):
        if obj.image:
            return format_html(
                '<img src="{}" style="width:72px;height:36px;object-fit:cover;border-radius:4px;" />',
                obj.image.url,
            )
        return "—"
    banner_preview.short_description = "Banner"
