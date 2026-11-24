from django.contrib import admin
from django.utils.html import format_html
from catalog.models import Category, Product, ModifierGroup, ModifierOption


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "icon", "sort_order", "is_active", "item_count_display")
    list_editable = ("sort_order", "is_active")
    search_fields = ("name", "slug", "description")
    prepopulated_fields = {"slug": ("name",)}

    def item_count_display(self, obj):
        count = obj.item_count
        return format_html("<b>{}</b> items in stock", count)
    item_count_display.short_description = "In Stock Count"


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "category",
        "sub_category",
        "formatted_price",
        "is_in_stock",
        "is_popular",
        "is_halal_certified",
        "sort_order",
    )
    # The 86-list instant toggle directly on the list view!
    list_editable = ("is_in_stock", "is_popular", "sort_order")
    list_filter = ("category", "is_in_stock", "is_popular", "is_halal_certified")
    search_fields = ("name", "details", "sub_category")
    prepopulated_fields = {"slug": ("name",)}
    filter_horizontal = ()
    actions = ["mark_as_86_out_of_stock", "mark_as_in_stock"]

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
    fields = ("name", "price_cents", "is_available", "sort_order")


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
    filter_horizontal = ("products",)
    inlines = [ModifierOptionInline]

    def options_count(self, obj):
        return obj.options.count()
    options_count.short_description = "Options"


@admin.register(ModifierOption)
class ModifierOptionAdmin(admin.ModelAdmin):
    list_display = ("name", "modifier_group", "price_cents", "is_available", "sort_order")
    list_editable = ("price_cents", "is_available", "sort_order")
    list_filter = ("modifier_group", "is_available")
    search_fields = ("name", "modifier_group__name")
    actions = ["mark_as_86", "mark_as_available"]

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
