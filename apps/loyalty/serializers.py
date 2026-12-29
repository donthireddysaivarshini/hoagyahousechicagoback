from rest_framework import serializers
from catalog.serializers import ModifierGroupSerializer, ProductVariantSerializer, _build_media_url
from loyalty.models import (
    CustomerLoyaltyAccount,
    LoyaltyReward,
    LoyaltySettings,
    LoyaltyTransaction,
)


class LoyaltyRewardSerializer(serializers.ModelSerializer):
    productId = serializers.IntegerField(source="product_id", read_only=True)
    productSlug = serializers.CharField(source="product.slug", read_only=True)
    productName = serializers.CharField(source="product.name", read_only=True)
    variantId = serializers.IntegerField(source="variant_id", read_only=True)
    variantName = serializers.CharField(source="variant.name", read_only=True, default="")
    pointsRequired = serializers.IntegerField(source="points_required", read_only=True)
    rewardDescription = serializers.CharField(source="reward_description", read_only=True)
    isActive = serializers.BooleanField(source="is_active", read_only=True)
    isPrimaryFeatured = serializers.BooleanField(source="is_primary_featured", read_only=True)
    isAvailable = serializers.BooleanField(source="is_redeemable_now", read_only=True)
    displayOrder = serializers.IntegerField(source="display_order", read_only=True)
    normalPriceCents = serializers.SerializerMethodField()
    normalPrice = serializers.SerializerMethodField()
    imageUrl = serializers.SerializerMethodField()
    modifierGroups = serializers.SerializerMethodField()

    class Meta:
        model = LoyaltyReward
        fields = [
            "id",
            "name",
            "rewardDescription",
            "productId",
            "productSlug",
            "productName",
            "variantId",
            "variantName",
            "pointsRequired",
            "imageUrl",
            "normalPriceCents",
            "normalPrice",
            "isActive",
            "isPrimaryFeatured",
            "isAvailable",
            "displayOrder",
            "modifierGroups",
        ]

    def get_normalPriceCents(self, obj):
        if obj.variant_id and obj.variant:
            return obj.variant.price_cents
        return obj.product.price_cents if obj.product_id and obj.product else 0

    def get_normalPrice(self, obj):
        cents = self.get_normalPriceCents(obj)
        return f"${cents / 100:.2f}"

    def get_imageUrl(self, obj):
        if obj.custom_image:
            return _build_media_url(self, obj.custom_image)
        if obj.product_id and obj.product:
            return _build_media_url(self, obj.product.image, obj.product.img)
        return ""

    def get_modifierGroups(self, obj):
        if not obj.product_id or not obj.product:
            return []
        product = obj.product
        settings_map = {s.modifier_group_id: s for s in product.modifier_settings.all()}
        groups = []
        ordered_settings = list(product.modifier_settings.select_related("modifier_group").all())
        if ordered_settings:
            groups = [s.modifier_group for s in ordered_settings]
        else:
            groups = list(product.modifier_groups.all())
        return ModifierGroupSerializer(
            groups,
            many=True,
            context={**self.context, "product_settings_map": settings_map},
        ).data


