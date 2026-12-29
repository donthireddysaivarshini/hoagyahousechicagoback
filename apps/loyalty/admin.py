from django import forms
from django.contrib import admin, messages
from django.utils.html import format_html
from config.admin_mixins import PaginatedAdminMixin
from loyalty.models import (
    CustomerLoyaltyAccount,
    LoyaltyReward,
    LoyaltySettings,
    LoyaltyTransaction,
)
from loyalty.services import LoyaltyError, LoyaltyService


@admin.register(LoyaltySettings)
class LoyaltySettingsAdmin(admin.ModelAdmin):
    list_display = (
        "program_name",
        "is_enabled",
        "points_per_dollar",
        "eligible_spend_basis",
        "rounding_policy",
        "max_rewards_per_order",
        "updated_at",
    )
    fieldsets = (
        ("Programme Status & Calculation Rules", {
            "fields": (
                "is_enabled",
                "program_name",
                "points_per_dollar",
                "minimum_purchase_cents",
                "eligible_spend_basis",
                "rounding_policy",
            )
        }),
        ("Reward Redemption & Zero-Dollar Rules", {
            "fields": (
                "max_rewards_per_order",
                "allow_same_reward_repeat",
                "free_reward_includes_paid_modifiers",
                "require_paid_item_for_redemption",
                "earn_points_on_reward_orders",
            )
        }),
        ("Storefront Promotional Copy", {
            "fields": (
                "hero_headline",
                "hero_subheadline",
                "program_description",
                "hero_cta_label",
            )
        }),
    )

    def has_add_permission(self, request):
        return LoyaltySettings.objects.count() == 0

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(LoyaltyReward)
class LoyaltyRewardAdmin(PaginatedAdminMixin, admin.ModelAdmin):
    per_page_session_key = "loyalty_reward_admin_per_page"
    list_display = (
        "reward_preview",
        "name",
        "product",
        "variant",
        "points_required",
        "is_primary_featured",
        "display_order",
        "is_active",
    )
    list_display_links = ("reward_preview", "name")
    list_editable = ("points_required", "is_primary_featured", "display_order", "is_active")
    list_filter = ("is_active", "is_primary_featured")
    search_fields = ("name", "reward_description", "product__name")
    readonly_fields = ("reward_preview",)

    def reward_preview(self, obj):
        if obj and obj.custom_image:
            return format_html(
                '<img src="{}" style="width:52px;height:52px;object-fit:cover;border-radius:6px;" />',
                obj.custom_image.url,
            )
        if obj and obj.product_id and obj.product:
            if obj.product.image:
                return format_html(
                    '<img src="{}" style="width:52px;height:52px;object-fit:cover;border-radius:6px;" />',
                    obj.product.image.url,
                )
            if obj.product.img:
                return format_html('<span style="color:#a8a29e;font-size:11px;">{}</span>', obj.product.img)
        return "—"
    reward_preview.short_description = "Photo"


class LoyaltyTransactionInline(admin.TabularInline):
    model = LoyaltyTransaction
    extra = 0
    can_delete = False
    fields = (
        "created_at",
        "transaction_type",
        "points_delta",
        "balance_after",
        "order",
        "reward",
        "description",
        "reason",
        "created_by",
    )
    readonly_fields = fields

    def has_add_permission(self, request, obj=None):
        return False


class CustomerLoyaltyAccountAdminForm(forms.ModelForm):
    manual_points_delta = forms.IntegerField(
        required=False,
        label="Manual Points Adjustment (+/-)",
        help_text="Enter positive (e.g. 250) to grant bonus points or negative (e.g. -100) to deduct points.",
    )
    manual_adjustment_reason = forms.CharField(
        required=False,
        max_length=255,
        label="Mandatory Adjustment Reason",
        help_text="Required whenever applying a manual points adjustment above.",
    )

    class Meta:
        model = CustomerLoyaltyAccount
        fields = ("user",)

    def clean(self):
        cleaned = super().clean()
        delta = cleaned.get("manual_points_delta")
        reason = (cleaned.get("manual_adjustment_reason") or "").strip()
        if delta is not None and delta != 0:
            if not reason:
                self.add_error("manual_adjustment_reason", "A reason is mandatory for manual point adjustments.")
            instance = self.instance
            if instance and instance.pk and instance.current_balance + delta < 0:
                self.add_error(
                    "manual_points_delta",
                    f"Cannot deduct {abs(delta)} points: customer only has {instance.current_balance} points.",
                )
        return cleaned


