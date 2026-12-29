import random
import string
from django.db import models
from django.conf import settings
from django.utils import timezone
from catalog.models import Product


def generate_unique_order_number():
    """
    Generates human-readable restaurant order number: HH-YYMM-XXXX
    e.g. HH-2611-8F92
    """
    now = timezone.now()
    prefix = f"HH-{now.strftime('%y%m')}"
    suffix = "".join(random.choices(string.digits + string.ascii_uppercase, k=4))
    return f"{prefix}-{suffix}"


class ApplicationOrder(models.Model):
    STATUS_CHOICES = (
        ("RECEIVED", "Received / Pending Payment"),
        ("CONFIRMED", "Confirmed / Paid"),
        ("PREPARING", "Preparing on Grill"),
        ("READY_FOR_PICKUP", "Ready for Pickup"),
        ("OUT_FOR_DELIVERY", "Out for Delivery"),
        ("COMPLETED", "Completed / Fulfilled"),
        ("CANCELLED", "Cancelled"),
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

    order_number = models.CharField(
        max_length=32,
        unique=True,
        blank=True,
        db_index=True,
        help_text="Format: HH-YYMM-XXXX"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="orders"
    )
    customer_name = models.CharField(max_length=128)
    customer_email = models.EmailField(db_index=True)
    customer_phone = models.CharField(max_length=32)

    clover_order_id = models.CharField(max_length=64, blank=True, null=True, db_index=True)
    fulfillment_type = models.CharField(max_length=16, choices=FULFILLMENT_CHOICES, default="PICKUP")
    delivery_address = models.TextField(blank=True)
    delivery_distance_miles = models.DecimalField(max_digits=4, decimal_places=1, default=0.0)

    subtotal_cents = models.PositiveIntegerField(default=0)
    tax_cents = models.PositiveIntegerField(default=0, help_text="Chicago 10.25% restaurant meal tax")
    delivery_fee_cents = models.PositiveIntegerField(default=0)
    discount_cents = models.PositiveIntegerField(default=0)
    coupon_code_snapshot = models.CharField(max_length=64, blank=True)
    tip_cents = models.PositiveIntegerField(default=0)
    total_cents = models.PositiveIntegerField(default=0)
    points_earned = models.PositiveIntegerField(default=0)
    points_redeemed = models.PositiveIntegerField(default=0)

    status = models.CharField(max_length=24, choices=STATUS_CHOICES, default="RECEIVED", db_index=True)
    payment_status = models.CharField(max_length=24, choices=PAYMENT_STATUS_CHOICES, default="UNPAID", db_index=True)
    order_notes = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Order"
        verbose_name_plural = "Orders"

    def save(self, *args, **kwargs):
        if not self.order_number:
            num = generate_unique_order_number()
            # Ensure uniqueness
            while ApplicationOrder.objects.filter(order_number=num).exists():
                num = generate_unique_order_number()
            self.order_number = num
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.order_number} - {self.customer_name} (${self.total_cents / 100:.2f})"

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

    @property
    def discount(self):
        return self.discount_cents / 100.0

    @property
    def status_label(self):
        labels = {
            "RECEIVED": "Order Received",
            "CONFIRMED": "Order Confirmed",
            "PREPARING": "Preparing on Grill",
            "READY_FOR_PICKUP": "Ready for Pickup",
            "OUT_FOR_DELIVERY": "Out for Delivery",
            "COMPLETED": "Fulfilled & Completed",
            "CANCELLED": "Cancelled",
        }
        return labels.get(self.status, self.status)

    def mark_confirmed(self):
        self.status = "CONFIRMED"
        self.payment_status = "PAID"
        self.save(update_fields=["status", "payment_status", "updated_at"])

    def mark_preparing(self):
        self.status = "PREPARING"
        self.save(update_fields=["status", "updated_at"])

    def mark_ready(self):
        if self.fulfillment_type == "DELIVERY":
            self.status = "OUT_FOR_DELIVERY"
        else:
            self.status = "READY_FOR_PICKUP"
        self.save(update_fields=["status", "updated_at"])

    def mark_completed(self):
        self.status = "COMPLETED"
        self.save(update_fields=["status", "updated_at"])

    def mark_cancelled(self, reason=""):
        self.status = "CANCELLED"
        if reason:
            self.order_notes = f"{self.order_notes}\nCancellation reason: {reason}".strip()
        self.save(update_fields=["status", "order_notes", "updated_at"])

    def get_kot_ticket(self):
        """
        Formats structured 80mm thermal Kitchen Order Ticket (KOT).
        """
        lines = [
            "================================================",
            "             HOAGY HOUSE CHICAGO",
            "         7116 S Yates Blvd, Chicago, IL",
            "             Tel: (773) 555-0100",
            "================================================",
            f"ORDER:   {self.order_number}",
            f"DATE:    {self.created_at.strftime('%b %d, %Y - %I:%M %p')}",
            f"TYPE:    ** {self.fulfillment_type} **",
            "------------------------------------------------",
            f"CUSTOMER: {self.customer_name}",
            f"PHONE:    {self.customer_phone}",
        ]
        if self.fulfillment_type == "DELIVERY":
            lines.append(f"ADDRESS:  {self.delivery_address}")
            lines.append(f"DISTANCE: {self.delivery_distance_miles} miles")
        if self.order_notes:
            lines.append(f"NOTES:    {self.order_notes}")

        lines.extend([
            "================================================",
            "QTY   ITEM / MODIFIERS                    PRICE",
            "------------------------------------------------",
        ])

        for item in self.items.all():
            reward_tag = " [FREE REWARD]" if item.is_loyalty_reward else ""
            lines.append(f"{item.quantity:>2}x   {(item.item_name + reward_tag):<32} ${item.line_total_cents / 100:>6.2f}")
            if item.modifiers_summary:
                for mod in item.modifiers_summary.split(", "):
                    lines.append(f"      - {mod}")

        lines.extend([
            "------------------------------------------------",
            f"SUBTOTAL:                                ${self.subtotal:>6.2f}",
        ])
        if self.discount_cents > 0:
            code_tag = f" ({self.coupon_code_snapshot})" if self.coupon_code_snapshot else ""
            lines.append(f"DISCOUNT{code_tag}:                        -${self.discount:>6.2f}")
        lines.extend([
            f"TAX (10.25% Chicago):                    ${self.tax:>6.2f}",
            f"DELIVERY FEE:                            ${self.delivery_fee:>6.2f}",
            "------------------------------------------------",
            f"TOTAL:                                   ${self.total:>6.2f}",
            f"PAYMENT: {self.payment_status} ({self.status})",
            "================================================",
            "            ** 100% PORK FREE **",
            "================================================",
        ])
        return "\n".join(lines)


