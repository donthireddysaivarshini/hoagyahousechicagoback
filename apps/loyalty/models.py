from django.db import models
from django.conf import settings
from django.core.exceptions import ValidationError
from catalog.validators import validate_image_file


class LoyaltySettings(models.Model):
    """
    Singleton dynamic configuration for Hoagy House Rewards.
    Every earning rate, eligible-spend basis, rounding policy, redemption cap,
    and promotional copy is configurable without code changes.
    """
    SPEND_BASIS_CHOICES = (
        ("SUBTOTAL_AFTER_DISCOUNT", "Subtotal after coupon discounts (Excl. tax, delivery & tips)"),
        ("SUBTOTAL_BEFORE_DISCOUNT", "Subtotal before discounts (Excl. tax, delivery & tips)"),
        ("GRAND_TOTAL", "Grand total charged (Incl. tax & fees)"),
    )
    ROUNDING_CHOICES = (
        ("ROUND", "Nearest whole number (e.g. 99.5 -> 100)"),
        ("FLOOR", "Round down / Floor (e.g. 99.9 -> 99)"),
        ("CEIL", "Round up / Ceil (e.g. 99.1 -> 100)"),
    )

    is_enabled = models.BooleanField(default=True, help_text="Master switch to enable or pause the loyalty programme")
    program_name = models.CharField(max_length=128, default="Hoagy House Rewards")
    points_per_dollar = models.PositiveIntegerField(
        default=10,
        help_text="Points earned per $1.00 spent (e.g. 10 -> $10 spend = 100 points)",
    )
    minimum_purchase_cents = models.PositiveIntegerField(
        default=0,
        help_text="Minimum eligible purchase in cents required to earn points (0 = no minimum)",
    )
    eligible_spend_basis = models.CharField(
        max_length=32,
        choices=SPEND_BASIS_CHOICES,
        default="SUBTOTAL_AFTER_DISCOUNT",
    )
    rounding_policy = models.CharField(
        max_length=16,
        choices=ROUNDING_CHOICES,
        default="ROUND",
    )
    free_reward_includes_paid_modifiers = models.BooleanField(
        default=False,
        help_text="If unchecked (recommended), base item/variant is free while paid extras charge normally",
    )
    max_rewards_per_order = models.PositiveSmallIntegerField(
        default=1,
        help_text="Maximum number of rewards a customer can redeem in a single order",
    )
    allow_same_reward_repeat = models.BooleanField(
        default=False,
        help_text="Allow redeeming the same reward more than once per order when max rewards > 1",
    )
    require_paid_item_for_redemption = models.BooleanField(
        default=False,
        help_text="If unchecked, Pickup orders with only a $0 reward can complete without Clover payment",
    )
    earn_points_on_reward_orders = models.BooleanField(
        default=True,
        help_text="Customers still earn points on paid items purchased alongside a redeemed reward",
    )

    # Dynamic Storefront Promotional Copy
    hero_headline = models.CharField(
        max_length=160,
        default="EARN REWARDS WITH EVERY BITE!",
    )
    hero_subheadline = models.CharField(
        max_length=320,
        blank=True,
        default="",
        help_text="Optional custom subtitle (leave blank to auto-generate from current points rate & reward)",
    )
    program_description = models.TextField(
        blank=True,
        default="Every order brings you closer to Chicago’s South Side favorites. Sign in to earn points automatically and unlock free rewards.",
    )
    hero_cta_label = models.CharField(max_length=64, default="Start Earning Rewards")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Loyalty Settings"
        verbose_name_plural = "Loyalty Settings"

    def __str__(self):
        state = "Active" if self.is_enabled else "Paused"
        return f"{self.program_name} ({self.points_per_dollar} pts/$1 · {state})"

    @classmethod
    def get_active_config(cls) -> "LoyaltySettings":
        obj = cls.objects.first()
        if obj is None:
            obj = cls.objects.create()
        return obj


