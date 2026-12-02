from django.core.management.base import BaseCommand
from django.db import transaction
from catalog.models import (
    Category,
    Product,
    ProductImage,
    ProductVariant,
    ProductModifierSetting,
    ModifierGroup,
    ModifierOption,
)


COLD_HOAGIES_PDF = [
    {
        "slug": "hoagy-sub",
        "name": "Hoagy Sub",
        "sub_title": "Turkey ham & turkey salami",
        "img": "products/hoagy_house_turkey_sandwich.webp",
        "variants": [("6 Inch", 899, True), ("12 Inch", 1399, False)],
    },
    {
        "slug": "hoagy-turkey",
        "name": "Hoagy Turkey",
        "sub_title": "Sliced turkey breast",
        "img": "products/hoagy_house_turkey_sandwich.webp",
        "variants": [("6 Inch", 899, True), ("12 Inch", 1399, False)],
    },
    {
        "slug": "hoagy-ham",
        "name": "Hoagy Ham",
        "sub_title": "Turkey ham",
        "img": "products/hoagy_house_turkey_sandwich.webp",
        "variants": [("6 Inch", 899, True), ("12 Inch", 1399, False)],
    },
    {
        "slug": "hoagy-salami",
        "name": "Hoagy Salami",
        "sub_title": "Turkey salami",
        "img": "products/hoagy_house_turkey_sandwich.webp",
        "variants": [("6 Inch", 899, True), ("12 Inch", 1399, False)],
    },
    {
        "slug": "hoagy-roast-beef",
        "name": "Hoagy Roast Beef",
        "sub_title": "6 inch / 12 inch",
        "img": "products/italian-beef-sandwich.webp",
        "variants": [("6 Inch", 999, True), ("12 Inch", 1399, False)],
    },
    {
        "slug": "hoagy-combo",
        "name": "Hoagy Combo",
        "sub_title": "Corned beef & roast beef",
        "img": "products/italian-beef-sandwich.webp",
        "variants": [("6 Inch", 1099, True), ("12 Inch", 1499, False)],
    },
    {
        "slug": "hoagy-pastrami",
        "name": "Hoagy Pastrami",
        "sub_title": "6 inch / 12 inch",
        "img": "products/italian-beef-sandwich.webp",
        "variants": [("6 Inch", 899, True), ("12 Inch", 1399, False)],
    },
    {
        "slug": "hoagy-tuna",
        "name": "Hoagy Tuna",
        "sub_title": "6 inch / 12 inch",
        "img": "products/hoagy_house_turkey_sandwich.webp",
        "variants": [("6 Inch", 899, True), ("12 Inch", 1399, False)],
    },
    {
        "slug": "hoagy-chicken-breast",
        "name": "Hoagy Chicken Breast",
        "sub_title": "6 inch / 12 inch",
        "img": "products/hoagy_house_chicken__grilled_sandwich.webp",
        "variants": [("6 Inch", 999, True), ("12 Inch", 1399, False)],
    },
    {
        "slug": "hoagy-gyros",
        "name": "Hoagy Gyros",
        "sub_title": "6 inch / 12 inch",
        "img": "products/hoagy_house_gyro_sandwich_feast.webp",
        "variants": [("6 Inch", 899, True), ("12 Inch", 1399, False)],
    },
    {
        "slug": "hoagy-steak",
        "name": "Hoagy Steak",
        "sub_title": "6 inch / 12 inch",
        "img": "products/hoagy_house_cheesesteak_feast.webp",
        "variants": [("6 Inch", 999, True), ("12 Inch", 1399, False)],
    },
    {
        "slug": "hoagy-bbq",
        "name": "Hoagy BBQ",
        "sub_title": "6 inch / 12 inch",
        "img": "products/hoagy_house_cheesesteak_feast.webp",
        "variants": [("6 Inch", 999, True), ("12 Inch", 1399, False)],
    },
    {
        "slug": "hoagy-veggie",
        "name": "Hoagy Veggie",
        "sub_title": "6 inch / 12 inch",
        "img": "products/hoagy_house_turkey_sandwich.webp",
        "variants": [("6 Inch", 799, True), ("12 Inch", 1199, False)],
    },
    {
        "slug": "super-hoagy",
        "name": "Super Hoagy",
        "sub_title": "Extra meat, 12 inch only",
        "img": "products/hoagy_house_turkey_sandwich.webp",
        "variants": [("12 Inch", 1399, True)],
    },
]


