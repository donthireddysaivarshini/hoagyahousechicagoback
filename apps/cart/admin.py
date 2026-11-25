from django.contrib import admin
from django.utils.html import format_html
from cart.models import Coupon, Cart, CartItem


@admin.register(Coupon)
class CouponAdmin(admin.ModelAdmin):
    list_display = (
        "code",
        "discount_badge",
        "min_subtotal_display",
        "usage_display",
        "is_active",
        "valid_from",
        "valid_until",
    )
    list_filter = ("discount_type", "is_active")
    search_fields = ("code",)
    list_editable = ("is_active",)

    def discount_badge(self, obj):
        if obj.discount_type == "PERCENTAGE":
            return format_html("<span style='color: #d97706; font-weight: bold;'>{}% OFF</span>", obj.discount_value)
        return format_html("<span style='color: #10b981; font-weight: bold;'>${:.2f} OFF</span>", obj.discount_value)
    discount_badge.short_description = "Discount"

    def min_subtotal_display(self, obj):
        if obj.min_order_subtotal_cents > 0:
            return f"${obj.min_order_subtotal_cents / 100:.2f}"
        return "None"
    min_subtotal_display.short_description = "Min Spend"

    def usage_display(self, obj):
        limit = obj.usage_limit if obj.usage_limit is not None else "∞"
        return f"{obj.times_used} / {limit}"
    usage_display.short_description = "Usage"


class CartItemInline(admin.TabularInline):
    model = CartItem
    extra = 0
    fields = ("product", "quantity", "unit_price_display", "line_total_display")
    readonly_fields = ("unit_price_display", "line_total_display")

    def unit_price_display(self, obj):
        return f"${obj.unit_price:.2f}" if obj.pk else "$0.00"
    unit_price_display.short_description = "Unit Price"

    def line_total_display(self, obj):
        return f"${obj.line_total:.2f}" if obj.pk else "$0.00"
    line_total_display.short_description = "Line Total"


@admin.register(Cart)
class CartAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "session_key", "items_count", "subtotal_display", "created_at")
    search_fields = ("session_key", "user__email")
    inlines = [CartItemInline]

    def items_count(self, obj):
        return obj.items.count()
    items_count.short_description = "Items"

    def subtotal_display(self, obj):
        return f"${obj.subtotal:.2f}"
    subtotal_display.short_description = "Subtotal"
