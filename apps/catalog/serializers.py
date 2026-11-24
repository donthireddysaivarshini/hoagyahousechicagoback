from rest_framework import serializers
from catalog.models import Category, Product, ModifierGroup, ModifierOption


class ModifierOptionSerializer(serializers.ModelSerializer):
    priceAdjustment = serializers.FloatField(source="price_adjustment", read_only=True)
    priceCents = serializers.IntegerField(source="price_cents", read_only=True)
    isAvailable = serializers.BooleanField(source="is_available", read_only=True)
    formattedPrice = serializers.SerializerMethodField()

    class Meta:
        model = ModifierOption
        fields = [
            "id",
            "name",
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
        # By default only return active options unless staff requested
        options = obj.options.filter(is_available=True)
        return ModifierOptionSerializer(options, many=True).data


class ProductSerializer(serializers.ModelSerializer):
    numericPrice = serializers.FloatField(source="numeric_price", read_only=True)
    price = serializers.CharField(source="price_str", read_only=True)
    category = serializers.CharField(source="category.slug", read_only=True)
    categorySlug = serializers.CharField(source="category.slug", read_only=True)
    categoryName = serializers.CharField(source="category.name", read_only=True)
    subCategory = serializers.CharField(source="sub_category", read_only=True)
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
            "isInStock",
            "isPopular",
            "isHalalCertified",
            "sort_order",
            "modifierGroups",
        ]


class CategorySerializer(serializers.ModelSerializer):
    itemCount = serializers.IntegerField(source="item_count", read_only=True)
    id = serializers.CharField(source="slug", read_only=True)
    sortOrder = serializers.IntegerField(source="sort_order", read_only=True)

    class Meta:
        model = Category
        fields = ["id", "slug", "name", "icon", "description", "sortOrder", "itemCount"]
