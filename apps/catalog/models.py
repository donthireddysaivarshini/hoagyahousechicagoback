from django.db import models
from django.utils.text import slugify
from catalog.validators import validate_image_file


class Category(models.Model):
    """
    Menu categories (e.g. Sandwiches, Burgers, Chicken, Fish, Beverages).
    """
    slug = models.SlugField(max_length=128, unique=True, db_index=True)
    name = models.CharField(max_length=128)
    icon = models.CharField(max_length=255, blank=True, help_text="Legacy asset path fallback")
    image = models.ImageField(
        upload_to="categories/",
        null=True,
        blank=True,
        validators=[validate_image_file],
        help_text="Uploaded category thumbnail (JPG/PNG/WEBP, max 5MB)"
    )
    description = models.TextField(blank=True)
    sort_order = models.IntegerField(default=0)
    is_active = models.BooleanField(default=True)
    show_on_menu = models.BooleanField(default=True, help_text="Show this category on the Menu page sidebar")
    clover_id = models.CharField(max_length=64, unique=True, null=True, blank=True, db_index=True)

    class Meta:
        verbose_name_plural = "Categories"
        ordering = ["sort_order", "name"]

    def __str__(self):
        return self.name

    @property
    def item_count(self):
        return self.products.filter(is_in_stock=True).count()


class Product(models.Model):
    """
    Menu food and beverage products with support for 86-list out-of-stock toggling.
    """
    category = models.ForeignKey(Category, related_name="products", on_delete=models.CASCADE)
    name = models.CharField(max_length=255, db_index=True)
    slug = models.SlugField(max_length=255, unique=True, blank=True, null=True, db_index=True)
    sub_category = models.CharField(max_length=128, blank=True, help_text="e.g. Signature Hoagies, Crispy Wings")
    short_description = models.CharField(max_length=255, blank=True, help_text="Card subtitle e.g. 'Regular / 12 inch' or '3 pieces'")
    details = models.TextField(blank=True, help_text="Legacy details field")
    description = models.TextField(blank=True, help_text="Full culinary description displayed on product detail")
    highlights = models.JSONField(default=list, blank=True, help_text='Bullet highlights JSON list e.g. ["100% Halal Beef", "Made to order"]')
    ingredients = models.TextField(blank=True, help_text="Comma-separated or narrative ingredients list")
    dietary_notes = models.CharField(
        max_length=255,
        blank=True,
        default="",
        help_text="Product-specific dietary or allergen notes shown on detail view (optional)"
    )
    prep_time_minutes = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        default=15,
        help_text="Optional estimated preparation time in minutes"
    )
    price_cents = models.PositiveIntegerField(default=0, help_text="Base price in cents (e.g. 1199 = $11.99)")
    price_str = models.CharField(max_length=32, blank=True, help_text="Auto-generated display string from price_cents, e.g. $11.99")
    img = models.CharField(max_length=255, blank=True, help_text="Legacy image path fallback")
    image = models.ImageField(
        upload_to="products/",
        null=True,
        blank=True,
        validators=[validate_image_file],
        help_text="Main product image upload (JPG/PNG/WEBP, max 5MB)"
    )
    is_in_stock = models.BooleanField(default=True, db_index=True, help_text="The 86-list toggle (unchecked = Sold Out)")
    is_popular = models.BooleanField(default=False)
    is_halal_certified = models.BooleanField(
        default=False,
        help_text="Check ONLY if product holds verified halal certification"
    )
    sort_order = models.IntegerField(default=0)
    clover_id = models.CharField(max_length=64, unique=True, null=True, blank=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["sort_order", "id"]

    def __str__(self):
        stock_status = "" if self.is_in_stock else " [86'D / SOLD OUT]"
        return f"{self.name} (${self.numeric_price:.2f}){stock_status}"

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.name)
            slug = base_slug
            counter = 1
            while Product.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base_slug}-{counter}"
                counter += 1
            self.slug = slug
        # Always derive formatted display string cleanly from authoritative integer cents
        self.price_str = f"${self.price_cents / 100:.2f}"
        super().save(*args, **kwargs)

    @property
    def numeric_price(self):
        return round(self.price_cents / 100.0, 2)


class ModifierGroup(models.Model):
    """
    Food customization group (e.g. Choice of Bread, Peppers, Extra Meats & Cheeses).
    """
    SELECTION_TYPE_CHOICES = (
        ("SINGLE", "Single Selection (Radio buttons - e.g. Bread)"),
        ("MULTI", "Multiple Selection (Checkboxes - e.g. Peppers, Extras)"),
    )

    name = models.CharField(max_length=128, help_text="Customer facing label, e.g. 'Choice of Bread / Roll'")
    internal_name = models.CharField(max_length=128, blank=True, help_text="Staff reference, e.g. 'BREAD_SANDWICHES'")
    selection_type = models.CharField(max_length=16, choices=SELECTION_TYPE_CHOICES, default="SINGLE")
    is_required = models.BooleanField(default=False)
    min_required = models.PositiveSmallIntegerField(default=0, help_text="Minimum choices required")
    max_allowed = models.PositiveSmallIntegerField(default=1, help_text="Maximum choices allowed")
    sort_order = models.IntegerField(default=0)
    products = models.ManyToManyField(Product, related_name="modifier_groups", blank=True)
    clover_id = models.CharField(max_length=64, unique=True, null=True, blank=True, db_index=True)

    class Meta:
        ordering = ["sort_order", "name"]

    def __str__(self):
        req_str = " (Required)" if self.is_required else " (Optional)"
        return f"{self.name} [{self.selection_type}]{req_str}"

    @property
    def options_count(self):
        return self.options.count()


