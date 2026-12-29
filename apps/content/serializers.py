from django.utils import timezone
from rest_framework import serializers
from content.models import (
    SiteSettings,
    HomepageHero,
    HomepageAbout,
    HomepageCategoryCard,
    AnnouncementBanner,
    DealCategory,
    DealItem,
)
from catalog.serializers import _build_media_url


class SiteSettingsSerializer(serializers.ModelSerializer):
    taxRate = serializers.SerializerMethodField()
    taxRatePercent = serializers.FloatField(source="tax_rate_percent", read_only=True)
    deliveryFee = serializers.SerializerMethodField()
    deliveryRadiusMiles = serializers.FloatField(source="local_delivery_radius_miles", read_only=True)
    minDeliverySubtotal = serializers.SerializerMethodField()
    loginBannerImageUrl = serializers.SerializerMethodField()

    class Meta:
        model = SiteSettings
        fields = [
            "brand_name",
            "tagline",
            "phone_display",
            "phone_href",
            "email",
            "address_line",
            "mon_thu_hours",
            "fri_sat_hours",
            "sunday_hours",
            "doordash_url",
            "ubereats_url",
            "taxRate",
            "taxRatePercent",
            "deliveryFee",
            "deliveryRadiusMiles",
            "minDeliverySubtotal",
            "loginBannerImageUrl",
        ]

    def get_taxRate(self, obj):
        return round(float(obj.tax_rate_percent or 0) / 100.0, 6)

    def get_deliveryFee(self, obj):
        return round((obj.local_delivery_fee_cents or 0) / 100.0, 2)

    def get_minDeliverySubtotal(self, obj):
        return round((obj.min_delivery_subtotal_cents or 0) / 100.0, 2)

    def get_loginBannerImageUrl(self, obj):
        return _build_media_url(
            self,
            obj.login_banner_image,
            obj.legacy_login_banner_image or "images/hoagy_house_storefront.webp",
        )


class HomepageHeroSerializer(serializers.ModelSerializer):
    heroImageUrl = serializers.SerializerMethodField()

    class Meta:
        model = HomepageHero
        fields = [
            "badge_text",
            "heading_lead",
            "heading_accent",
            "subtext",
            "heroImageUrl",
            "primary_cta_label",
            "secondary_cta_label",
            "trust_pills",
        ]

    def get_heroImageUrl(self, obj):
        return _build_media_url(self, obj.hero_image, obj.legacy_hero_image)


class HomepageAboutSerializer(serializers.ModelSerializer):
    aboutImageUrl = serializers.SerializerMethodField()

    class Meta:
        model = HomepageAbout
        fields = [
            "eyebrow",
            "heading",
            "description",
            "aboutImageUrl",
            "highlights",
            "closing_quote",
        ]

    def get_aboutImageUrl(self, obj):
        return _build_media_url(self, obj.about_image, obj.legacy_about_image)


class HomepageCategoryCardSerializer(serializers.ModelSerializer):
    id = serializers.CharField(source="target_category.slug", read_only=True)
    nameLine1 = serializers.CharField(source="title_line_1", read_only=True)
    nameLine2 = serializers.CharField(source="title_line_2", read_only=True)
    fullName = serializers.CharField(source="full_name", read_only=True)
    targetSubCategory = serializers.CharField(source="target_sub_category", read_only=True)
    img = serializers.SerializerMethodField()
    particles = serializers.JSONField(source="particles_json", read_only=True)
    displayOrder = serializers.IntegerField(source="display_order", read_only=True)

    class Meta:
        model = HomepageCategoryCard
        fields = [
            "id",
            "targetSubCategory",
            "nameLine1",
            "nameLine2",
            "fullName",
            "img",
            "particles",
            "displayOrder",
        ]

    def get_img(self, obj):
        return _build_media_url(self, obj.image, obj.legacy_image)


class AnnouncementBannerSerializer(serializers.ModelSerializer):
    imageUrl = serializers.SerializerMethodField()

    class Meta:
        model = AnnouncementBanner
        fields = ["id", "title", "message", "imageUrl", "cta_label", "cta_link"]

    def get_imageUrl(self, obj):
        return _build_media_url(self, obj.image)


