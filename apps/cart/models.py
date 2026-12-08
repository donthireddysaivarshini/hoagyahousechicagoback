from django.db import models
from django.conf import settings
from django.utils import timezone
from catalog.models import Product, ProductVariant, ModifierOption


class Coupon(models.Model):
    """
    Promotional discounts and coupon codes.
    """
    DISCOUNT_TYPE_CHOICES = (
        ("PERCENTAGE", "Percentage Discount (%)"),
        ("FIXED_AMOUNT", "Fixed Amount Discount ($)"),
    )

    code = models.CharField(max_length=32, unique=True, db_index=True, help_text="e.g. WELCOME10, HOAGY5")
    discount_type = models.CharField(max_length=16, choices=DISCOUNT_TYPE_CHOICES, default="PERCENTAGE")
    discount_value = models.DecimalField(max_digits=6, decimal_places=2, help_text="Percentage (e.g. 10.00 for 10%) or dollar amount (e.g. 5.00 for $5.00)")
    min_order_subtotal_cents = models.PositiveIntegerField(default=0, help_text="Minimum cart subtotal in cents to qualify")
    valid_from = models.DateTimeField(default=timezone.now)
    valid_until = models.DateTimeField(null=True, blank=True, help_text="Leave blank for no expiration")
    usage_limit = models.PositiveIntegerField(null=True, blank=True, help_text="Total maximum redemptions (leave blank for unlimited)")
    times_used = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        val = float(self.discount_value or 0)
        val_str = f"{val:g}%" if self.discount_type == "PERCENTAGE" else f"${val:.2f}"
        return f"{self.code} ({val_str} off)"

    def clean(self):
        self.code = self.code.upper().strip()

    def save(self, *args, **kwargs):
        self.code = self.code.upper().strip()
        super().save(*args, **kwargs)

    def validate_for_subtotal(self, subtotal_cents: int) -> tuple[bool, str]:
        """
        Validates if coupon can be applied to given subtotal amount.
        Returns: (is_valid: bool, message: str)
        """
        if not self.is_active:
            return False, f"Coupon '{self.code}' is no longer active."

        now = timezone.now()
        if self.valid_from and now < self.valid_from:
            return False, f"Coupon '{self.code}' is not valid yet."

        if self.valid_until and now > self.valid_until:
            return False, f"Coupon '{self.code}' has expired."

        if self.usage_limit is not None and self.times_used >= self.usage_limit:
            return False, f"Coupon '{self.code}' has reached its maximum usage limit."

        if subtotal_cents < self.min_order_subtotal_cents:
            min_dollars = self.min_order_subtotal_cents / 100.0
            return False, f"Coupon '{self.code}' requires a minimum order subtotal of ${min_dollars:.2f}."

        return True, f"Coupon '{self.code}' applied successfully!"

    def calculate_discount_cents(self, subtotal_cents: int) -> int:
        """
        Calculates discount amount in integer cents.
        """
        if subtotal_cents <= 0:
            return 0

        if self.discount_type == "PERCENTAGE":
            discount = int(round(subtotal_cents * (float(self.discount_value) / 100.0)))
            return min(subtotal_cents, discount)
        else:
            discount = int(round(float(self.discount_value) * 100))
            return min(subtotal_cents, discount)


class Cart(models.Model):
    session_key = models.CharField(max_length=64, db_index=True, blank=True, null=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Cart #{self.id} ({self.items.count()} items)"

    @property
    def subtotal_cents(self):
        return sum(item.line_total_cents for item in self.items.all())

    @property
    def subtotal(self):
        return round(self.subtotal_cents / 100.0, 2)


class CartItem(models.Model):
    cart = models.ForeignKey(Cart, related_name="items", on_delete=models.CASCADE)
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    variant = models.ForeignKey(ProductVariant, null=True, blank=True, on_delete=models.SET_NULL)
    quantity = models.PositiveIntegerField(default=1)
    selected_modifiers = models.ManyToManyField(ModifierOption, blank=True)
    added_at = models.DateTimeField(auto_now_add=True)

    @property
    def base_price_cents(self):
        return self.variant.price_cents if self.variant else self.product.price_cents

    @property
    def unit_price_cents(self):
        mod_cost = sum(m.price_cents for m in self.selected_modifiers.all())
        return self.base_price_cents + mod_cost

    @property
    def line_total_cents(self):
        return self.unit_price_cents * self.quantity

    @property
    def unit_price(self):
        return round(self.unit_price_cents / 100.0, 2)

    @property
    def line_total(self):
        return round(self.line_total_cents / 100.0, 2)
