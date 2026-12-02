from django.contrib import admin
from django.utils.html import format_html
from catalog.models import (
    Category,
    Product,
    ProductImage,
    ProductVariant,
    ProductModifierSetting,
    ModifierGroup,
    ModifierOption,
)


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("image_preview", "name", "slug", "sort_order", "is_active", "show_on_menu", "item_count_display")
    list_display_links = ("image_preview", "name")
    list_editable = ("sort_order", "is_active", "show_on_menu")
    search_fields = ("name", "slug", "description")
    prepopulated_fields = {"slug": ("name",)}
    readonly_fields = ("image_preview",)
    exclude = ("clover_id",)
    fields = ("name", "slug", "image", "image_preview", "icon", "description", "sort_order", "is_active", "show_on_menu")

    def image_preview(self, obj):
        if obj.image:
            return format_html(
                '<img src="{}" style="width:48px;height:48px;object-fit:cover;border-radius:6px;border:1px solid #444;" />',
                obj.image.url,
            )
        if obj.icon:
            return format_html('<span style="color:#a8a29e;font-size:11px;">Legacy: {}</span>', obj.icon)
        return "—"
    image_preview.short_description = "Preview"

    def item_count_display(self, obj):
        count = obj.item_count
        return format_html("<b>{}</b> items in stock", count)
    item_count_display.short_description = "In Stock Count"


class ProductImageInline(admin.TabularInline):
    model = ProductImage
    extra = 1
    fields = ("image", "image_preview", "alt_text", "is_primary", "sort_order")
    readonly_fields = ("image_preview",)

    def image_preview(self, obj):
        if obj.image:
            return format_html(
                '<img src="{}" style="width:64px;height:48px;object-fit:cover;border-radius:6px;border:1px solid #444;" />',
                obj.image.url,
            )
        return "—"
    image_preview.short_description = "Preview"


class ProductVariantInline(admin.TabularInline):
    model = ProductVariant
    extra = 1
    fields = ("name", "price_cents", "formatted_price", "is_default", "is_available", "sort_order")
    readonly_fields = ("formatted_price",)

    def formatted_price(self, obj):
        return f"${obj.price_cents / 100:.2f}" if obj.pk is not None and obj.price_cents is not None else "Auto"
    formatted_price.short_description = "Display Price"


class ProductModifierSettingInline(admin.TabularInline):
    model = ProductModifierSetting
    extra = 1
    fields = (
        "modifier_group",
        "options_preview",
        "display_order",
        "override_is_required",
        "override_min_required",
        "override_max_allowed",
    )
    readonly_fields = ("options_preview",)

    def options_preview(self, obj):
        if not obj.pk or not obj.modifier_group_id:
            return "Save or select group to view options"
        opts = list(obj.modifier_group.options.all())
        if not opts:
            return "No options in group yet"
        return ", ".join(str(o) for o in opts)
    options_preview.short_description = "Included Options"


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = (
        "image_preview",
        "name",
        "category",
        "sub_category",
        "formatted_price",
        "variant_count",
        "is_in_stock",
        "is_popular",
        "is_halal_certified",
        "sort_order",
    )
    list_display_links = ("image_preview", "name")
    list_per_page = 20
    ordering = ("sort_order", "name")
    # The 86-list instant toggle directly on the list view!
    list_editable = ("is_in_stock", "is_popular", "sort_order")
    list_filter = ("category", "is_in_stock", "is_popular", "is_halal_certified")
    search_fields = ("name", "short_description", "description", "details", "sub_category")
    prepopulated_fields = {"slug": ("name",)}
    readonly_fields = ("image_preview", "price_str")
    exclude = ("clover_id",)
    inlines = [ProductVariantInline, ProductModifierSettingInline, ProductImageInline]
    actions = ["mark_as_86_out_of_stock", "mark_as_in_stock"]

    fieldsets = (
        ("Core Identity", {
            "fields": ("category", "name", "slug", "sub_category", "prep_time_minutes")
        }),
        ("Structured Culinary Copy", {
            "fields": ("short_description", "description", "highlights", "ingredients", "dietary_notes", "details")
        }),
        ("Media & Upload", {
            "fields": ("image", "image_preview")
        }),
        ("Pricing & Availability", {
            "fields": ("price_cents", "price_str", "is_in_stock", "is_popular", "is_halal_certified", "sort_order")
        }),
        ("Legacy / Fallback Fields", {
            "fields": ("img",),
            "classes": ("collapse",),
        }),
    )

    def changelist_view(self, request, extra_context=None):
        req_per_page = request.GET.get("per_page")
        if req_per_page in ("20", "30"):
            request.session["product_admin_per_page"] = int(req_per_page)
            q = request.GET.copy()
            q.pop("per_page", None)
            request.GET = q
        active_per_page = request.session.get("product_admin_per_page", 20)
        self.list_per_page = active_per_page if active_per_page in (20, 30) else 20
        extra_context = extra_context or {}
        extra_context["active_per_page"] = self.list_per_page
        return super().changelist_view(request, extra_context=extra_context)

    def variant_count(self, obj):
        cnt = obj.variants.count()
        return f"{cnt} sizes" if cnt > 0 else "Single"
    variant_count.short_description = "Sizes"

    def image_preview(self, obj):
        if obj.image:
            return format_html(
                '<img src="{}" style="width:52px;height:42px;object-fit:cover;border-radius:6px;border:1px solid #444;" />',
                obj.image.url,
            )
        first_gallery = obj.images.first() if obj.pk else None
        if first_gallery and first_gallery.image:
            return format_html(
                '<img src="{}" style="width:52px;height:42px;object-fit:cover;border-radius:6px;border:1px solid #444;" />',
                first_gallery.image.url,
            )
        if obj.img:
            return format_html('<span style="color:#a8a29e;font-size:11px;">Legacy path</span>')
        return "No image"
    image_preview.short_description = "Image"

    def formatted_price(self, obj):
        return f"${obj.numeric_price:.2f}"
    formatted_price.short_description = "Price"
    formatted_price.admin_order_field = "price_cents"

    @admin.action(description="Kitchen: Mark selected items 86 (Out of Stock)")
    def mark_as_86_out_of_stock(self, request, queryset):
        updated = queryset.update(is_in_stock=False)
        self.message_user(request, f"{updated} item(s) marked as 86 / Out of Stock.")

    @admin.action(description="Kitchen: Mark selected items In Stock")
    def mark_as_in_stock(self, request, queryset):
        updated = queryset.update(is_in_stock=True)
        self.message_user(request, f"{updated} item(s) restored to In Stock.")


