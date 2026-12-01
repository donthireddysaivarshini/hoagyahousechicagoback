from django.core.management.base import BaseCommand
from django.db import transaction
from catalog.models import (
    Product,
    ProductVariant,
    ProductModifierSetting,
    ModifierGroup,
    ModifierOption,
)

# Exact multi-size variant map matching printed PDF menu & existing catalog rows
MULTI_SIZE_VARIANTS = {
    "hoagy-italian-beef": [
        ("Regular", 999, True),
        ("12 Inch", 1499, False),
    ],
    "hoagy-jim-shoe": [
        ("6 Inch", 1099, True),
        ("12 Inch", 1499, False),
    ],
    "catfish-fillets": [
        ("2 Pieces", 1399, True),
        ("3 Pieces", 1599, False),
        ("4 Pieces", 1799, False),
    ],
    "tilapia-fillets": [
        ("2 Pieces", 1399, True),
        ("3 Pieces", 1599, False),
        ("4 Pieces", 1799, False),
    ],
    "perch": [
        ("3 Pieces", 1299, True),
        ("4 Pieces", 1599, False),
        ("5 Pieces", 1799, False),
    ],
    "grilled-catfish-fillet": [
        ("2 Pieces", 1499, True),
        ("3 Pieces", 1799, False),
        ("4 Pieces", 1999, False),
    ],
    "grilled-tilapia": [
        ("2 Pieces", 1499, True),
        ("3 Pieces", 1799, False),
        ("4 Pieces", 1999, False),
    ],
    "fountain-drink": [
        ("16 oz", 199, True),
        ("32 oz", 299, False),
    ],
    "slushie": [
        ("Small (16 oz)", 399, True),
        ("Large (32 oz)", 599, False),
    ],
}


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
    help = "Idempotently populates ProductVariants, per-product ModifierGroups, and structured product copy for the existing 80 items."

    @transaction.atomic
    def handle(self, *args, **options):
        # 1. Seed ProductVariant records for multi-size items (preserving existing Product rows)
        variants_created = 0
        for slug_prefix, variants in MULTI_SIZE_VARIANTS.items():
            prod = Product.objects.filter(slug=slug_prefix).first() or Product.objects.filter(slug__startswith=slug_prefix).first()
            if not prod:
                continue
            for idx, (v_name, v_price, v_default) in enumerate(variants, start=1):
                _, created = ProductVariant.objects.get_or_create(
                    product=prod,
                    name=v_name,
                    defaults={
                        "price_cents": v_price,
                        "is_default": v_default,
                        "is_available": True,
                        "sort_order": idx,
                    },
                )
                if created:
                    variants_created += 1

        # 2. Ensure tailored ModifierGroup templates exist
        bread_grp = _upsert_group(
            "BREAD_SELECTION",
            "Choice of Bread / Roll",
            "SINGLE", True, 1, 1, 1,
            [
                ("French Hoagy Roll", 0, True),
                ("Warm Pita", 0, False),
                ("Toasted Garlic Brioche", 75, False),
            ],
        )
        bun_grp = _upsert_group(
            "BURGER_BUN_SELECTION",
            "Choice of Bun",
            "SINGLE", True, 1, 1, 1,
            [
                ("Toasted Sesame Bun", 0, True),
                ("Toasted Garlic Brioche", 75, False),
            ],
        )
        beef_dip_grp = _upsert_group(
            "ITALIAN_BEEF_STYLE",
            "Au Jus / Dip Style",
            "SINGLE", True, 1, 1, 2,
            [
                ("Wet (Ladle of Jus)", 0, True),
                ("Dipped (Full Roll Dip)", 0, False),
                ("Dry (Jus on Side)", 0, False),
            ],
        )
        peppers_grp = _upsert_group(
            "PEPPERS_TOPPINGS",
            "Peppers & Heat",
            "MULTI", False, 0, 3, 3,
            [
                ("Sweet Peppers", 0, True),
                ("Hot Giardiniera", 0, False),
                ("Grilled Jalapeños", 0, False),
                ("No Peppers", 0, False),
            ],
        )
        extras_grp = _upsert_group(
            "EXTRAS_PROTEIN_CHEESE",
            "Cheeses & Extra Protein",
            "MULTI", False, 0, 5, 4,
            [
                ("Provolone Cheese", 100, False),
                ("Melted Cheddar", 100, False),
                ("Caramelized Onions", 0, False),
                ("Extra Patty", 350, False),
                ("Extra Philly Meat", 350, False),
                ("Turkey Bacon", 249, False),
            ],
        )
        protein_grp = _upsert_group(
            "RICE_BOWL_PROTEIN",
            "Choice of Protein",
            "SINGLE", True, 1, 1, 1,
            [
                ("Grilled Chicken", 0, True),
                ("Philly Steak", 0, False),
                ("Gyro Meat", 0, False),
            ],
        )
        wing_sauce_grp = _upsert_group(
            "SAUCE_SELECTION",
            "Choice of Sauce / Glaze",
            "SINGLE", True, 1, 1, 1,
            [
                ("Chicago Mild Sauce", 0, True),
                ("House BBQ", 0, False),
                ("Buffalo Hot", 0, False),
                ("Lemon Pepper Seasoning", 0, False),
                ("Sweet Heat Glaze", 50, False),
            ],
        )
        fish_sauce_grp = _upsert_group(
            "FISH_SAUCE_SEASONING",
            "Fish Seasoning & Sauce",
            "MULTI", False, 0, 3, 1,
            [
                ("Tartar Sauce", 0, True),
                ("Hot Sauce", 0, False),
                ("Lemon Pepper Seasoning", 0, False),
                ("Cocktail Sauce", 0, False),
            ],
        )
        dressing_grp = _upsert_group(
            "SALAD_DRESSING",
            "Choice of Salad Dressing",
            "SINGLE", True, 1, 1, 1,
            [
                ("Ranch", 0, True),
                ("Greek Dressing", 0, False),
                ("Italian Vinaigrette", 0, False),
                ("French Dressing", 0, False),
                ("Oil & Vinegar", 0, False),
            ],
        )
        soda_flavor_grp = _upsert_group(
            "BEVERAGE_FLAVOR",
            "Drink Flavor Selection",
            "SINGLE", True, 1, 1, 1,
            [
                ("Pepsi", 0, True),
                ("Mountain Dew", 0, False),
                ("Starry", 0, False),
                ("Dr Pepper", 0, False),
                ("Crush Orange", 0, False),
            ],
        )

        # 3. Link modifier groups accurately per product category/type
        # First clear incorrect Bread links from non-roll items (Gyros Dinner, Hot Dogs, Burgers)
        for p in Product.objects.select_related("category").all():
            cat_slug = p.category.slug
            slug = p.slug or ""
            name_lower = p.name.lower()

            # Structured short_description + highlights population (preserve details!)
            updated_fields = []
            if not p.short_description:
                p.short_description = p.details or p.sub_category or p.category.name
                updated_fields.append("short_description")
            if not p.description:
                p.description = (
                    f"{p.name} — crafted fresh to order on Chicago's South Side using 100% halal beef and turkey (strictly no pork)."
                    if p.is_halal_certified
                    else f"{p.name} — prepared fresh to order."
                )
                updated_fields.append("description")
            if not p.highlights:
                hls = ["Made Fresh to Order"]
                if p.is_halal_certified:
                    hls.append("100% Halal Beef & Turkey — No Pork")
                if p.sub_category:
                    hls.append(p.sub_category)
                p.highlights = hls
                updated_fields.append("highlights")
            if updated_fields:
                p.save(update_fields=updated_fields)

            if cat_slug == "sandwiches":
                if "pita" in name_lower or "dinner" in name_lower or "hot dog" in name_lower or "polish" in name_lower:
                    bread_grp.products.remove(p)
                    ProductModifierSetting.objects.filter(product=p, modifier_group=bread_grp).delete()
                else:
                    _attach(p, bread_grp, 1)

                if "italian-beef" in slug:
                    _attach(p, beef_dip_grp, 2)

                if "fish" in name_lower or "catfish" in name_lower:
                    _attach(p, fish_sauce_grp, 3)
                else:
                    _attach(p, peppers_grp, 3)

                if "hot dog" not in name_lower:
                    _attach(p, extras_grp, 4)

            elif cat_slug == "burgers":
                bread_grp.products.remove(p)
                ProductModifierSetting.objects.filter(product=p, modifier_group=bread_grp).delete()
                _attach(p, bun_grp, 1)
                _attach(p, peppers_grp, 2)
                _attach(p, extras_grp, 3)

            elif cat_slug == "chicken":
                _attach(p, wing_sauce_grp, 1)

            elif cat_slug == "fish":
                _attach(p, fish_sauce_grp, 1)

            elif cat_slug == "bowls-salads":
                if "rice-bowl" in slug or "rice bowl" in name_lower:
                    _attach(p, protein_grp, 1)
                else:
                    _attach(p, dressing_grp, 1)

            elif cat_slug == "beverages":
                if any(k in name_lower for k in ("pop", "fountain")):
                    _attach(p, soda_flavor_grp, 1)

            # Sync existing M2M attachments into ProductModifierSetting cleanly
            for grp in p.modifier_groups.all():
                ProductModifierSetting.objects.get_or_create(
                    product=p,
                    modifier_group=grp,
                    defaults={"display_order": grp.sort_order},
                )

        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded {variants_created} variants and synced per-product modifier rules across {Product.objects.count()} products."
            )
        )