@admin.register(CustomerLoyaltyAccount)
class CustomerLoyaltyAccountAdmin(PaginatedAdminMixin, admin.ModelAdmin):
    form = CustomerLoyaltyAccountAdminForm
    change_list_template = "admin/loyalty/customerloyaltyaccount/change_list.html"
    per_page_session_key = "loyalty_account_admin_per_page"
    list_display = (
        "customer_email",
        "customer_name",
        "current_balance",
        "lifetime_earned",
        "lifetime_redeemed",
        "updated_at",
    )
    search_fields = ("user__email", "user__full_name", "user__phone_number")
    readonly_fields = ("user", "current_balance", "lifetime_earned", "lifetime_redeemed", "updated_at")
    inlines = [LoyaltyTransactionInline]

    fieldsets = (
        ("Customer Wallet Summary", {
            "fields": ("user", "current_balance", "lifetime_earned", "lifetime_redeemed", "updated_at")
        }),
        ("Manual Points Adjustment (Audited Ledger Entry)", {
            "fields": ("manual_points_delta", "manual_adjustment_reason")
        }),
    )

    def customer_email(self, obj):
        return obj.user.email
    customer_email.short_description = "Customer Email"

    def customer_name(self, obj):
        return obj.user.full_name or "—"
    customer_name.short_description = "Full Name"

    def changelist_view(self, request, extra_context=None):
        extra_context = extra_context or {}
        extra_context["loyalty_analytics"] = LoyaltyService.get_analytics_summary()
        return super().changelist_view(request, extra_context=extra_context)

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        delta = form.cleaned_data.get("manual_points_delta")
        reason = form.cleaned_data.get("manual_adjustment_reason") or ""
        if delta:
            try:
                LoyaltyService.adjust_points_by_admin(
                    user=obj.user,
                    points_delta=delta,
                    reason=reason,
                    admin_user=request.user,
                )
                self.message_user(
                    request,
                    f"Applied manual adjustment ({'+' if delta > 0 else ''}{delta} pts) to {obj.user.email}.",
                    level=messages.SUCCESS,
                )
            except LoyaltyError as exc:
                self.message_user(request, str(exc), level=messages.ERROR)


@admin.register(LoyaltyTransaction)
class LoyaltyTransactionAdmin(PaginatedAdminMixin, admin.ModelAdmin):
    per_page_session_key = "loyalty_tx_admin_per_page"
    list_display = (
        "created_at",
        "customer_email",
        "transaction_type",
        "points_badge",
        "balance_after",
        "order",
        "reward",
        "description",
    )
    list_filter = ("transaction_type", "created_at")
    search_fields = ("account__user__email", "order__order_number", "description", "reason", "idempotency_key")
    readonly_fields = (
        "account",
        "order",
        "reward",
        "created_by",
        "transaction_type",
        "points_delta",
        "balance_after",
        "eligible_spend_cents",
        "description",
        "reason",
        "idempotency_key",
        "created_at",
    )

    def customer_email(self, obj):
        return obj.account.user.email
    customer_email.short_description = "Customer"

    def points_badge(self, obj):
        color = "#28a745" if obj.points_delta >= 0 else "#e07f00"
        sign = "+" if obj.points_delta >= 0 else ""
        return format_html(
            '<span style="color:{};font-weight:700;">{}{} pts</span>',
            color,
            sign,
            obj.points_delta,
        )
    points_badge.short_description = "Points"

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
