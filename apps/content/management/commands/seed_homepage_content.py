import shutil
from pathlib import Path
from django.conf import settings
from django.core.management.base import BaseCommand
from catalog.models import Category
from content.models import (
    SiteSettings,
    HomepageHero,
    HomepageAbout,
    HomepageCategoryCard,
)

DOORDASH_DEFAULT = (
    "https://www.doordash.com/store/hoagy-house-chicago-132473/122833947/"
)

INITIAL_CARDS = [
    {
        "title_line_1": "HOT",
        "title_line_2": "SANDWICHES",
        "full_name": "Hot Sandwiches & Philly Steaks",
        "category_slug": "sandwiches",
        "target_sub_category": "",
        "legacy_image": "images/categories/italian-beef-sandwich.webp",
        "particles": [
            {"id": "p1", "type": "img", "src": "images/particles/jalapeno.webp", "top": "36%", "right": "6%", "size": "clamp(32px, 3.5vw, 42px)", "rotate": 24, "floatAnim": "featFloat1", "duration": "5.5s", "delay": "0s"},
            {"id": "p2", "type": "img", "src": "images/particles/onion.webp", "top": "42%", "left": "5%", "size": "clamp(30px, 3.2vw, 40px)", "rotate": -18, "floatAnim": "featFloat2", "duration": "6.2s", "delay": "0.8s"},
            {"id": "p3", "type": "img", "src": "images/particles/tomato.webp", "top": "72%", "right": "8%", "size": "clamp(26px, 2.8vw, 34px)", "rotate": 32, "floatAnim": "featFloat1", "duration": "5s", "delay": "1.4s"},
            {"id": "p4", "type": "spark", "top": "30%", "left": "14%", "size": "9px", "floatAnim": "featSparkPulse", "duration": "3s", "delay": "0.2s"},
        ],
    },
    {
        "title_line_1": "SMASH",
        "title_line_2": "BURGERS",
        "full_name": "Fresh Smash Burgers",
        "category_slug": "burgers",
        "target_sub_category": "",
        "legacy_image": "images/categories/signature-cheeseburger.webp",
        "particles": [
            {"id": "p1", "type": "img", "src": "images/particles/pickle.webp", "top": "35%", "left": "6%", "size": "clamp(32px, 3.5vw, 42px)", "rotate": -15, "floatAnim": "featFloat2", "duration": "6s", "delay": "0.3s"},
            {"id": "p2", "type": "img", "src": "images/particles/tomato.webp", "top": "40%", "right": "5%", "size": "clamp(32px, 3.5vw, 42px)", "rotate": 20, "floatAnim": "featFloat1", "duration": "5.6s", "delay": "0.9s"},
            {"id": "p3", "type": "img", "src": "images/particles/lettuce.webp", "top": "70%", "left": "7%", "size": "clamp(28px, 3vw, 38px)", "rotate": -24, "floatAnim": "featFloat2", "duration": "6.8s", "delay": "1.5s"},
            {"id": "p4", "type": "spark", "top": "31%", "right": "12%", "size": "10px", "floatAnim": "featSparkPulse", "duration": "3.2s", "delay": "0.5s"},
        ],
    },
    {
        "title_line_1": "FRIED",
        "title_line_2": "CHICKEN",
        "full_name": "Crispy Fried Chicken",
        "category_slug": "chicken",
        "target_sub_category": "Legs & Thighs,Chicken Nuggets",
        "legacy_image": "images/categories/crispy-chicken-wings.webp",
        "particles": [
            {"id": "p1", "type": "img", "src": "images/categories/golden-chicken-bites.webp", "top": "35%", "right": "7%", "size": "clamp(32px, 3.5vw, 44px)", "rotate": 20, "floatAnim": "featFloat1", "duration": "5.2s", "delay": "0.2s"},
            {"id": "p2", "type": "img", "src": "images/particles/jalapeno.webp", "top": "42%", "left": "5%", "size": "clamp(32px, 3.5vw, 42px)", "rotate": -20, "floatAnim": "featFloat2", "duration": "6.4s", "delay": "0.7s"},
            {"id": "p3", "type": "img", "src": "images/particles/pickle.webp", "top": "72%", "left": "9%", "size": "clamp(26px, 2.8vw, 34px)", "rotate": -32, "floatAnim": "featFloat1", "duration": "5.8s", "delay": "1.3s"},
            {"id": "p4", "type": "spark", "top": "33%", "left": "12%", "size": "9px", "floatAnim": "featSparkPulse", "duration": "2.8s", "delay": "0.4s"},
        ],
    },
    {
        "title_line_1": "CRISPY",
        "title_line_2": "SEAFOOD",
        "full_name": "Catfish & Jumbo Shrimp",
        "category_slug": "fish",
        "target_sub_category": "",
        "legacy_image": "images/categories/shrimp-fries-basket.webp",
        "particles": [
            {"id": "p1", "type": "img", "src": "images/particles/lettuce.webp", "top": "36%", "left": "6%", "size": "clamp(32px, 3.5vw, 42px)", "rotate": -25, "floatAnim": "featFloat2", "duration": "6.5s", "delay": "0.1s"},
            {"id": "p2", "type": "img", "src": "images/particles/pickle.webp", "top": "42%", "right": "6%", "size": "clamp(30px, 3.2vw, 40px)", "rotate": 25, "floatAnim": "featFloat1", "duration": "5.4s", "delay": "0.8s"},
            {"id": "p3", "type": "img", "src": "images/particles/onion.webp", "top": "70%", "right": "8%", "size": "clamp(28px, 3vw, 38px)", "rotate": -15, "floatAnim": "featFloat2", "duration": "6s", "delay": "1.4s"},
            {"id": "p4", "type": "spark", "top": "32%", "right": "14%", "size": "9px", "floatAnim": "featSparkPulse", "duration": "3s", "delay": "0.6s"},
        ],
    },
    {
        "title_line_1": "RICE",
        "title_line_2": "BOWLS",
        "full_name": "Flame-Grilled Rice Bowls",
        "category_slug": "bowls-salads",
        "target_sub_category": "Rice Bowls",
        "legacy_image": "images/categories/chicken-rice-bowl.webp",
        "particles": [
            {"id": "p1", "type": "img", "src": "images/particles/onion.webp", "top": "35%", "right": "6%", "size": "clamp(30px, 3.2vw, 40px)", "rotate": 22, "floatAnim": "featFloat1", "duration": "5.8s", "delay": "0.3s"},
            {"id": "p2", "type": "img", "src": "images/particles/jalapeno.webp", "top": "42%", "left": "5%", "size": "clamp(32px, 3.5vw, 42px)", "rotate": -22, "floatAnim": "featFloat2", "duration": "6.2s", "delay": "0.9s"},
            {"id": "p3", "type": "img", "src": "images/particles/tomato.webp", "top": "72%", "right": "8%", "size": "clamp(28px, 3vw, 38px)", "rotate": 18, "floatAnim": "featFloat1", "duration": "5.5s", "delay": "1.5s"},
            {"id": "p4", "type": "spark", "top": "31%", "left": "14%", "size": "9px", "floatAnim": "featSparkPulse", "duration": "3.4s", "delay": "0.4s"},
        ],
    },
    {
        "title_line_1": "CRISPY",
        "title_line_2": "WINGS",
        "full_name": "Hot & Crispy Wings",
        "category_slug": "chicken",
        "target_sub_category": "Chicken Wings",
        "legacy_image": "images/categories/golden-chicken-bites.webp",
        "particles": [
            {"id": "p1", "type": "img", "src": "images/categories/golden-chicken-bites.webp", "top": "34%", "left": "6%", "size": "clamp(30px, 3.2vw, 42px)", "rotate": -20, "floatAnim": "featFloat2", "duration": "5.6s", "delay": "0.2s"},
            {"id": "p2", "type": "img", "src": "images/particles/jalapeno.webp", "top": "40%", "right": "6%", "size": "clamp(32px, 3.5vw, 42px)", "rotate": 19, "floatAnim": "featFloat1", "duration": "6.2s", "delay": "0.7s"},
            {"id": "p3", "type": "img", "src": "images/particles/onion.webp", "top": "68%", "left": "8%", "size": "clamp(28px, 3vw, 38px)", "rotate": 28, "floatAnim": "featFloat2", "duration": "5.9s", "delay": "1.3s"},
            {"id": "p4", "type": "spark", "top": "30%", "right": "12%", "size": "10px", "floatAnim": "featSparkPulse", "duration": "3s", "delay": "0.5s"},
        ],
    },
    {
        "title_line_1": "CRISPY",
        "title_line_2": "FRIES",
        "full_name": "Golden Shoestring Fries",
        "category_slug": "sides-extras",
        "target_sub_category": "Sides",
        "legacy_image": "images/categories/shoestring-fries.webp",
        "particles": [
            {"id": "p1", "type": "img", "src": "images/particles/onion.webp", "top": "34%", "right": "6%", "size": "clamp(32px, 3.5vw, 42px)", "rotate": 24, "floatAnim": "featFloat1", "duration": "6s", "delay": "0.1s"},
            {"id": "p2", "type": "img", "src": "images/particles/pickle.webp", "top": "42%", "left": "5%", "size": "clamp(30px, 3.2vw, 40px)", "rotate": -20, "floatAnim": "featFloat2", "duration": "5.4s", "delay": "0.6s"},
            {"id": "p3", "type": "img", "src": "images/particles/jalapeno.webp", "top": "68%", "right": "9%", "size": "clamp(30px, 3.2vw, 40px)", "rotate": -28, "floatAnim": "featFloat1", "duration": "6.6s", "delay": "1.2s"},
            {"id": "p4", "type": "spark", "top": "31%", "left": "12%", "size": "9px", "floatAnim": "featSparkPulse", "duration": "3.2s", "delay": "0.3s"},
        ],
    },
    {
        "title_line_1": "THICK",
        "title_line_2": "SHAKES",
        "full_name": "Hand-Spun Milkshakes",
        "category_slug": "beverages",
        "target_sub_category": "Hand-Spun Milkshakes",
        "legacy_image": "images/categories/chocolate-milkshake.webp",
        "particles": [
            {"id": "p1", "type": "spark", "top": "32%", "left": "10%", "size": "11px", "floatAnim": "featSparkPulse", "duration": "2.8s", "delay": "0s"},
            {"id": "p2", "type": "spark", "top": "38%", "right": "9%", "size": "10px", "floatAnim": "featSparkPulse", "duration": "3.2s", "delay": "0.5s"},
            {"id": "p3", "type": "spark", "top": "54%", "left": "7%", "size": "12px", "floatAnim": "featSparkPulse", "duration": "3s", "delay": "1.0s"},
            {"id": "p4", "type": "spark", "top": "68%", "right": "10%", "size": "9px", "floatAnim": "featSparkPulse", "duration": "2.6s", "delay": "1.5s"},
            {"id": "p5", "type": "spark", "top": "76%", "left": "12%", "size": "11px", "floatAnim": "featSparkPulse", "duration": "3.4s", "delay": "0.8s"},
        ],
    },
]


