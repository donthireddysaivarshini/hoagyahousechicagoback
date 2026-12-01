import shutil
from pathlib import Path
from django.conf import settings
from django.core.management.base import BaseCommand
from catalog.models import Category, Product, ProductImage


class Command(BaseCommand):
    help = "Idempotently migrates existing frontend static product/category images into backend/media/."

    def handle(self, *args, **options):
        public_dir = (Path(settings.BASE_DIR).parent / "HoagyHouseChicago" / "public").resolve()
        media_root = Path(settings.MEDIA_ROOT).resolve()
        (media_root / "categories").mkdir(parents=True, exist_ok=True)
        (media_root / "products").mkdir(parents=True, exist_ok=True)

        if not public_dir.exists():
            self.stdout.write(self.style.WARNING(f"Public dir not found: {public_dir}"))
            return

        cat_synced = 0
        for cat in Category.objects.all():
            if cat.image or not cat.icon:
                continue
            src = (public_dir / cat.icon.lstrip("/")).resolve()
            if src.exists() and src.is_file():
                safe_name = src.name.replace(" ", "_").lower()
                dest_rel = f"categories/{safe_name}"
                dest = media_root / dest_rel
                if not dest.exists():
                    shutil.copy2(src, dest)
                cat.image.name = dest_rel
                cat.save(update_fields=["image"])
                cat_synced += 1

        prod_synced = 0
        for prod in Product.objects.all():
            if prod.image or not prod.img:
                continue
            src = (public_dir / prod.img.lstrip("/")).resolve()
            if src.exists() and src.is_file():
                safe_name = src.name.replace(" ", "_").lower()
                dest_rel = f"products/{safe_name}"
                dest = media_root / dest_rel
                if not dest.exists():
                    shutil.copy2(src, dest)
                prod.image.name = dest_rel
                prod.save(update_fields=["image", "updated_at"])
                if not prod.images.exists():
                    ProductImage.objects.create(
                        product=prod,
                        image=dest_rel,
                        alt_text=prod.name,
                        is_primary=True,
                        sort_order=0,
                    )
                prod_synced += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Synced {cat_synced} categories and {prod_synced} products into {media_root}"
            )
        )
