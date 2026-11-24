from django.db import models
from django.conf import settings
from catalog.models import Product, ModifierOption


class Cart(models.Model):
    session_key = models.CharField(max_length=64, db_index=True, blank=True, null=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Cart #{self.id} ({self.items.count()} items)"

    @property
    def subtotal_cents(self):
        return sum(item.line_total_cents for item in self.items.all())

    @property
    def subtotal(self):
        return self.subtotal_cents / 100.0


class CartItem(models.Model):
    cart = models.ForeignKey(Cart, related_name="items", on_delete=models.CASCADE)
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField(default=1)
    selected_modifiers = models.ManyToManyField(ModifierOption, blank=True)
    added_at = models.DateTimeField(auto_now_add=True)

    @property
    def unit_price_cents(self):
        mod_cost = sum(m.price_cents for m in self.selected_modifiers.all())
        return self.product.price_cents + mod_cost

    @property
    def line_total_cents(self):
        return self.unit_price_cents * self.quantity

    @property
    def unit_price(self):
        return self.unit_price_cents / 100.0

    @property
    def line_total(self):
        return self.line_total_cents / 100.0