def _copy_asset(public_dir: Path, media_root: Path, rel_src: str, dest_folder: str) -> str:
    if not public_dir.exists() or not rel_src:
        return ""
    src = (public_dir / rel_src.lstrip("/")).resolve()
    if src.exists() and src.is_file():
        (media_root / dest_folder).mkdir(parents=True, exist_ok=True)
        safe_name = src.name.replace(" ", "_").lower()
        dest_rel = f"{dest_folder}/{safe_name}"
        dest = media_root / dest_rel
        if not dest.exists():
            shutil.copy2(src, dest)
        return dest_rel
    return ""


class Command(BaseCommand):
    help = "Idempotently seeds Homepage CMS records and the 8 independent HomepageCategoryCard rows."

    def handle(self, *args, **options):
        public_dir = (Path(settings.BASE_DIR).parent / "HoagyHouseChicago" / "public").resolve()
        media_root = Path(settings.MEDIA_ROOT).resolve()

        if not SiteSettings.objects.exists():
            SiteSettings.objects.create(doordash_url=DOORDASH_DEFAULT)

        if not HomepageHero.objects.exists():
            hero_rel = _copy_asset(public_dir, media_root, "images/italian-beef-sandwich.webp", "homepage")
            hero = HomepageHero.objects.create(
                trust_pills=["100% Turkey & Beef", "Strictly No Pork", "Made Fresh to Order"],
            )
            if hero_rel:
                hero.hero_image.name = hero_rel
                hero.save(update_fields=["hero_image"])

        if not HomepageAbout.objects.exists():
            about_rel = _copy_asset(public_dir, media_root, "products/Hoagy House Cheesesteak Feast.webp", "homepage")
            about = HomepageAbout.objects.create(
                highlights=["7116 S Yates Blvd", "100% Turkey & Beef", "No Pork", "Dine In & Carry Out", "Late Night Fri–Sat"],
            )
            if about_rel:
                about.about_image.name = about_rel
                about.save(update_fields=["about_image"])

        created_cards = 0
        if HomepageCategoryCard.objects.count() == 0:
            for idx, item in enumerate(INITIAL_CARDS, start=1):
                cat = Category.objects.filter(slug=item["category_slug"]).first()
                if not cat:
                    continue
                card_img_rel = _copy_asset(public_dir, media_root, item["legacy_image"], "categories")
                card = HomepageCategoryCard.objects.create(
                    title_line_1=item["title_line_1"],
                    title_line_2=item["title_line_2"],
                    full_name=item["full_name"],
                    target_category=cat,
                    target_sub_category=item["target_sub_category"],
                    legacy_image=item["legacy_image"],
                    particles_json=item["particles"],
                    display_order=idx,
                    is_visible=True,
                )
                if card_img_rel:
                    card.image.name = card_img_rel
                    card.save(update_fields=["image"])
                created_cards += 1

        self.stdout.write(self.style.SUCCESS(f"Homepage CMS seeded (8-card grid created: {created_cards})"))
