from rest_framework import serializers
from content.models import (
    SiteSettings,
    HomepageHero,
    HomepageAbout,
    HomepageCategoryCard,
    AnnouncementBanner,
)
from catalog.serializers import _build_media_url


class SiteSettingsSerializer(serializers.ModelSerializer):
    taxRate = serializers.SerializerMethodField()
    taxRatePercent = serializers.FloatField(source="tax_rate_percent", read_only=True)
    deliveryFee = serializers.SerializerMethodField()
    deliveryRadiusMiles = serializers.FloatField(source="local_delivery_radius_miles", read_only=True)
    minDeliverySubtotal = serializers.SerializerMethodField()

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
        ]

    def get_taxRate(self, obj):
        return round(float(obj.tax_rate_percent or 0) / 100.0, 6)

    def get_deliveryFee(self, obj):
        return round((obj.local_delivery_fee_cents or 0) / 100.0, 2)

    def get_minDeliverySubtotal(self, obj):
        return round((obj.min_delivery_subtotal_cents or 0) / 100.0, 2)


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
