from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework import status
from catalog.models import Category
from content.models import (
    SiteSettings,
    HomepageHero,
    HomepageAbout,
    HomepageCategoryCard,
    AnnouncementBanner,
)


class HomepageContentTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.cats = {}
        menu_defs = [
            ("sandwiches", "Hot Sandwiches", 1),
            ("burgers", "Burgers", 2),
            ("chicken", "Chicken & Wings", 3),
            ("fish", "Fish & Seafood", 4),
            ("bowls-salads", "Rice Bowls & Salads", 5),
            ("sides-extras", "Sides & Extras", 6),
            ("beverages", "Beverages & Shakes", 7),
        ]
        for slug, name, order in menu_defs:
            self.cats[slug] = Category.objects.create(slug=slug, name=name, sort_order=order)

        SiteSettings.objects.create()
        HomepageHero.objects.create(trust_pills=["100% Turkey & Beef", "Strictly No Pork"])
        HomepageAbout.objects.create(highlights=["7116 S Yates Blvd"])
        AnnouncementBanner.objects.create(title="South Side Special", message="Use WELCOME10 for 10% off!")

        # Seed all 8 independent homepage cards mapping onto the 7 preserved menu categories
        card_defs = [
            ("HOT", "SANDWICHES", "sandwiches", ""),
            ("SMASH", "BURGERS", "burgers", ""),
            ("FRIED", "CHICKEN", "chicken", "Legs & Thighs,Chicken Nuggets"),
            ("CRISPY", "SEAFOOD", "fish", ""),
            ("RICE", "BOWLS", "bowls-salads", "Rice Bowls"),
            ("CRISPY", "WINGS", "chicken", "Chicken Wings"),
            ("CRISPY", "FRIES", "sides-extras", "Sides"),
            ("THICK", "SHAKES", "beverages", "Hand-Spun Milkshakes"),
        ]
        for idx, (l1, l2, c_slug, sub) in enumerate(card_defs, start=1):
            HomepageCategoryCard.objects.create(
                title_line_1=l1,
                title_line_2=l2,
                full_name=f"{l1} {l2}",
                target_category=self.cats[c_slug],
                target_sub_category=sub,
                display_order=idx,
                is_visible=True,
            )

    def test_eight_homepage_cards_and_seven_menu_categories_remain_independent(self):
        menu_res = self.client.get("/api/catalog/categories/")
        self.assertEqual(menu_res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(menu_res.data), 7)

        hp_res = self.client.get("/api/content/homepage/")
        self.assertEqual(hp_res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(hp_res.data["homepageCategories"]), 8)
        self.assertEqual(hp_res.data["homepageCategories"][2]["nameLine2"], "CHICKEN")
        self.assertEqual(hp_res.data["homepageCategories"][5]["nameLine2"], "WINGS")
        self.assertEqual(hp_res.data["homepageCategories"][5]["targetSubCategory"], "Chicken Wings")

    def test_hiding_homepage_card_does_not_affect_menu_category(self):
        card = HomepageCategoryCard.objects.get(title_line_2="WINGS")
        card.is_visible = False
        card.save()

        hp_res = self.client.get("/api/catalog/homepage-categories/")
        self.assertEqual(len(hp_res.data), 7)

        menu_res = self.client.get("/api/catalog/categories/")
        self.assertEqual(len(menu_res.data), 7)

    def test_dynamic_tax_and_delivery_settings_from_site_settings_admin(self):
        from catalog.models import Product
        from django.contrib.auth import get_user_model
        from django.test import Client
        from django.urls import reverse

        prod = Product.objects.create(category=self.cats["sandwiches"], name="Dynamic Tax Sub", price_cents=1000)

        User = get_user_model()
        admin_user = User.objects.create_superuser(email="settingsadmin@hoagy.com", password="Pass1234!")
        web = Client()
        web.force_login(admin_user)

        site_obj = SiteSettings.objects.first()
        change_url = reverse("admin:content_sitesettings_change", args=[site_obj.id])
        admin_res = web.get(change_url)
        self.assertEqual(admin_res.status_code, 200)
        self.assertContains(admin_res, "Tax, Delivery Fee &amp; Radius")

        # Update tax to 8.50%, delivery fee to $5.50, and radius to 4.50 miles directly
        site_obj.tax_rate_percent = 8.50
        site_obj.local_delivery_fee_cents = 550
        site_obj.local_delivery_radius_miles = 4.50
        site_obj.save()

        cfg_res = self.client.get("/api/v1/payments/config/")
        self.assertEqual(cfg_res.status_code, 200)
        self.assertEqual(cfg_res.data["taxRatePercent"], 8.5)
        self.assertEqual(cfg_res.data["deliveryFee"], 5.5)
        self.assertEqual(cfg_res.data["deliveryRadiusMiles"], 4.5)

        calc_res = self.client.post("/api/cart/calculate/", {
            "fulfillmentType": "DELIVERY",
            "deliveryAddress": {"street": "7116 S Yates Blvd", "zipCode": "60649"},
            "items": [{"productId": prod.id, "quantity": 1}],
        }, format="json")
        self.assertEqual(calc_res.status_code, 200)
        self.assertEqual(calc_res.data["summary"]["taxRatePercentage"], 8.5)
        self.assertEqual(calc_res.data["summary"]["taxCents"], 85)
        self.assertEqual(calc_res.data["summary"]["deliveryFeeCents"], 550)
        self.assertEqual(calc_res.data["maxAllowedMiles"], 4.5)
