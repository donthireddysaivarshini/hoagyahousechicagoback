from rest_framework import serializers
from orders.models import (
    ApplicationOrder,
    ApplicationOrderItem,
    ApplicationOrderItemModifier,
)


class OrderItemModifierSerializer(serializers.ModelSerializer):
    groupName = serializers.CharField(source="group_name_snapshot", read_only=True)
    optionName = serializers.CharField(source="option_name_snapshot", read_only=True)
    priceCents = serializers.IntegerField(source="price_cents_snapshot", read_only=True)

    class Meta:
        model = ApplicationOrderItemModifier
        fields = ["id", "groupName", "optionName", "priceCents"]


class OrderItemSerializer(serializers.ModelSerializer):
    productId = serializers.IntegerField(source="product_id", read_only=True)
    name = serializers.CharField(source="item_name", read_only=True)
    variantId = serializers.IntegerField(source="variant_id_snapshot", read_only=True)
    variantName = serializers.CharField(source="variant_name_snapshot", read_only=True)
    basePriceCents = serializers.IntegerField(source="base_price_cents_snapshot", read_only=True)
    price = serializers.SerializerMethodField()
    numericPrice = serializers.SerializerMethodField()
    unitPrice = serializers.SerializerMethodField()
    img = serializers.SerializerMethodField()
    selectedOptions = serializers.SerializerMethodField()
    modifierIds = serializers.SerializerMethodField()
    modifierSnapshots = OrderItemModifierSerializer(source="modifier_snapshots", many=True, read_only=True)
    isLoyaltyReward = serializers.BooleanField(source="is_loyalty_reward", read_only=True)
    loyaltyRewardId = serializers.IntegerField(source="loyalty_reward_id", read_only=True)
    pointsRedeemed = serializers.IntegerField(source="points_redeemed", read_only=True)
    unit_price = serializers.SerializerMethodField()
    line_total = serializers.SerializerMethodField()

    class Meta:
        model = ApplicationOrderItem
        fields = [
            "id",
            "productId",
            "name",
            "item_name",
            "variantId",
            "variantName",
            "basePriceCents",
            "price",
            "numericPrice",
            "unitPrice",
            "quantity",
            "img",
            "selectedOptions",
            "modifierIds",
            "modifierSnapshots",
            "modifiers_summary",
            "isLoyaltyReward",
            "loyaltyRewardId",
            "pointsRedeemed",
            "unit_price",
            "line_total",
        ]

    def get_price(self, obj):
        return f"${obj.line_total_cents / 100:.2f}"

    def get_numericPrice(self, obj):
        return round(obj.line_total_cents / 100.0, 2)

    def get_unitPrice(self, obj):
        return round(obj.unit_price_cents / 100.0, 2)

    def get_unit_price(self, obj):
        return f"${obj.unit_price_cents / 100:.2f}"

    def get_line_total(self, obj):
        return f"${obj.line_total_cents / 100:.2f}"

    def get_img(self, obj):
        if obj.product_img:
            return obj.product_img
        if obj.product:
            if getattr(obj.product, "image", None):
                try:
                    return obj.product.image.url
                except Exception:
                    pass
            if getattr(obj.product, "img", ""):
                return obj.product.img
        return ""

    def get_modifierIds(self, obj):
        return [
            snap.modifier_option_id
            for snap in obj.modifier_snapshots.all()
            if snap.modifier_option_id is not None
        ]

    def get_selectedOptions(self, obj):
        if obj.modifiers_summary:
            return [m.strip() for m in obj.modifiers_summary.split(",") if m.strip()]
        return []


class OrderDetailSerializer(serializers.ModelSerializer):
    orderId = serializers.CharField(source="order_number", read_only=True)
    timestamp = serializers.SerializerMethodField()
    customerName = serializers.CharField(source="customer_name", read_only=True)
    customerEmail = serializers.CharField(source="customer_email", read_only=True)
    customerPhone = serializers.CharField(source="customer_phone", read_only=True)
    fulfillmentType = serializers.CharField(source="fulfillment_type", read_only=True)
    deliveryAddress = serializers.CharField(source="delivery_address", read_only=True)
    orderNotes = serializers.CharField(source="order_notes", read_only=True)
    statusLabel = serializers.CharField(source="status_label", read_only=True)
    couponCode = serializers.CharField(source="coupon_code_snapshot", read_only=True)
    paymentSummary = serializers.SerializerMethodField()
    items = OrderItemSerializer(many=True, read_only=True)
    subtotal = serializers.FloatField(read_only=True)
    tax = serializers.FloatField(read_only=True)
    deliveryFee = serializers.FloatField(source="delivery_fee", read_only=True)
    discount = serializers.FloatField(read_only=True)
    total = serializers.FloatField(read_only=True)
    pointsEarned = serializers.IntegerField(source="points_earned", read_only=True)
    pointsRedeemed = serializers.IntegerField(source="points_redeemed", read_only=True)
    kot_text = serializers.SerializerMethodField()

    class Meta:
        model = ApplicationOrder
        fields = [
            "id",
            "orderId",
            "order_number",
            "timestamp",
            "created_at",
            "customerName",
            "customer_name",
            "customerEmail",
            "customer_email",
            "customerPhone",
            "customer_phone",
            "fulfillmentType",
            "fulfillment_type",
            "deliveryAddress",
            "delivery_address",
            "delivery_distance_miles",
            "orderNotes",
            "order_notes",
            "status",
            "statusLabel",
            "payment_status",
            "couponCode",
            "paymentSummary",
            "subtotal",
            "subtotal_cents",
            "tax",
            "tax_cents",
            "deliveryFee",
            "delivery_fee_cents",
            "discount",
            "discount_cents",
            "total",
            "total_cents",
            "pointsEarned",
            "pointsRedeemed",
            "items",
            "kot_text",
        ]

    def get_timestamp(self, obj):
        return obj.created_at.strftime("%b %d, %Y, %I:%M %p")

    def get_paymentSummary(self, obj):
        attempt = obj.payments.order_by("-created_at").first()
        if not attempt:
            return None
        return {
            "chargeId": attempt.clover_charge_id or "",
            "status": attempt.status,
            "cardBrand": attempt.card_brand,
            "cardLast4": attempt.card_last4,
            "amountCents": attempt.amount_cents,
        }

    def get_kot_text(self, obj):
        return obj.get_kot_ticket()