class DealItemSerializer(serializers.ModelSerializer):
    dealCategoryId = serializers.IntegerField(source="deal_category_id", read_only=True)
    dealCategorySlug = serializers.CharField(source="deal_category.slug", read_only=True)
    dealCategoryName = serializers.CharField(source="deal_category.name", read_only=True)
    dealType = serializers.CharField(source="deal_type", read_only=True)
    discountBadge = serializers.CharField(source="discount_badge", read_only=True)
    dealPriceCents = serializers.IntegerField(source="deal_price_cents", read_only=True)
    dealPrice = serializers.SerializerMethodField()
    originalPriceCents = serializers.IntegerField(source="original_price_cents", read_only=True)
    originalPrice = serializers.SerializerMethodField()
    promoCode = serializers.SerializerMethodField()
    couponDiscountType = serializers.SerializerMethodField()
    couponDiscountValue = serializers.SerializerMethodField()
    linkedProductId = serializers.IntegerField(source="linked_product_id", read_only=True)
    linkedProductSlug = serializers.CharField(source="linked_product.slug", read_only=True, default="")
    linkedProductName = serializers.CharField(source="linked_product.name", read_only=True, default="")
    targetCategorySlug = serializers.SerializerMethodField()
    targetCategoryName = serializers.SerializerMethodField()
    imageUrl = serializers.SerializerMethodField()
    termsText = serializers.CharField(source="terms_text", read_only=True)
    isFeatured = serializers.BooleanField(source="is_featured", read_only=True)
    sortOrder = serializers.IntegerField(source="sort_order", read_only=True)

    class Meta:
        model = DealItem
        fields = [
            "id",
            "dealCategoryId",
            "dealCategorySlug",
            "dealCategoryName",
            "title",
            "subtitle",
            "description",
            "dealType",
            "discountBadge",
            "dealPriceCents",
            "dealPrice",
            "originalPriceCents",
            "originalPrice",
            "promoCode",
            "couponDiscountType",
            "couponDiscountValue",
            "linkedProductId",
            "linkedProductSlug",
            "linkedProductName",
            "targetCategorySlug",
            "targetCategoryName",
            "imageUrl",
            "termsText",
            "isFeatured",
            "sortOrder",
        ]

    def get_dealPrice(self, obj):
        return f"${obj.deal_price_cents / 100:.2f}" if obj.deal_price_cents is not None else ""

    def get_originalPrice(self, obj):
        return f"${obj.original_price_cents / 100:.2f}" if obj.original_price_cents is not None else ""

    def get_promoCode(self, obj):
        return obj.resolved_promo_code

    def get_couponDiscountType(self, obj):
        return obj.coupon.discount_type if obj.coupon_id and obj.coupon else ""

    def get_couponDiscountValue(self, obj):
        return float(obj.coupon.discount_value) if obj.coupon_id and obj.coupon else None

    def get_targetCategorySlug(self, obj):
        if obj.target_category_id and obj.target_category:
            return obj.target_category.slug
        if obj.linked_product_id and obj.linked_product and obj.linked_product.category:
            return obj.linked_product.category.slug
        return ""

    def get_targetCategoryName(self, obj):
        if obj.target_category_id and obj.target_category:
            return obj.target_category.name
        if obj.linked_product_id and obj.linked_product and obj.linked_product.category:
            return obj.linked_product.category.name
        return ""

    def get_imageUrl(self, obj):
        url = _build_media_url(self, obj.image, obj.legacy_image)
        if url:
            return url
        if obj.linked_product_id and obj.linked_product:
            return _build_media_url(self, obj.linked_product.image, obj.linked_product.img)
        if obj.target_category_id and obj.target_category:
            return _build_media_url(self, obj.target_category.image, obj.target_category.icon)
        return ""


class DealCategorySerializer(serializers.ModelSerializer):
    badgeText = serializers.CharField(source="badge_text", read_only=True)
    sortOrder = serializers.IntegerField(source="sort_order", read_only=True)
    dealsCount = serializers.SerializerMethodField()
    deals = serializers.SerializerMethodField()

    class Meta:
        model = DealCategory
        fields = [
            "id",
            "slug",
            "name",
            "badgeText",
            "description",
            "sortOrder",
            "dealsCount",
            "deals",
        ]

    def _valid_deals(self, obj):
        now = self.context.get("now") or timezone.now()
        return [d for d in obj.deals.all() if d.is_currently_valid(now)]

    def get_dealsCount(self, obj):
        return len(self._valid_deals(obj))

    def get_deals(self, obj):
        return DealItemSerializer(self._valid_deals(obj), many=True, context=self.context).data
