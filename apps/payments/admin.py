from django.contrib import admin, messages
from config.admin_mixins import PaginatedAdminMixin
from payments.models import PaymentAttempt
from payments.adapters import CloverPaymentAdapter


@admin.register(PaymentAttempt)
class PaymentAttemptAdmin(PaginatedAdminMixin, admin.ModelAdmin):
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
    actions = ["issue_clover_refund"]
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

    @admin.action(description="Issue full Clover refund for selected succeeded payments")
    def issue_clover_refund(self, request, queryset):
        if not request.user.is_superuser:
            self.message_user(request, "Only superusers may issue Clover refunds.", level=messages.ERROR)
            return

        adapter = CloverPaymentAdapter()
        refunded_count = 0
        for attempt in queryset:
            if attempt.status not in ("succeeded", "confirmed") or not attempt.clover_charge_id:
                continue
            res = adapter.refund_charge(attempt.clover_charge_id, attempt.amount_cents)
            if res.get("success"):
                attempt.status = "refunded"
                attempt.save(update_fields=["status"])
                if attempt.order:
                    attempt.order.payment_status = "REFUNDED"
                    attempt.order.status = "CANCELLED"
                    attempt.order.save(update_fields=["payment_status", "status"])
                refunded_count += 1
            else:
                self.message_user(
                    request,
                    f"Refund failed for Attempt #{attempt.id}: {res.get('error_message') or 'Unknown error'}",
                    level=messages.ERROR,
                )
        if refunded_count:
            self.message_user(request, f"Successfully refunded {refunded_count} payment(s).", level=messages.SUCCESS)

    def has_add_permission(self, request):
        return False  # Transactions are created exclusively by the payment gateway
