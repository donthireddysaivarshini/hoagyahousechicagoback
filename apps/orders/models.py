from django.db import models
from django.conf import settings
from catalog.models import Product


class ApplicationOrder(models.Model):
    STATUS_CHOICES = (
        ("DRAFT", "Draft"),
        ("PENDING_PAYMENT", "Pending Payment"),
        ("CONFIRMED", "Confirmed"),
        ("PROCESSING", "In Kitchen"),
        ("FULFILLED", "Fulfilled"),
        ("CANCELLED", "Cancelled"),
        ("REFUNDED", "Refunded"),
    )
    PAYMENT_STATUS_CHOICES = (
        ("UNPAID", "Unpaid"),
        ("PAID", "Paid"),
        ("FAILED", "Failed"),
        ("REFUNDED", "Refunded"),
    )
    FULFILLMENT_CHOICES = (
        ("PICKUP", "Store Pickup"),
        ("DELIVERY", "Local Delivery (within 3 miles)"),
    )

    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="orders")
    customer_name = models.CharField(max_length=128)
    customer_email = models.EmailField()
    customer_phone = models.CharField(max_length=32)

    clover_order_id = models.CharField(max_length=64, blank=True, null=True, db_index=True)
    fulfillment_type = models.CharField(max_length=16, choices=FULFILLMENT_CHOICES, default="PICKUP")
    delivery_address = models.TextField(blank=True)
    delivery_distance_miles = models.DecimalField(max_digits=4, decimal_places=1, default=0.0)

    subtotal_cents = models.PositiveIntegerField(default=0)
    tax_cents = models.PositiveIntegerField(default=0, help_text="Chicago 10.25% restaurant meal tax")
    delivery_fee_cents = models.PositiveIntegerField(default=0)
    discount_cents = models.PositiveIntegerField(default=0)
    total_cents = models.PositiveIntegerField(default=0)

    status = models.CharField(max_length=24, choices=STATUS_CHOICES, default="DRAFT", db_index=True)
    payment_status = models.CharField(max_length=24, choices=PAYMENT_STATUS_CHOICES, default="UNPAID")
    order_notes = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Order #{self.id} - {self.customer_name} (${self.total_cents / 100:.2f})"

    @property
    def total(self):
        return self.total_cents / 100.0

    @property
    def subtotal(self):
        return self.subtotal_cents / 100.0

    @property
    def tax(self):
        return self.tax_cents / 100.0

    @property
    def delivery_fee(self):
        return self.delivery_fee_cents / 100.0


class ApplicationOrderItem(models.Model):
    order = models.ForeignKey(ApplicationOrder, related_name="items", on_delete=models.CASCADE)
    product = models.ForeignKey(Product, null=True, on_delete=models.SET_NULL)
    item_name = models.CharField(max_length=255)
    unit_price_cents = models.PositiveIntegerField(default=0)
    quantity = models.PositiveIntegerField(default=1)
    modifiers_summary = models.TextField(blank=True)
    line_total_cents = models.PositiveIntegerField(default=0)

    def __str__(self):
        return f"{self.quantity}x {self.item_name} (${self.line_total_cents / 100:.2f})"
