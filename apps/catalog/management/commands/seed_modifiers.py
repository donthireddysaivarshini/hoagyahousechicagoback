from django.core.management.base import BaseCommand
from catalog.models import Category, Product, ModifierGroup, ModifierOption


class Command(BaseCommand):
    help = "Seed modifier groups (Bread, Peppers, Extras, Sauces, Sides) and associate with menu items"

    def handle(self, *args, **options):
        self.stdout.write("Configuring Hoagy House dynamic modifier groups...")

        # -------------------------------------------------------------
        # 1. Bread Selection (Required, Single Selection)
        # -------------------------------------------------------------
        bread_group, _ = ModifierGroup.objects.get_or_create(
            internal_name="BREAD_SELECTION",
            defaults={
                "name": "Choice of Bread / Roll",
                "selection_type": "SINGLE",
                "is_required": True,
                "min_required": 1,
                "max_allowed": 1,
                "sort_order": 1,
            }
        )
        bread_options = [
            ("French Hoagy Roll", 0, 1),
            ("Warm Pita", 0, 2),
            ("Toasted Garlic Brioche", 75, 3),  # +$0.75
        ]
        for name, price, order in bread_options:
            ModifierOption.objects.update_or_create(
                modifier_group=bread_group,
                name=name,
                defaults={"price_cents": price, "sort_order": order, "is_available": True}
            )

        # -------------------------------------------------------------
        # 2. Peppers & Toppings (Optional, Multi Selection)
        # -------------------------------------------------------------
        peppers_group, _ = ModifierGroup.objects.get_or_create(
            internal_name="PEPPERS_TOPPINGS",
            defaults={
                "name": "Peppers & Giardiniera",
                "selection_type": "MULTI",
                "is_required": False,
                "min_required": 0,
                "max_allowed": 3,
                "sort_order": 2,
            }
        )
        peppers_options = [
            ("Sweet Peppers", 0, 1),
            ("Hot Giardiniera", 0, 2),
            ("Grilled Jalapeños", 0, 3),
        ]
        for name, price, order in peppers_options:
            ModifierOption.objects.update_or_create(
                modifier_group=peppers_group,
                name=name,
                defaults={"price_cents": price, "sort_order": order, "is_available": True}
            )

        # -------------------------------------------------------------
        # 3. Extra Meats & Cheeses (Optional, Multi Selection with add-on pricing)
        # -------------------------------------------------------------
        extras_group, _ = ModifierGroup.objects.get_or_create(
            internal_name="EXTRAS_PROTEIN_CHEESE",
            defaults={
                "name": "Extras & Add-ons",
                "selection_type": "MULTI",
                "is_required": False,
                "min_required": 0,
                "max_allowed": 5,
                "sort_order": 3,
            }
        )
        extras_options = [
            ("Provolone Cheese (+$1.00)", 100, 1),
            ("Melted Cheddar (+$1.00)", 100, 2),
            ("Extra Angus Patty (+$3.50)", 350, 3),
            ("Extra Philly Meat (+$3.50)", 350, 4),
        ]
        for name, price, order in extras_options:
            ModifierOption.objects.update_or_create(
                modifier_group=extras_group,
                name=name,
                defaults={"price_cents": price, "sort_order": order, "is_available": True}
            )

        # -------------------------------------------------------------
        # 4. Sauce Selection (For Chicken & Fish dinners)
        # -------------------------------------------------------------
        sauce_group, _ = ModifierGroup.objects.get_or_create(
            internal_name="SAUCE_SELECTION",
            defaults={
                "name": "Choice of Sauce",
                "selection_type": "SINGLE",
                "is_required": True,
                "min_required": 1,
                "max_allowed": 1,
                "sort_order": 4,
            }
        )
        sauce_options = [
            ("House Mild BBQ", 0, 1),
            ("Tangy Buffalo", 0, 2),
            ("Homemade Tartar Sauce", 0, 3),
            ("Sweet Heat Glaze", 50, 4),  # +$0.50
        ]
        for name, price, order in sauce_options:
            ModifierOption.objects.update_or_create(
                modifier_group=sauce_group,
                name=name,
                defaults={"price_cents": price, "sort_order": order, "is_available": True}
            )

        # -------------------------------------------------------------
        # 5. Side Selection (For Chicken & Fish dinners)
        # -------------------------------------------------------------
        side_group, _ = ModifierGroup.objects.get_or_create(
            internal_name="SIDE_SELECTION",
            defaults={
                "name": "Choice of Side",
                "selection_type": "SINGLE",
                "is_required": True,
                "min_required": 1,
                "max_allowed": 1,
                "sort_order": 5,
            }
        )
        side_options = [
            ("Golden Shoestring Fries", 0, 1),
            ("Crispy Onion Rings", 100, 2),  # +$1.00
            ("Golden Fried Okra", 100, 3),   # +$1.00
        ]
        for name, price, order in side_options:
            ModifierOption.objects.update_or_create(
                modifier_group=side_group,
                name=name,
                defaults={"price_cents": price, "sort_order": order, "is_available": True}
            )

        # -------------------------------------------------------------
        # Associate groups with appropriate categories
        # -------------------------------------------------------------
        # Sandwiches & Burgers get: Bread, Peppers, Extras
        sandwich_burger_products = Product.objects.filter(
            category__slug__in=["sandwiches", "burgers"]
        )
        for p in sandwich_burger_products:
            p.modifier_groups.add(bread_group, peppers_group, extras_group)
        self.stdout.write(f"Linked Bread, Peppers & Extras to {sandwich_burger_products.count()} sandwiches & burgers.")

        # Chicken & Fish get: Sauce & Side
        chicken_fish_products = Product.objects.filter(
            category__slug__in=["chicken", "fish"]
        )
        for p in chicken_fish_products:
            p.modifier_groups.add(sauce_group, side_group)
        self.stdout.write(f"Linked Sauce & Side to {chicken_fish_products.count()} chicken & fish items.")

        self.stdout.write(self.style.SUCCESS("Successfully seeded all food modifier groups and options!"))
