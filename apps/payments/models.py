from django.db import models
from orders.models import ApplicationOrder


class PaymentAttempt(models.Model):
    order = models.ForeignKey(
        ApplicationOrder,
        related_name="payments",
        on_delete=models.CASCADE,
        null=True,
        blank=True
    )
    clover_charge_id = models.CharField(max_length=64, blank=True, null=True, db_index=True)
    source_token = models.CharField(max_length=128, blank=True)
    amount_cents = models.PositiveIntegerField()
    status = models.CharField(max_length=32, default="pending", db_index=True)
    idempotency_key = models.CharField(max_length=64, unique=True, db_index=True)
    card_brand = models.CharField(max_length=32, blank=True)
    card_last4 = models.CharField(max_length=4, blank=True)
    error_message = models.TextField(blank=True)
    raw_response = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Payment Transaction"
        verbose_name_plural = "Payment Transactions"

    def __str__(self):
        order_str = f"Order #{self.order.id}" if self.order else "Direct Charge"
        return f"{order_str} - {self.status.upper()} (${self.amount_cents / 100:.2f})"

    @property
    def amount_display(self):
        return f"${self.amount_cents / 100:.2f}"
