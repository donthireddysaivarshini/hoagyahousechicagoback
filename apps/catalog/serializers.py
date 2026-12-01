from rest_framework import serializers
from catalog.models import Category, Product, ProductImage, ModifierGroup, ModifierOption


def _build_media_url(serializer, image_field, legacy_path=""):
    request = serializer.context.get("request")
    if image_field and getattr(image_field, "url", None):
        url = image_field.url
        return request.build_absolute_uri(url) if request else url
    return legacy_path or ""


class ProductImageSerializer(serializers.ModelSerializer):
    url = serializers.SerializerMethodField()
    altText = serializers.CharField(source="alt_text", read_only=True)
    isPrimary = serializers.BooleanField(source="is_primary", read_only=True)
    sortOrder = serializers.IntegerField(source="sort_order", read_only=True)

    class Meta:
        model = ProductImage
        fields = ["id", "url", "altText", "isPrimary", "sortOrder"]

    def get_url(self, obj):
        return _build_media_url(self, obj.image)


class ModifierOptionSerializer(serializers.ModelSerializer):
    priceAdjustment = serializers.FloatField(source="price_adjustment", read_only=True)
    priceCents = serializers.IntegerField(source="price_cents", read_only=True)
    isAvailable = serializers.BooleanField(source="is_available", read_only=True)
    formattedPrice = serializers.SerializerMethodField()
    imageUrl = serializers.SerializerMethodField()

    class Meta:
        model = ModifierOption
        fields = [
            "id",
            "name",
            "imageUrl",
            "priceCents",
            "priceAdjustment",
            "formattedPrice",
            "isAvailable",
            "sort_order",
        ]

    def get_formattedPrice(self, obj):
        if obj.price_cents > 0:
            return f"+${obj.price_adjustment:.2f}"
        return "$0.00"

    def get_imageUrl(self, obj):
        return _build_media_url(self, obj.image)


class ModifierGroupSerializer(serializers.ModelSerializer):
    selectionType = serializers.CharField(source="selection_type", read_only=True)
    isRequired = serializers.BooleanField(source="is_required", read_only=True)
    minRequired = serializers.IntegerField(source="min_required", read_only=True)
    maxAllowed = serializers.IntegerField(source="max_allowed", read_only=True)
    options = serializers.SerializerMethodField()

    class Meta:
        model = ModifierGroup
        fields = [
            "id",
            "name",
            "internal_name",
            "selectionType",
            "isRequired",
            "minRequired",
            "maxAllowed",
            "sort_order",
            "options",
        ]

    def get_options(self, obj):
        options = obj.options.filter(is_available=True)
        return ModifierOptionSerializer(options, many=True, context=self.context).data


class ProductSerializer(serializers.ModelSerializer):
    numericPrice = serializers.FloatField(source="numeric_price", read_only=True)
    price = serializers.CharField(source="price_str", read_only=True)
    category = serializers.CharField(source="category.slug", read_only=True)
    categorySlug = serializers.CharField(source="category.slug", read_only=True)
    categoryName = serializers.CharField(source="category.name", read_only=True)
    subCategory = serializers.CharField(source="sub_category", read_only=True)
    img = serializers.SerializerMethodField()
    images = ProductImageSerializer(many=True, read_only=True)
    isInStock = serializers.BooleanField(source="is_in_stock", read_only=True)
    isPopular = serializers.BooleanField(source="is_popular", read_only=True)
    isHalalCertified = serializers.BooleanField(source="is_halal_certified", read_only=True)
    modifierGroups = ModifierGroupSerializer(source="modifier_groups", many=True, read_only=True)

    class Meta:
        model = Product
        fields = [
            "id",
            "name",
            "slug",
            "category",
            "categorySlug",
            "categoryName",
            "subCategory",
            "details",
            "price",
            "numericPrice",
            "price_cents",
            "img",
            "images",
            "isInStock",
            "isPopular",
            "isHalalCertified",
            "sort_order",
            "modifierGroups",
        ]

    def get_img(self, obj):
        if obj.image:
            return _build_media_url(self, obj.image)
        primary = obj.images.filter(is_primary=True).first() or obj.images.first()
        if primary and primary.image:
            return _build_media_url(self, primary.image)
        return obj.img or ""


class CategorySerializer(serializers.ModelSerializer):
    itemCount = serializers.IntegerField(source="item_count", read_only=True)
    id = serializers.CharField(source="slug", read_only=True)
    sortOrder = serializers.IntegerField(source="sort_order", read_only=True)
    icon = serializers.SerializerMethodField()
    imageUrl = serializers.SerializerMethodField()

    class Meta:
        model = Category
        fields = ["id", "slug", "name", "icon", "imageUrl", "description", "sortOrder", "itemCount"]

    def get_icon(self, obj):
        return _build_media_url(self, obj.image, obj.icon)

    def get_imageUrl(self, obj):
        return _build_media_url(self, obj.image, obj.icon)
