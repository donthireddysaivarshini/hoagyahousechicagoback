from django.db import models
from orders.models import ApplicationOrder


class PaymentAttempt(models.Model):
    order = models.ForeignKey(ApplicationOrder, related_name="payments", on_delete=models.CASCADE)
    clover_charge_id = models.CharField(max_length=64, blank=True, null=True, db_index=True)
    source_token = models.CharField(max_length=128, blank=True)
    amount_cents = models.PositiveIntegerField()
    status = models.CharField(max_length=32, default="pending")
    idempotency_key = models.CharField(max_length=64, unique=True, db_index=True)
    error_message = models.TextField(blank=True)
    raw_response = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Payment for Order #{self.order.id} - {self.status} (${self.amount_cents / 100:.2f})"
