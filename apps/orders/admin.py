from urllib.parse import quote_plus
from django.contrib import admin
from django.urls import reverse
from django.utils.html import format_html
from config.admin_mixins import PaginatedAdminMixin
from orders.models import (
    ApplicationOrder,
    ApplicationOrderItem,
    PickupOrderProxy,
    DeliveryOrderProxy,
)


class OrderItemInline(admin.TabularInline):
    model = ApplicationOrderItem
    extra = 0
    fields = (
        "item_name",
        "variant_name_snapshot",
        "quantity",
        "base_price_cents_snapshot",
        "unit_price_cents",
        "modifiers_summary",
        "line_total_cents",
    )
    readonly_fields = (
        "item_name",
        "variant_name_snapshot",
        "quantity",
        "base_price_cents_snapshot",
        "unit_price_cents",
        "modifiers_summary",
        "line_total_cents",
    )

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(ApplicationOrder)
class ApplicationOrderAdmin(PaginatedAdminMixin, admin.ModelAdmin):
    list_display = (
        "order_number",
        "customer_name",
        "customer_call_link",
        "fulfillment_badge",
        "status",
        "payment_badge",
        "total_display",
        "created_at",
    )
    list_display_links = ("order_number",)
    list_editable = ("status",)
    list_filter = ("status", "payment_status", "fulfillment_type", "created_at")
    search_fields = (
        "order_number",
        "customer_name",
        "customer_email",
        "customer_phone",
        "clover_order_id",
        "coupon_code_snapshot",
    )
    readonly_fields = (
        "order_number",
        "created_at",
        "updated_at",
        "total_display",
        "customer_call_link",
        "maps_direction_link",
        "payment_reference_display",
        "kot_ticket_display",
    )
    inlines = [OrderItemInline]
    actions = [
        "mark_confirmed_action",
        "mark_preparing_action",
        "mark_ready_action",
        "mark_completed_action",
        "mark_cancelled_action",
    ]

    fieldsets = (
        ("Order Identification", {
            "fields": ("order_number", "status", "payment_status", "created_at", "updated_at")
        }),
        ("Customer & Contact", {
            "fields": ("customer_name", "customer_email", "customer_phone", "customer_call_link", "user")
        }),
        ("Fulfillment & Delivery", {
            "fields": (
                "fulfillment_type",
                "delivery_address",
                "maps_direction_link",
                "delivery_distance_miles",
                "order_notes",
            )
        }),
        ("Financial Totals & Payment Reference", {
            "fields": (
                "subtotal_cents",
                "coupon_code_snapshot",
                "discount_cents",
                "tax_cents",
                "delivery_fee_cents",
                "tip_cents",
                "total_cents",
                "total_display",
                "clover_order_id",
                "payment_reference_display",
            )
        }),
        ("Kitchen Order Ticket (KOT)", {
            "fields": ("kot_ticket_display",),
            "classes": ("collapse",),
        }),
    )

    def get_queryset(self, request):
        return super().get_queryset(request).prefetch_related("payments", "items")

    def customer_call_link(self, obj):
        if not obj.customer_phone:
            return "-"
        tel = "".join(ch for ch in obj.customer_phone if ch.isdigit() or ch == "+")
        return format_html('<a href="tel:{}" style="color: #ffb834;">{}</a>', tel, obj.customer_phone)
    customer_call_link.short_description = "Phone"

    def maps_direction_link(self, obj):
        if obj.fulfillment_type != "DELIVERY" or not obj.delivery_address:
            return "Store Pickup"
        url = f"https://www.google.com/maps/dir/?api=1&destination={quote_plus(obj.delivery_address)}"
        return format_html(
            '<a href="{}" target="_blank" rel="noopener noreferrer" style="color: #4ade80; font-weight: 600;">Open Google Maps Directions &rarr;</a>',
            url,
        )
    maps_direction_link.short_description = "Delivery Route"

    def payment_reference_display(self, obj):
        attempts = list(obj.payments.all())
        if not attempts:
            return "No gateway attempt recorded"
        latest = attempts[0]
        try:
            url = reverse("admin:payments_paymentattempt_change", args=[latest.id])
            return format_html(
                '<a href="{}" style="color: #ffb834;">#{} · {} {} · {}</a>',
                url,
                latest.id,
                (latest.card_brand or "CARD").upper(),
                latest.card_last4 or "****",
                latest.clover_charge_id or latest.status,
            )
        except Exception:
            return f"#{latest.id} ({latest.status})"
    payment_reference_display.short_description = "Payment Transaction"

    def total_display(self, obj):
        return f"${obj.total_cents / 100:.2f}"
    total_display.short_description = "Total ($)"

    def fulfillment_badge(self, obj):
        color = "#17a2b8" if obj.fulfillment_type == "DELIVERY" else "#6c757d"
        return format_html(
            '<span style="background-color: {}; color: white; padding: 3px 8px; border-radius: 4px; font-weight: bold; font-size: 11px;">{}</span>',
            color,
            obj.fulfillment_type,
        )
    fulfillment_badge.short_description = "Fulfillment"

    def status_badge(self, obj):
        colors = {
            "RECEIVED": "#ffc107",
            "CONFIRMED": "#007bff",
            "PREPARING": "#fd7e14",
            "READY_FOR_PICKUP": "#20c997",
            "OUT_FOR_DELIVERY": "#6f42c1",
            "COMPLETED": "#28a745",
            "CANCELLED": "#dc3545",
        }
        color = colors.get(obj.status, "#6c757d")
        return format_html(
            '<span style="background-color: {}; color: white; padding: 3px 8px; border-radius: 4px; font-weight: bold; font-size: 11px;">{}</span>',
            color,
            obj.status,
        )
    status_badge.short_description = "Status"

    def payment_badge(self, obj):
        colors = {
            "PAID": "#28a745",
            "UNPAID": "#ffc107",
            "FAILED": "#dc3545",
            "REFUNDED": "#6c757d",
        }
        color = colors.get(obj.payment_status, "#6c757d")
        return format_html(
            '<span style="background-color: {}; color: white; padding: 3px 8px; border-radius: 4px; font-weight: bold; font-size: 11px;">{}</span>',
            color,
            obj.payment_status,
        )
    payment_badge.short_description = "Payment"

    def kot_ticket_display(self, obj):
        ticket = obj.get_kot_ticket()
        return format_html(
            '<pre style="background: #111; color: #ffb834; padding: 16px; border-radius: 6px; font-family: monospace; font-size: 12px; line-height: 1.4;">{}</pre>',
            ticket,
        )
    kot_ticket_display.short_description = "Printed KOT Ticket"

    # Bulk actions for Kitchen Console
    def mark_confirmed_action(self, request, queryset):
        for o in queryset:
            o.mark_confirmed()
        self.message_user(request, f"{queryset.count()} order(s) marked CONFIRMED.")
    mark_confirmed_action.short_description = "⚡ Mark as Confirmed (Paid)"

    def mark_preparing_action(self, request, queryset):
        for o in queryset:
            o.mark_preparing()
        self.message_user(request, f"{queryset.count()} order(s) marked PREPARING on grill.")
    mark_preparing_action.short_description = "🔥 Mark as Preparing (In Kitchen)"

    def mark_ready_action(self, request, queryset):
        for o in queryset:
            o.mark_ready()
        self.message_user(request, f"{queryset.count()} order(s) marked READY.")
    mark_ready_action.short_description = "📦 Mark as Ready for Pickup / Dispatch"

    def mark_completed_action(self, request, queryset):
        for o in queryset:
            o.mark_completed()
        self.message_user(request, f"{queryset.count()} order(s) marked COMPLETED.")
    mark_completed_action.short_description = "✅ Mark as Completed (Fulfilled)"

    def mark_cancelled_action(self, request, queryset):
        for o in queryset:
            o.mark_cancelled(reason="Cancelled from Admin Console")
        self.message_user(request, f"{queryset.count()} order(s) marked CANCELLED.")
    mark_cancelled_action.short_description = "❌ Mark as Cancelled"


@admin.register(PickupOrderProxy)
class PickupOrderAdmin(ApplicationOrderAdmin):
    list_display = (
        "order_number",
        "customer_name",
        "customer_call_link",
        "status",
        "payment_badge",
        "total_display",
        "created_at",
    )
    list_display_links = ("order_number",)
    list_editable = ("status",)
    list_filter = ("status", "payment_status", "created_at")

    def get_queryset(self, request):
        return super().get_queryset(request).filter(fulfillment_type="PICKUP")


@admin.register(DeliveryOrderProxy)
class DeliveryOrderAdmin(ApplicationOrderAdmin):
    list_display = (
        "order_number",
        "customer_name",
        "customer_call_link",
        "delivery_distance_miles",
        "maps_direction_link",
        "status",
        "payment_badge",
        "total_display",
        "created_at",
    )
    list_display_links = ("order_number",)
    list_editable = ("status",)
    list_filter = ("status", "payment_status", "created_at")

    def get_queryset(self, request):
        return super().get_queryset(request).filter(fulfillment_type="DELIVERY")