def _upsert_group(internal_name, name, selection_type, is_required, min_req, max_all, sort_order, options_spec):
    grp, _ = ModifierGroup.objects.update_or_create(
        internal_name=internal_name,
        defaults={
            "name": name,
            "selection_type": selection_type,
            "is_required": is_required,
            "min_required": min_req,
            "max_allowed": max_all,
            "sort_order": sort_order,
        },
    )
    for idx, (opt_name, price_cents, is_default) in enumerate(options_spec, start=1):
        ModifierOption.objects.update_or_create(
            modifier_group=grp,
            name=opt_name,
            defaults={
                "price_cents": price_cents,
                "is_default": is_default,
                "is_available": True,
                "sort_order": idx,
            },
        )
    return grp


def _attach(product, group, order):
    ProductModifierSetting.objects.get_or_create(
        product=product,
        modifier_group=group,
        defaults={"display_order": order},
    )


class Command(BaseCommand):
    help = "Idempotently reconciles catalog products, prices, variants, and PDF-accurate modifier groups from the official Hoagy House Chicago Menu PDF."

    @transaction.atomic
    def handle(self, *args, **options):
        # 1. Fix Category display typo cleanly while preserving all 7 slugs
        sandwiches_cat = Category.objects.filter(slug="sandwiches").first()
        if sandwiches_cat and sandwiches_cat.name in ("Hot Sandwichess", "Hot Sandwiches"):
            sandwiches_cat.name = "Hoagies & Hot Sandwiches"
            sandwiches_cat.save(update_fields=["name"])

        # 2. Fix Hoagy Philly Steak price ($9.99 per PDF Page 2) & subcategory typo
        philly = Product.objects.filter(slug="hoagy-philly-steak").first()
        if philly:
            philly.price_cents = 999
            philly.sub_category = "Hot Sandwiches"
            philly.short_description = "Regular"
            philly.details = "Regular"
            philly.save()

        # 3. Sync piece/size variants on Chicken Nuggets, Shrimp, Jumbo Shrimp & Slushie labels
        variant_updates = {
            "chicken-nuggets": {
                "base_cents": 599,
                "short": "Small / Large",
                "variants": [("Small", 599, True), ("Large", 799, False)],
            },
            "shrimp": {
                "base_cents": 1099,
                "short": "With fries · 10 Pcs / 20 Pcs",
                "variants": [("10 Pcs (With fries)", 1099, True), ("20 Pcs (With fries)", 1899, False)],
            },
            "jumbo-shrimp": {
                "base_cents": 1199,
                "short": "5 / 6 / 10 / 12 Pieces",
                "variants": [
                    ("5 Pcs (With fries)", 1199, True),
                    ("6 Pcs", 1699, False),
                    ("10 Pcs (With fries)", 1999, False),
                    ("12 Pcs", 2699, False),
                ],
            },
        }
        for slug, cfg in variant_updates.items():
            prod = Product.objects.filter(slug=slug).first()
            if not prod:
                continue
            prod.price_cents = cfg["base_cents"]
            prod.short_description = cfg["short"]
            prod.details = cfg["short"]
            prod.save()
            for idx, (v_name, v_price, v_default) in enumerate(cfg["variants"], start=1):
                ProductVariant.objects.update_or_create(
                    product=prod,
                    name=v_name,
                    defaults={
                        "price_cents": v_price,
                        "is_default": v_default,
                        "is_available": True,
                        "sort_order": idx,
                    },
                )

        # Align Slushie labels to match printed PDF (16 oz / 32 oz) without duplicating
        slushie = Product.objects.filter(slug="slushie").first()
        if slushie:
            s_small = ProductVariant.objects.filter(product=slushie, name="Small (16 oz)").first()
            if s_small and not ProductVariant.objects.filter(product=slushie, name="16 oz").exists():
                s_small.name = "16 oz"
                s_small.save(update_fields=["name"])
            s_large = ProductVariant.objects.filter(product=slushie, name="Large (32 oz)").first()
            if s_large and not ProductVariant.objects.filter(product=slushie, name="32 oz").exists():
                s_large.name = "32 oz"
                s_large.save(update_fields=["name"])

        # 4. Clean up redundant (+...) duplicate option labels in Cheeses & Extra Protein safely
        extras_grp = ModifierGroup.objects.filter(internal_name="EXTRAS_PROTEIN_CHEESE").first()
        if extras_grp:
            for dup_name in (
                "Provolone Cheese (+$1.00)",
                "Melted Cheddar (+$1.00)",
                "Extra Angus Patty (+$3.50)",
                "Extra Philly Meat (+$3.50)",
            ):
                dup = ModifierOption.objects.filter(modifier_group=extras_grp, name=dup_name).first()
                if dup:
                    # Only delete if never referenced by historical order snapshots; otherwise mark unavailable
                    if dup.applicationorderitemmodifier_set.exists():
                        dup.is_available = False
                        dup.save(update_fields=["is_available"])
                    else:
                        dup.delete()

        # 5. Create PDF-accurate Cold Hoagy modifier groups and 2-Liter Beverage flavors
        hoagy_toppings_grp = _upsert_group(
            "HOAGY_TOP_DRESSINGS",
            "Included Dressings & Toppings",
            "MULTI",
            False,
            0,
            8,
            1,
            [
                ("Oil & Vinegar", 0, True),
                ("Lettuce", 0, True),
                ("Tomato", 0, True),
                ("Onion", 0, True),
                ("Pickle", 0, True),
                ("Sweet Peppers", 0, False),
                ("Hot Peppers", 0, False),
                ("Cheese (Included)", 0, False),
            ],
        )
        hoagy_extras_grp = _upsert_group(
            "HOAGY_EXTRA_MEAT",
            "Hoagy Extra Meat & Add-Ons",
            "MULTI",
            False,
            0,
            6,
            2,
            [
                ("Extra Hoagy Meat", 399, False),
                ("Extra Cheese", 149, False),
                ("Turkey Bacon", 249, False),
                ("Banana Peppers", 99, False),
                ("Giardiniera Peppers", 99, False),
                ("Jalapeño Peppers", 99, False),
            ],
        )
        liter2_flavor_grp = _upsert_group(
            "BEVERAGE_FLAVOR_2L",
            "2 Liter Pop Flavor",
            "SINGLE",
            True,
            1,
            1,
            1,
            [
                ("Pepsi", 0, True),
                ("Mountain Dew", 0, False),
                ("Starry", 0, False),
            ],
        )

        # Swap 2 Liter Pop onto exact 3-flavor group printed on PDF
        two_liter = Product.objects.filter(slug="2-liter-pop").first()
        old_soda_grp = ModifierGroup.objects.filter(internal_name="BEVERAGE_FLAVOR").first()
        if two_liter:
            if old_soda_grp:
                ProductModifierSetting.objects.filter(product=two_liter, modifier_group=old_soda_grp).delete()
                old_soda_grp.products.remove(two_liter)
            _attach(two_liter, liter2_flavor_grp, 1)

        # 6. Import / update all 14 Cold Hoagy Sandwiches from Menu PDF Page 2
        created_hoagies = 0
        if sandwiches_cat:
            for idx, item in enumerate(COLD_HOAGIES_PDF, start=1):
                base_cents = item["variants"][0][1]
                desc = (
                    f"{item['name']} ({item['sub_title']}) — "
                    "Comes with oil, vinegar, lettuce, tomato, onion, pickle, peppers, and cheese or your choice."
                )
                prod, created = Product.objects.get_or_create(
                    slug=item["slug"],
                    defaults={
                        "category": sandwiches_cat,
                        "name": item["name"],
                        "sub_category": "Hoagy Sandwiches",
                        "short_description": item["sub_title"],
                        "details": item["sub_title"],
                        "description": desc,
                        "highlights": [
                            "Fresh Baked Hoagy",
                            "Oil, Vinegar & Fresh Veggies Included",
                            "Made Fresh to Order",
                        ],
                        "dietary_notes": "All beef & turkey options — no pork",
                        "is_halal_certified": False,
                        "price_cents": base_cents,
                        "img": item["img"],
                        "is_in_stock": True,
                        "sort_order": 50 + idx,
                    },
                )
                if created:
                    created_hoagies += 1
                    from django.core.files import File
                    from django.conf import settings
                    from pathlib import Path
                    media_path = Path(settings.MEDIA_ROOT) / item["img"]
                    if media_path.exists():
                        with open(media_path, "rb") as fh:
                            prod.image.save(media_path.name, File(fh), save=True)
                        ProductImage.objects.get_or_create(
                            product=prod,
                            image=prod.image.name,
                            defaults={"alt_text": prod.name, "is_primary": True, "sort_order": 0},
                        )

                for v_idx, (v_name, v_price, v_def) in enumerate(item["variants"], start=1):
                    ProductVariant.objects.update_or_create(
                        product=prod,
                        name=v_name,
                        defaults={
                            "price_cents": v_price,
                            "is_default": v_def,
                            "is_available": True,
                            "sort_order": v_idx,
                        },
                    )
                _attach(prod, hoagy_toppings_grp, 1)
                _attach(prod, hoagy_extras_grp, 2)

        # Ensure every product has synced price_str
        for p in Product.objects.all():
            expected = f"${p.price_cents / 100:.2f}"
            if p.price_str != expected:
                p.save(update_fields=["price_str"])

        self.stdout.write(
            self.style.SUCCESS(
                f"Menu PDF catalog synced cleanly. New Cold Hoagies created: {created_hoagies}. Total products: {Product.objects.count()}."
            )
        )