class ModifierOptionInline(admin.TabularInline):
    model = ModifierOption
    extra = 1
    fields = ("name", "image", "image_preview", "price_cents", "formatted_price", "is_default", "is_available", "sort_order")
    readonly_fields = ("image_preview", "formatted_price")

    def formatted_price(self, obj):
        return obj.formatted_price if obj.pk else "Auto"
    formatted_price.short_description = "Display Price"

    def image_preview(self, obj):
        if obj.image:
            return format_html(
                '<img src="{}" style="width:40px;height:40px;object-fit:cover;border-radius:4px;" />',
                obj.image.url,
            )
        return "—"
    image_preview.short_description = "Thumb"


@admin.register(ModifierGroup)
class ModifierGroupAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "internal_name",
        "selection_type",
        "is_required",
        "min_required",
        "max_allowed",
        "options_count",
        "sort_order",
    )
    list_filter = ("selection_type", "is_required")
    search_fields = ("name", "internal_name")
    exclude = ("clover_id",)
    filter_horizontal = ("products",)
    inlines = [ModifierOptionInline]

    def options_count(self, obj):
        return obj.options.count()
    options_count.short_description = "Options"


@admin.register(ModifierOption)
class ModifierOptionAdmin(admin.ModelAdmin):
    list_display = ("image_preview", "name", "modifier_group", "price_cents", "formatted_price", "is_default", "is_available", "sort_order")
    list_display_links = ("image_preview", "name")
    list_editable = ("price_cents", "is_default", "is_available", "sort_order")
    list_filter = ("modifier_group", "is_available", "is_default")
    search_fields = ("name", "modifier_group__name")
    readonly_fields = ("image_preview", "formatted_price")
    exclude = ("clover_id",)
    actions = ["mark_as_86", "mark_as_available"]

    def image_preview(self, obj):
        if obj.image:
            return format_html(
                '<img src="{}" style="width:36px;height:36px;object-fit:cover;border-radius:4px;" />',
                obj.image.url,
            )
        return "—"
    image_preview.short_description = "Thumb"

    def formatted_price(self, obj):
        if obj.price_cents > 0:
            return f"+${obj.price_adjustment:.2f}"
        return "$0.00"
    formatted_price.short_description = "Add-on Price"

    @admin.action(description="Mark selected options as Out of Stock")
    def mark_as_86(self, request, queryset):
        updated = queryset.update(is_available=False)
        self.message_user(request, f"{updated} option(s) marked out of stock.")

    @admin.action(description="Mark selected options as In Stock")
    def mark_as_available(self, request, queryset):
        updated = queryset.update(is_available=True)
        self.message_user(request, f"{updated} option(s) restored to in stock.")
