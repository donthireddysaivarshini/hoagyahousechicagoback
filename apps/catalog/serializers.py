from rest_framework import serializers
from catalog.models import Category, Product, ModifierGroup, ModifierOption


class ModifierOptionSerializer(serializers.ModelSerializer):
    price = serializers.SerializerMethodField()

    class Meta:
        model = ModifierOption
        fields = ["id", "clover_id", "name", "price_cents", "price"]

    def get_price(self, obj):
        return f"${obj.price_cents / 100:.2f}"


class ModifierGroupSerializer(serializers.ModelSerializer):
    options = ModifierOptionSerializer(many=True, read_only=True)

    class Meta:
        model = ModifierGroup
        fields = ["id", "clover_id", "name", "min_required", "max_allowed", "options"]


class ProductSerializer(serializers.ModelSerializer):
    numericPrice = serializers.FloatField(source="numeric_price", read_only=True)
    price = serializers.CharField(source="price_str", read_only=True)
    categorySlug = serializers.CharField(source="category.slug", read_only=True)
    subCategory = serializers.CharField(source="sub_category", read_only=True)
    modifierGroups = ModifierGroupSerializer(source="modifier_groups", many=True, read_only=True)

    class Meta:
        model = Product
        fields = [
            "id",
            "clover_id",
            "name",
            "categorySlug",
            "subCategory",
            "details",
            "price",
            "numericPrice",
            "price_cents",
            "img",
            "is_in_stock",
            "modifierGroups",
        ]


class CategorySerializer(serializers.ModelSerializer):
    count = serializers.IntegerField(source="item_count", read_only=True)
    id = serializers.CharField(source="slug", read_only=True)

    class Meta:
        model = Category
        fields = ["id", "name", "icon", "sort_order", "count"]
