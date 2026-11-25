from django.contrib import admin
from payments.models import PaymentAttempt


@admin.register(PaymentAttempt)
class PaymentAttemptAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "order_link",
        "amount_display",
        "status",
        "card_brand",
        "card_last4",
        "clover_charge_id",
        "created_at",
    )
    list_filter = ("status", "card_brand", "created_at")
    search_fields = (
        "clover_charge_id",
        "idempotency_key",
        "order__id",
        "order__customer_email",
        "order__customer_name",
    )
    readonly_fields = (
        "id",
        "order",
        "amount_cents",
        "amount_display",
        "clover_charge_id",
        "source_token",
        "status",
        "idempotency_key",
        "card_brand",
        "card_last4",
        "error_message",
        "raw_response",
        "created_at",
    )

    def order_link(self, obj):
        if obj.order:
            return f"Order #{obj.order.id} ({obj.order.customer_name})"
        return "Direct"
    order_link.short_description = "Order"

    def has_add_permission(self, request):
        return False  # Transactions are created exclusively by the payment gateway
