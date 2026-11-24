import json
from pathlib import Path
from django.core.management.base import BaseCommand
from catalog.models import Category, Product


class Command(BaseCommand):
    help = "Seed database with Hoagy House Chicago menu items and categories from existing JSON files"

    def handle(self, *args, **options):
        # __file__ is in backend/apps/catalog/management/commands/seed_menu.py
        # parents[4] is backend, parents[5] is workspace root
        workspace_root = Path(__file__).resolve().parents[5]
        data_dir = workspace_root / "HoagyHouseChicago" / "src" / "data"

        categories_file = data_dir / "categories.json"
        items_file = data_dir / "items.json"

        if not categories_file.exists() or not items_file.exists():
            self.stderr.write(self.style.ERROR(f"Data files not found in {data_dir}"))
            return

        with open(categories_file, "r", encoding="utf-8") as f:
            categories_data = json.load(f)

        with open(items_file, "r", encoding="utf-8") as f:
            items_data = json.load(f)

        self.stdout.write(f"Seeding {len(categories_data)} categories...")
        cat_map = {}
        sort_order = 0
        for cat in categories_data:
            cat_id = cat.get("id")
            if cat_id == "all":
                continue  # 'all' is a virtual category in UI
            sort_order += 1
            category_obj, created = Category.objects.update_or_create(
                slug=cat_id,
                defaults={
                    "name": cat.get("name", cat_id.title()),
                    "icon": cat.get("icon", ""),
                    "sort_order": sort_order,
                    "is_active": True,
                },
            )
            cat_map[cat_id] = category_obj

        self.stdout.write(f"Seeding {len(items_data)} items...")
        created_count = 0
        updated_count = 0

        for item in items_data:
            cat_slug = item.get("category", "sandwiches")
            category_obj = cat_map.get(cat_slug)
            if not category_obj:
                # Fallback to create category if missing
                category_obj, _ = Category.objects.get_or_create(
                    slug=cat_slug, defaults={"name": cat_slug.replace("-", " ").title()}
                )
                cat_map[cat_slug] = category_obj

            numeric_price = float(item.get("numericPrice", 0.0))
            price_cents = int(round(numeric_price * 100))

            product_obj, created = Product.objects.update_or_create(
                name=item.get("name"),
                category=category_obj,
                defaults={
                    "sub_category": item.get("subCategory", ""),
                    "details": item.get("details", ""),
                    "price_str": item.get("price", f"${numeric_price:.2f}"),
                    "price_cents": price_cents,
                    "img": item.get("img", ""),
                    "is_in_stock": True,
                },
            )
            if created:
                created_count += 1
            else:
                updated_count += 1

        from django.core.management import call_command
        self.stdout.write("Configuring modifier groups...")
        call_command("seed_modifiers")

        self.stdout.write(
            self.style.SUCCESS(
                f"Successfully seeded {len(cat_map)} categories and {created_count + updated_count} items ({created_count} created, {updated_count} updated)!"
            )
        )