class LoyaltyReward(models.Model):
    """
    Dynamic reward linked directly to an existing Product (and optional ProductVariant)
    so catalog inventory, imagery, and modifiers stay single-source-of-truth.
    """
    name = models.CharField(
        max_length=140,
        help_text="Display name shown to customers, e.g. 'Free 6-Inch Sandwich'",
    )
    reward_description = models.TextField(
        blank=True,
        help_text="Customer-facing description (e.g. 'Redeem 1,000 points for any qualifying 6-inch classic.')",
    )
    product = models.ForeignKey(
        "catalog.Product",
        related_name="loyalty_rewards",
        on_delete=models.CASCADE,
        help_text="Existing menu product awarded when redeemed",
    )
    variant = models.ForeignKey(
        "catalog.ProductVariant",
        null=True,
        blank=True,
        related_name="loyalty_rewards",
        on_delete=models.SET_NULL,
        help_text="Optional specific size/variant (e.g. 6 Inch or Regular)",
    )
    points_required = models.PositiveIntegerField(
        default=1000,
        help_text="Points deducted when redeeming this reward (e.g. 1000)",
    )
    custom_image = models.ImageField(
        upload_to="loyalty/",
        null=True,
        blank=True,
        validators=[validate_image_file],
        help_text="Optional custom photo; leave blank to automatically pull from the selected product",
    )
    is_active = models.BooleanField(default=True, db_index=True)
    is_primary_featured = models.BooleanField(
        default=False,
        help_text="Highlight as the primary reward on Homepage and progress bars",
    )
    display_order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-is_primary_featured", "display_order", "points_required", "id"]
        verbose_name = "Loyalty Reward"
        verbose_name_plural = "Loyalty Rewards"

    def clean(self):
        if self.points_required <= 0:
            raise ValidationError({"points_required": "Points required must be greater than zero."})
        if self.variant_id and self.product_id and self.variant.product_id != self.product_id:
            raise ValidationError({"variant": "Selected variant must belong to the chosen product."})

    def save(self, *args, **kwargs):
        if self.is_primary_featured:
            LoyaltyReward.objects.filter(is_primary_featured=True).exclude(pk=self.pk).update(is_primary_featured=False)
        super().save(*args, **kwargs)

    @property
    def is_redeemable_now(self) -> bool:
        if not self.is_active or not self.product_id or not self.product.is_in_stock:
            return False
        if self.variant_id and not self.variant.is_available:
            return False
        return True

    def __str__(self):
        var_label = f" ({self.variant.name})" if self.variant_id and self.variant else ""
        status = "" if self.is_active else " [INACTIVE]"
        return f"{self.name} — {self.product.name}{var_label} ({self.points_required} pts){status}"


class CustomerLoyaltyAccount(models.Model):
    """
    Transactional wallet summary per authenticated CustomUser.
    Locked via select_for_update() whenever points are posted or redeemed.
    """
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        related_name="loyalty_account",
        on_delete=models.CASCADE,
    )
    current_balance = models.PositiveIntegerField(default=0)
    lifetime_earned = models.PositiveIntegerField(default=0)
    lifetime_redeemed = models.PositiveIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-current_balance", "user__email"]
        verbose_name = "Customer Loyalty Account"
        verbose_name_plural = "Customer Loyalty Accounts"

    def __str__(self):
        return f"{self.user.email} ({self.current_balance} pts)"


class LoyaltyTransaction(models.Model):
    """
    Immutable double-entry ledger recording every point earn, redemption, reversal, refund, and adjustment.
    """
    TRANSACTION_TYPES = (
        ("EARNED", "Earned from Order"),
        ("REDEEMED", "Redeemed Reward"),
        ("EARN_REVERSAL", "Earned Reversed (Cancel / Refund)"),
        ("REDEMPTION_REFUND", "Redeemed Points Restored"),
        ("ADMIN_ADJUSTMENT", "Manual Admin Adjustment"),
        ("EXPIRED", "Expired Points"),
    )

    account = models.ForeignKey(
        CustomerLoyaltyAccount,
        related_name="transactions",
        on_delete=models.CASCADE,
    )
    order = models.ForeignKey(
        "orders.ApplicationOrder",
        null=True,
        blank=True,
        related_name="loyalty_transactions",
        on_delete=models.SET_NULL,
    )
    reward = models.ForeignKey(
        LoyaltyReward,
        null=True,
        blank=True,
        related_name="loyalty_transactions",
        on_delete=models.SET_NULL,
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        related_name="loyalty_admin_adjustments",
        on_delete=models.SET_NULL,
    )
    transaction_type = models.CharField(max_length=24, choices=TRANSACTION_TYPES, db_index=True)
    points_delta = models.IntegerField(help_text="Positive for credits, negative for debits")
    balance_after = models.PositiveIntegerField(help_text="Account balance immediately after this entry")
    eligible_spend_cents = models.PositiveIntegerField(default=0)
    description = models.CharField(max_length=255)
    reason = models.CharField(max_length=255, blank=True, help_text="Audit note (mandatory for manual adjustments)")
    idempotency_key = models.CharField(
        max_length=128,
        unique=True,
        null=True,
        blank=True,
        db_index=True,
    )
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        verbose_name = "Loyalty Transaction"
        verbose_name_plural = "Loyalty Transactions"

    def __str__(self):
        sign = "+" if self.points_delta >= 0 else ""
        return f"{self.account.user.email} | {self.transaction_type} {sign}{self.points_delta} pts (Bal: {self.balance_after})"
