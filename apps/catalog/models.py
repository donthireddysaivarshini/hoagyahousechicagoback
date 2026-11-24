from django.db import models


class Category(models.Model):
    clover_id = models.CharField(max_length=64, unique=True, null=True, blank=True, db_index=True)
    slug = models.SlugField(max_length=128, unique=True)
    name = models.CharField(max_length=128)
    icon = models.CharField(max_length=255, blank=True)
    sort_order = models.IntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        verbose_name_plural = "Categories"
        ordering = ["sort_order", "name"]

    def __str__(self):
        return self.name

    @property
    def item_count(self):
        return self.products.filter(is_in_stock=True).count()


class Product(models.Model):
    clover_id = models.CharField(max_length=64, unique=True, null=True, blank=True, db_index=True)
    category = models.ForeignKey(Category, related_name="products", on_delete=models.CASCADE)
    name = models.CharField(max_length=255)
    sub_category = models.CharField(max_length=128, blank=True)
    details = models.CharField(max_length=255, blank=True)
    price_str = models.CharField(max_length=32, blank=True)
    price_cents = models.PositiveIntegerField(default=0, help_text="Amount in integer cents (e.g. 999 = $9.99)")
    img = models.CharField(max_length=255, blank=True)
    is_in_stock = models.BooleanField(default=True)
    track_stock = models.BooleanField(default=False)
    stock_count = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"{self.name} (${self.price_cents / 100:.2f})"

    @property
    def numeric_price(self):
        return self.price_cents / 100.0


class ModifierGroup(models.Model):
    clover_id = models.CharField(max_length=64, unique=True, null=True, blank=True, db_index=True)
    products = models.ManyToManyField(Product, related_name="modifier_groups", blank=True)
    name = models.CharField(max_length=128)
    min_required = models.PositiveSmallIntegerField(default=0)
    max_allowed = models.PositiveSmallIntegerField(default=1)

    def __str__(self):
        return self.name


class ModifierOption(models.Model):
    clover_id = models.CharField(max_length=64, unique=True, null=True, blank=True, db_index=True)
    modifier_group = models.ForeignKey(ModifierGroup, related_name="options", on_delete=models.CASCADE)
    name = models.CharField(max_length=128)
    price_cents = models.PositiveIntegerField(default=0)

    def __str__(self):
        return f"{self.name} (+${self.price_cents / 100:.2f})"
