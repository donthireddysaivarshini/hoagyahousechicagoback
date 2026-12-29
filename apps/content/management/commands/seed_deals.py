from django.core.management.base import BaseCommand
from cart.models import Coupon
from catalog.models import Category, Product
from content.models import DealCategory, DealItem


class Command(BaseCommand):
    help = "Idempotently seed starter Promotions / Deals sub-categories and sample offers."

    def handle(self, *args, **options):
        welcome_coupon, _ = Coupon.objects.get_or_create(
            code="WELCOME10",
            defaults={
                "discount_type": "PERCENTAGE",
                "discount_value": 10.00,
                "min_order_subtotal_cents": 1500,
                "is_active": True,
            },
        )

        pct_cat, _ = DealCategory.objects.get_or_create(
            slug="10-percent-offer",
            defaults={
                "name": "10% Offer",
                "badge_text": "SAVE 10%",
                "description": "Instant percentage savings you can apply directly at checkout.",
                "sort_order": 1,
                "is_active": True,
            },
        )
        combo_cat, _ = DealCategory.objects.get_or_create(
            slug="combo-offers",
            defaults={
                "name": "Combo Offers",
                "badge_text": "BEST VALUE",
                "description": "Hearty South Side sandwich, wing, and burger combo specials.",
                "sort_order": 2,
                "is_active": True,
            },
        )
        weekly_cat, _ = DealCategory.objects.get_or_create(
            slug="daily-specials",
            defaults={
                "name": "Daily Specials",
                "badge_text": "SOUTH SIDE",
                "description": "Rotating house favorites — add more deals anytime in Admin.",
                "sort_order": 3,
                "is_active": True,
            },
        )

        sandwiches_cat = Category.objects.filter(slug="sandwiches").first()
        chicken_cat = Category.objects.filter(slug="chicken").first()
        burgers_cat = Category.objects.filter(slug="burgers").first()

        philly_prod = Product.objects.filter(name__icontains="Philly Steak").first()
        wings_prod = Product.objects.filter(name__icontains="Wing").first()
        burger_prod = Product.objects.filter(name__icontains="Burger").first()

        deals_defs = [
            {
                "deal_category": pct_cat,
                "title": "10% Off Your Online Order",
                "subtitle": "Pickup & Local Delivery Special",
                "description": "Apply promo code WELCOME10 to save 10% on orders of $15.00 or more across our fresh sandwiches, burgers, wings, and seafood.",
                "deal_type": "PERCENT_OFF",
                "discount_badge": "10% OFF",
                "coupon": welcome_coupon,
                "target_category": sandwiches_cat,
                "legacy_image": "images/italian-beef-sandwich.webp",
                "terms_text": "Min order $15.00 · Auto-applies at checkout",
                "is_featured": True,
                "sort_order": 1,
            },
            {
                "deal_category": combo_cat,
                "title": "Hoagy Philly Steak Feast",
                "subtitle": "Signature Sandwich + Golden Shoestring Fries",
                "description": "Chicago flame-grilled Philly steak piled onto a toasted French hoagy roll with your choice of cheese & peppers.",
                "deal_type": "COMBO",
                "discount_badge": "COMBO DEAL",
                "deal_price_cents": 1299,
                "original_price_cents": 1548,
                "linked_product": philly_prod,
                "target_category": sandwiches_cat,
                "legacy_image": "images/hoagy_house_storefront.webp",
                "terms_text": "Customizable bread, cheese & peppers on menu",
                "is_featured": True,
                "sort_order": 1,
            },
            {
                "deal_category": combo_cat,
                "title": "South Side Wing & Fries Box",
                "subtitle": "Crispy Wings Glazed to Order",
                "description": "Hand-breaded jumbo wings tossed in Chicago Mild or Honey BBQ sauce, served hot with shoestring fries.",
                "deal_type": "COMBO",
                "discount_badge": "COMBO SPECIAL",
                "deal_price_cents": 1199,
                "original_price_cents": 1448,
                "linked_product": wings_prod,
                "target_category": chicken_cat,
                "legacy_image": "images/categories/crispy-chicken-wings.webp",
                "terms_text": "100% Pork-Free · Made fresh to order",
                "is_featured": False,
                "sort_order": 2,
            },
            {
                "deal_category": weekly_cat,
                "title": "Double Smash Burger Special",
                "subtitle": "100% Fresh Beef · Cooked to Order",
                "description": "Juicy seared smash patties topped with melted American cheese, crisp lettuce, pickles, and signature grill sauce.",
                "deal_type": "CUSTOM",
                "discount_badge": "HOUSE FAVORITE",
                "linked_product": burger_prod,
                "target_category": burgers_cat,
                "legacy_image": "images/categories/signature-cheeseburger.webp",
                "terms_text": "Available daily until closing",
                "is_featured": False,
                "sort_order": 1,
            },
        ]

        created_count = 0
        updated_links = 0
        for d in deals_defs:
            obj, created = DealItem.objects.get_or_create(
                deal_category=d["deal_category"],
                title=d["title"],
                defaults=d,
            )
            if created:
                created_count += 1
            else:
                changed_fields = []
                for fk_field in ("target_category", "linked_product", "coupon"):
                    if getattr(obj, f"{fk_field}_id", None) is None and d.get(fk_field) is not None:
                        setattr(obj, fk_field, d[fk_field])
                        changed_fields.append(fk_field)
                if changed_fields:
                    obj.save(update_fields=[*changed_fields, "updated_at"])
                    updated_links += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Deals seed complete. Categories: {DealCategory.objects.count()}, Deals: {DealItem.objects.count()} (created {created_count}, linked {updated_links})."
            )
        )
