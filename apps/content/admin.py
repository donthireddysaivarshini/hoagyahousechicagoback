from django.contrib import admin
from django.utils.html import format_html
from content.models import (
    SiteSettings,
    HomepageHero,
    HomepageAbout,
    HomepageCategoryCard,
    AnnouncementBanner,
)


@admin.register(SiteSettings)
class SiteSettingsAdmin(admin.ModelAdmin):
    list_display = ("brand_name", "phone_display", "address_line", "sunday_hours")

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