class ModifierOption(models.Model):
    """
    Individual modifier choice (e.g. French Hoagy Roll, Hot Giardiniera, Extra Philly Meat +$3.50).
    """
    modifier_group = models.ForeignKey(ModifierGroup, related_name="options", on_delete=models.CASCADE)
    name = models.CharField(max_length=128, help_text="Option name, e.g. 'Toasted Garlic Brioche'")
    image = models.ImageField(
        upload_to="modifiers/",
        null=True,
        blank=True,
        validators=[validate_image_file],
        help_text="Optional modifier thumbnail (JPG/PNG/WEBP, max 5MB)"
    )
    price_cents = models.PositiveIntegerField(default=0, help_text="Additional price in cents (e.g. 75 = +$0.75)")
    is_default = models.BooleanField(default=False, help_text="Pre-selected default option when modal opens")
    is_available = models.BooleanField(default=True, help_text="86-toggle for specific ingredient/modifier")
    sort_order = models.IntegerField(default=0)
    clover_id = models.CharField(max_length=64, unique=True, null=True, blank=True, db_index=True)

    class Meta:
        ordering = ["sort_order", "price_cents", "name"]

    def __str__(self):
        stock = "" if self.is_available else " [OUT OF STOCK]"
        if self.price_cents > 0:
            return f"{self.name} (+${self.price_adjustment:.2f}){stock}"
        return f"{self.name}{stock}"

    @property
    def price_adjustment(self):
        return round(self.price_cents / 100.0, 2)

    @property
    def formatted_price(self):
        if self.price_cents > 0:
            return f"+${self.price_adjustment:.2f}"
        return "$0.00"


class ProductImage(models.Model):
    """
    Multi-image gallery for menu products managed directly inside ProductAdmin.
    """
    product = models.ForeignKey(Product, related_name="images", on_delete=models.CASCADE)
    image = models.ImageField(
        upload_to="products/",
        validators=[validate_image_file],
        help_text="Gallery image (JPG/PNG/WEBP, max 5MB)"
    )
    alt_text = models.CharField(max_length=255, blank=True)
    is_primary = models.BooleanField(default=False)
    sort_order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-is_primary", "sort_order", "id"]
        verbose_name = "Product Image"
        verbose_name_plural = "Product Gallery Images"

    def save(self, *args, **kwargs):
        if self.is_primary:
            ProductImage.objects.filter(product=self.product, is_primary=True).exclude(pk=self.pk).update(is_primary=False)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.product.name} Image #{self.id or 'New'}"


class ProductVariant(models.Model):
    """
    Product-specific size, piece-count, or volume variant with its own exact base price
    (e.g. Regular $9.99 vs 12 Inch $14.99, or 2 PC / 3 PC / 4 PC).
    """
    product = models.ForeignKey(Product, related_name="variants", on_delete=models.CASCADE)
    name = models.CharField(max_length=64, help_text="e.g. Regular, 12 Inch, 3 Pieces, 32 oz")
    price_cents = models.PositiveIntegerField(help_text="Exact variant price in cents")
    is_default = models.BooleanField(default=False)
    is_available = models.BooleanField(default=True)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "price_cents", "id"]
        unique_together = ("product", "name")
        verbose_name = "Product Size / Variant"
        verbose_name_plural = "Product Sizes / Variants"

    def save(self, *args, **kwargs):
        if self.is_default:
            ProductVariant.objects.filter(product=self.product, is_default=True).exclude(pk=self.pk).update(is_default=False)
        super().save(*args, **kwargs)

    @property
    def numeric_price(self):
        return round(self.price_cents / 100.0, 2)

    @property
    def formatted_price(self):
        return f"${self.numeric_price:.2f}"

    def __str__(self):
        return f"{self.product.name} — {self.name} ({self.formatted_price})"


class ProductModifierSetting(models.Model):
    """
    Per-product attachment & rule configuration for reusable ModifierGroups.
    Allows ordering groups per product and overriding required/min/max constraints.
    """
    product = models.ForeignKey(Product, related_name="modifier_settings", on_delete=models.CASCADE)
    modifier_group = models.ForeignKey(ModifierGroup, related_name="product_settings", on_delete=models.CASCADE)
    display_order = models.PositiveIntegerField(default=0)
    override_is_required = models.BooleanField(null=True, blank=True, help_text="Leave blank to inherit group's default")
    override_min_required = models.PositiveSmallIntegerField(null=True, blank=True)
    override_max_allowed = models.PositiveSmallIntegerField(null=True, blank=True)

    class Meta:
        ordering = ["display_order", "modifier_group__sort_order", "id"]
        unique_together = ("product", "modifier_group")
        verbose_name = "Product Modifier Configuration"
        verbose_name_plural = "Product Modifier Configurations"

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        # Keep M2M synced seamlessly
        if not self.modifier_group.products.filter(pk=self.product.pk).exists():
            self.modifier_group.products.add(self.product)

    def delete(self, *args, **kwargs):
        self.modifier_group.products.remove(self.product)
        super().delete(*args, **kwargs)

    def __str__(self):
        return f"{self.product.name} -> {self.modifier_group.name}"