class ApplicationOrderItem(models.Model):
    order = models.ForeignKey(ApplicationOrder, related_name="items", on_delete=models.CASCADE)
    product = models.ForeignKey(Product, null=True, on_delete=models.SET_NULL)
    item_name = models.CharField(max_length=255)
    variant_id_snapshot = models.PositiveIntegerField(null=True, blank=True)
    variant_name_snapshot = models.CharField(max_length=128, blank=True)
    base_price_cents_snapshot = models.PositiveIntegerField(default=0)
    unit_price_cents = models.PositiveIntegerField(default=0)
    quantity = models.PositiveIntegerField(default=1)
    modifiers_summary = models.TextField(blank=True)
    line_total_cents = models.PositiveIntegerField(default=0)
    product_img = models.CharField(max_length=500, blank=True)
    is_loyalty_reward = models.BooleanField(default=False)
    loyalty_reward = models.ForeignKey(
        "loyalty.LoyaltyReward",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
    )
    points_redeemed = models.PositiveIntegerField(default=0)

    def __str__(self):
        var = f" ({self.variant_name_snapshot})" if self.variant_name_snapshot else ""
        rew = " [FREE REWARD]" if self.is_loyalty_reward else ""
        return f"{self.quantity}x {self.item_name}{var}{rew} (${self.line_total_cents / 100:.2f})"


class ApplicationOrderItemModifier(models.Model):
    """
    Immutable price & label snapshot of each selected modifier on a historical order item.
    Guarantees order totals and receipts never mutate when menu prices change later.
    """
    order_item = models.ForeignKey(
        ApplicationOrderItem,
        related_name="modifier_snapshots",
        on_delete=models.CASCADE
    )
    modifier_option = models.ForeignKey(
        "catalog.ModifierOption",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
    )
    group_name_snapshot = models.CharField(max_length=128)
    option_name_snapshot = models.CharField(max_length=128)
    price_cents_snapshot = models.PositiveIntegerField(default=0)

    def __str__(self):
        if self.price_cents_snapshot > 0:
            return f"{self.group_name_snapshot}: {self.option_name_snapshot} (+${self.price_cents_snapshot / 100:.2f})"
        return f"{self.group_name_snapshot}: {self.option_name_snapshot}"


class PickupOrderProxy(ApplicationOrder):
    class Meta:
        proxy = True
        verbose_name = "Pickup Order"
        verbose_name_plural = "Pickup Orders Queue"


class DeliveryOrderProxy(ApplicationOrder):
    class Meta:
        proxy = True
        verbose_name = "Delivery Order"
        verbose_name_plural = "Delivery Orders Queue"
