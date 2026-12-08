from django import forms
from django.contrib import admin
from django.utils.html import format_html
from config.admin_mixins import PaginatedAdminMixin
from cart.models import Coupon


class CouponAdminForm(forms.ModelForm):
    min_order_dollars = forms.DecimalField(
        label="Minimum spend ($)",
        required=False,
        min_value=0,
        decimal_places=2,
        help_text="Enter minimum order amount in dollars (e.g. 20.00 for $20.00). Leave 0 for no minimum.",
    )

    class Meta:
        model = Coupon
        fields = (
            "code",
            "discount_type",
            "discount_value",
            "min_order_dollars",
            "valid_from",
            "valid_until",
            "usage_limit",
            "is_active",
        )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk:
            self.fields["min_order_dollars"].initial = round(self.instance.min_order_subtotal_cents / 100.0, 2)
        else:
            self.fields["min_order_dollars"].initial = 0

    def save(self, commit=True):
        instance = super().save(commit=False)
        dollars = self.cleaned_data.get("min_order_dollars") or 0
        instance.min_order_subtotal_cents = int(round(float(dollars) * 100))
        if commit:
            instance.save()
        return instance


@admin.register(Coupon)
class CouponAdmin(PaginatedAdminMixin, admin.ModelAdmin):
    form = CouponAdminForm
    list_display = (
        "code",
        "discount_type",
        "discount_badge",
        "min_subtotal_display",
        "usage_display",
        "is_active",
        "valid_from",
        "valid_until",
    )
    list_filter = ("discount_type", "is_active")
    search_fields = ("code",)
    list_editable = ("is_active",)

    def discount_badge(self, obj):
        val = float(obj.discount_value or 0)
        if obj.discount_type == "PERCENTAGE":
            label = f"{val:g}% OFF"
            return format_html("<span style='color: #d97706; font-weight: bold;'>{}</span>", label)
        label = f"${val:.2f} OFF"
        return format_html("<span style='color: #10b981; font-weight: bold;'>{}</span>", label)
    discount_badge.short_description = "Discount"

    def min_subtotal_display(self, obj):
        if obj.min_order_subtotal_cents > 0:
            return f"${obj.min_order_subtotal_cents / 100:.2f}"
        return "None"
    min_subtotal_display.short_description = "Min Spend"

    def usage_display(self, obj):
        limit = obj.usage_limit if obj.usage_limit is not None else "∞"
        return f"{obj.times_used} / {limit}"
    usage_display.short_description = "Usage"