class LoyaltySettingsSerializer(serializers.ModelSerializer):
    isEnabled = serializers.BooleanField(source="is_enabled", read_only=True)
    programName = serializers.CharField(source="program_name", read_only=True)
    pointsPerDollar = serializers.IntegerField(source="points_per_dollar", read_only=True)
    minimumPurchaseCents = serializers.IntegerField(source="minimum_purchase_cents", read_only=True)
    minimumPurchase = serializers.SerializerMethodField()
    eligibleSpendBasis = serializers.CharField(source="eligible_spend_basis", read_only=True)
    roundingPolicy = serializers.CharField(source="rounding_policy", read_only=True)
    freeRewardIncludesPaidModifiers = serializers.BooleanField(
        source="free_reward_includes_paid_modifiers", read_only=True
    )
    maxRewardsPerOrder = serializers.IntegerField(source="max_rewards_per_order", read_only=True)
    allowSameRewardRepeat = serializers.BooleanField(source="allow_same_reward_repeat", read_only=True)
    requirePaidItemForRedemption = serializers.BooleanField(
        source="require_paid_item_for_redemption", read_only=True
    )
    earnPointsOnRewardOrders = serializers.BooleanField(
        source="earn_points_on_reward_orders", read_only=True
    )
    heroHeadline = serializers.CharField(source="hero_headline", read_only=True)
    heroSubheadline = serializers.SerializerMethodField()
    programDescription = serializers.CharField(source="program_description", read_only=True)
    heroCtaLabel = serializers.CharField(source="hero_cta_label", read_only=True)

    class Meta:
        model = LoyaltySettings
        fields = [
            "isEnabled",
            "programName",
            "pointsPerDollar",
            "minimumPurchaseCents",
            "minimumPurchase",
            "eligibleSpendBasis",
            "roundingPolicy",
            "freeRewardIncludesPaidModifiers",
            "maxRewardsPerOrder",
            "allowSameRewardRepeat",
            "requirePaidItemForRedemption",
            "earnPointsOnRewardOrders",
            "heroHeadline",
            "heroSubheadline",
            "programDescription",
            "heroCtaLabel",
        ]

    def get_minimumPurchase(self, obj):
        return round((obj.minimum_purchase_cents or 0) / 100.0, 2)

    def get_heroSubheadline(self, obj):
        primary_reward = self.context.get("primary_reward")
        pts_req = primary_reward.points_required if primary_reward else 1000
        reward_name = primary_reward.name if primary_reward else "6-inch sandwich"
        if obj.hero_subheadline:
            try:
                return obj.hero_subheadline.format(
                    points_per_dollar=obj.points_per_dollar,
                    points_required=f"{pts_req:,}",
                    reward_name=reward_name,
                )
            except Exception:
                return obj.hero_subheadline
        return (
            f"Earn {obj.points_per_dollar} points for every $1 you spend. "
            f"Collect {pts_req:,} points and enjoy a FREE {reward_name.replace('Free ', '').replace('FREE ', '')}!"
        )


class LoyaltyTransactionSerializer(serializers.ModelSerializer):
    transactionType = serializers.CharField(source="transaction_type", read_only=True)
    transactionLabel = serializers.CharField(source="get_transaction_type_display", read_only=True)
    pointsDelta = serializers.IntegerField(source="points_delta", read_only=True)
    balanceAfter = serializers.IntegerField(source="balance_after", read_only=True)
    eligibleSpendCents = serializers.IntegerField(source="eligible_spend_cents", read_only=True)
    orderNumber = serializers.CharField(source="order.order_number", read_only=True, default="")
    rewardName = serializers.CharField(source="reward.name", read_only=True, default="")
    createdAt = serializers.SerializerMethodField()

    class Meta:
        model = LoyaltyTransaction
        fields = [
            "id",
            "transactionType",
            "transactionLabel",
            "pointsDelta",
            "balanceAfter",
            "eligibleSpendCents",
            "orderNumber",
            "rewardName",
            "description",
            "reason",
            "createdAt",
        ]

    def get_createdAt(self, obj):
        return obj.created_at.strftime("%b %d, %Y, %I:%M %p")


class CustomerLoyaltyAccountSerializer(serializers.ModelSerializer):
    currentBalance = serializers.IntegerField(source="current_balance", read_only=True)
    lifetimeEarned = serializers.IntegerField(source="lifetime_earned", read_only=True)
    lifetimeRedeemed = serializers.IntegerField(source="lifetime_redeemed", read_only=True)

    class Meta:
        model = CustomerLoyaltyAccount
        fields = [
            "currentBalance",
            "lifetimeEarned",
            "lifetimeRedeemed",
        ]
