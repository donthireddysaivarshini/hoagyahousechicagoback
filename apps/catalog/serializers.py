from rest_framework import serializers
from catalog.models import (
    Category,
    Product,
    ProductImage,
    ProductVariant,
    ModifierGroup,
    ModifierOption,
)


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


class ProductVariantSerializer(serializers.ModelSerializer):
    priceCents = serializers.IntegerField(source="price_cents", read_only=True)
    numericPrice = serializers.FloatField(source="numeric_price", read_only=True)
    formattedPrice = serializers.CharField(source="formatted_price", read_only=True)
    isDefault = serializers.BooleanField(source="is_default", read_only=True)
    isAvailable = serializers.BooleanField(source="is_available", read_only=True)
    sortOrder = serializers.IntegerField(source="sort_order", read_only=True)

    class Meta:
        model = ProductVariant
        fields = [
            "id",
            "name",
            "priceCents",
            "numericPrice",
            "formattedPrice",
            "isDefault",
            "isAvailable",
            "sortOrder",
        ]


class ModifierOptionSerializer(serializers.ModelSerializer):
    priceAdjustment = serializers.FloatField(source="price_adjustment", read_only=True)
    priceCents = serializers.IntegerField(source="price_cents", read_only=True)
    isDefault = serializers.BooleanField(source="is_default", read_only=True)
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
            "isDefault",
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
    isRequired = serializers.SerializerMethodField()
    minRequired = serializers.SerializerMethodField()
    maxAllowed = serializers.SerializerMethodField()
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

    def _get_setting(self, obj):
        settings_map = self.context.get("product_modifier_settings", {})
        return settings_map.get(obj.id)

    def get_isRequired(self, obj):
        setting = self._get_setting(obj)
        if setting and setting.override_is_required is not None:
            return setting.override_is_required
        return obj.is_required

    def get_minRequired(self, obj):
        setting = self._get_setting(obj)
        if setting and setting.override_min_required is not None:
            return setting.override_min_required
        return obj.min_required

    def get_maxAllowed(self, obj):
        setting = self._get_setting(obj)
        if setting and setting.override_max_allowed is not None:
            return setting.override_max_allowed
        return obj.max_allowed

    def get_options(self, obj):
        # Return all options ordered cleanly; unavailable ones carry isAvailable=False so UI can disable them
        options = obj.options.all()
        return ModifierOptionSerializer(options, many=True, context=self.context).data


class ProductSerializer(serializers.ModelSerializer):
    numericPrice = serializers.FloatField(source="numeric_price", read_only=True)
    price = serializers.SerializerMethodField()
    category = serializers.CharField(source="category.slug", read_only=True)
    categorySlug = serializers.CharField(source="category.slug", read_only=True)
    categoryName = serializers.CharField(source="category.name", read_only=True)
    subCategory = serializers.CharField(source="sub_category", read_only=True)
    shortDescription = serializers.SerializerMethodField()
    description = serializers.SerializerMethodField()
    highlights = serializers.JSONField(read_only=True)
    dietaryNotes = serializers.CharField(source="dietary_notes", read_only=True)
    prepTimeMinutes = serializers.IntegerField(source="prep_time_minutes", read_only=True)
    img = serializers.SerializerMethodField()
    images = serializers.SerializerMethodField()
    variants = ProductVariantSerializer(many=True, read_only=True)
    isInStock = serializers.BooleanField(source="is_in_stock", read_only=True)
    isPopular = serializers.BooleanField(source="is_popular", read_only=True)
    isHalalCertified = serializers.BooleanField(source="is_halal_certified", read_only=True)
    modifierGroups = serializers.SerializerMethodField()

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
            "shortDescription",
            "details",
            "description",
            "highlights",
            "ingredients",
            "dietaryNotes",
            "prepTimeMinutes",
            "price",
            "numericPrice",
            "price_cents",
            "img",
            "images",
            "variants",
            "isInStock",
            "isPopular",
            "isHalalCertified",
            "sort_order",
            "modifierGroups",
        ]

    def get_price(self, obj):
        return f"${obj.price_cents / 100:.2f}"

    def get_shortDescription(self, obj):
        return obj.short_description or obj.details or ""

    def get_description(self, obj):
        return obj.description or obj.details or ""

    def get_img(self, obj):
        if obj.image:
            return _build_media_url(self, obj.image)
        primary = obj.images.filter(is_primary=True).first() or obj.images.first()
        if primary and primary.image:
            return _build_media_url(self, primary.image)
        return obj.img or ""

    def get_images(self, obj):
        items = []
        seen_names = set()
        gallery = list(obj.images.all())

        if obj.image:
            main_name = obj.image.name
            seen_names.add(main_name)
            matching_gal = next((g for g in gallery if g.image and g.image.name == main_name), None)
            if matching_gal:
                items.append(ProductImageSerializer(matching_gal, context=self.context).data)
            else:
                items.append({
                    "id": -obj.id,
                    "url": _build_media_url(self, obj.image),
                    "altText": obj.name,
                    "isPrimary": True,
                    "sortOrder": -1,
                })

        for g in gallery:
            if g.image and g.image.name not in seen_names:
                seen_names.add(g.image.name)
                items.append(ProductImageSerializer(g, context=self.context).data)

        return items

    def get_modifierGroups(self, obj):
        settings_qs = list(obj.modifier_settings.select_related("modifier_group").all())
        settings_map = {s.modifier_group_id: s for s in settings_qs}
        groups = list(obj.modifier_groups.prefetch_related("options").all())
        groups.sort(
            key=lambda g: (
                settings_map[g.id].display_order if g.id in settings_map else 999,
                g.sort_order,
                g.id,
            )
        )
        ctx = {**self.context, "product_modifier_settings": settings_map}
        return ModifierGroupSerializer(groups, many=True, context=ctx).data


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
