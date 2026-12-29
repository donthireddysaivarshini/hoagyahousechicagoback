from django.core.management.base import BaseCommand
from catalog.models import Product, ProductVariant
from loyalty.models import LoyaltySettings, LoyaltyReward


class Command(BaseCommand):
    help = "Idempotently seed default LoyaltySettings and starter 6-inch Sandwich LoyaltyReward."

    def handle(self, *args, **options):
        settings_obj = LoyaltySettings.get_active_config()

        if not LoyaltyReward.objects.exists():
            # Pick a catalog sandwich with a 6-inch (or Regular) variant cleanly
            target_variant = (
                ProductVariant.objects.select_related("product")
                .filter(product__is_in_stock=True, is_available=True, name__icontains="6 Inch")
                .order_by("id")
                .first()
            )
            if target_variant:
                target_product = target_variant.product
            else:
                target_variant = (
                    ProductVariant.objects.select_related("product")
                    .filter(product__is_in_stock=True, is_available=True, name__icontains="Regular")
                    .order_by("id")
                    .first()
                )
                target_product = (
                    target_variant.product
                    if target_variant
                    else Product.objects.filter(is_in_stock=True).order_by("id").first()
                )

            if target_product:
                LoyaltyReward.objects.create(
                    name="Free 6-Inch Sandwich",
                    reward_description="Collect 1,000 points and redeem 1 FREE 6-inch sandwich from Chicago’s South Side favorite grill.",
                    product=target_product,
                    variant=target_variant,
                    points_required=1000,
                    is_active=True,
                    is_primary_featured=True,
                    display_order=1,
                )

        self.stdout.write(
            self.style.SUCCESS(
                f"Loyalty seed complete. Settings: {settings_obj}. Active rewards: {LoyaltyReward.objects.filter(is_active=True).count()}"
            )
        )
