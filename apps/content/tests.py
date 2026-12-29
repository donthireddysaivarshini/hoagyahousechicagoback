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

    def test_homepage_content_includes_dynamic_login_banner_image(self):
        hp_res = self.client.get("/api/content/homepage/")
        self.assertEqual(hp_res.status_code, status.HTTP_200_OK)
        self.assertEqual(
            hp_res.data["siteSettings"]["loginBannerImageUrl"],
            "images/hoagy_house_storefront.webp",
        )

    def test_dynamic_deals_subcategories_and_items_api_and_admin(self):
        from datetime import timedelta
        from django.utils import timezone
        from cart.models import Coupon
        from catalog.models import Product
        from content.models import DealCategory, DealItem

        coupon = Coupon.objects.create(code="DEAL10", discount_type="PERCENTAGE", discount_value=10.0)
        prod = Product.objects.create(
            category=self.cats["sandwiches"],
            name="Combo Philly Steak",
            price_cents=1299,
        )
        pct_sub = DealCategory.objects.create(name="10% Offer", badge_text="SAVE 10%", sort_order=1)
        combo_sub = DealCategory.objects.create(name="Combo Offers", badge_text="VALUE", sort_order=2)

        active_pct = DealItem.objects.create(
            deal_category=pct_sub,
            title="10% Off All Sandwiches",
            deal_type="PERCENT_OFF",
            discount_badge="10% OFF",
            coupon=coupon,
            target_category=self.cats["sandwiches"],
            is_featured=True,
        )
        combo_deal = DealItem.objects.create(
            deal_category=combo_sub,
            title="Philly Combo Special",
            deal_type="COMBO",
            discount_badge="$12.99 COMBO",
            deal_price_cents=1299,
            original_price_cents=1599,
            linked_product=prod,
        )
        # Expired deal should not be returned by public API
        DealItem.objects.create(
            deal_category=combo_sub,
            title="Expired Deal",
            deal_type="CUSTOM",
            valid_until=timezone.now() - timedelta(days=1),
        )

        res = self.client.get("/api/content/deals/")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(res.data["categories"]), 2)
        self.assertEqual(len(res.data["deals"]), 2)
        self.assertEqual(res.data["deals"][0]["id"], active_pct.id)
        self.assertEqual(res.data["deals"][0]["promoCode"], "DEAL10")
        self.assertEqual(res.data["deals"][1]["id"], combo_deal.id)
        self.assertEqual(res.data["deals"][1]["dealPrice"], "$12.99")
        self.assertEqual(res.data["deals"][1]["originalPrice"], "$15.99")

        # Filter by dynamic sub-category slug
        filtered = self.client.get(f"/api/content/deals/?category={combo_sub.slug}")
        self.assertEqual(filtered.status_code, status.HTTP_200_OK)
        self.assertEqual(len(filtered.data["deals"]), 1)
        self.assertEqual(filtered.data["deals"][0]["title"], "Philly Combo Special")

    def test_full_sections_crud_end_to_end(self):
        from catalog.models import ModifierGroup, ModifierOption, Product, ProductVariant
        from cart.models import Coupon
        from loyalty.models import LoyaltyReward, LoyaltySettings
        from loyalty.services import LoyaltyService
        from django.contrib.auth import get_user_model

        User = get_user_model()
        admin_user = User.objects.create_superuser(email="crud_admin@hoagy.com", password="Pass1234!")
        customer = User.objects.create_user(email="crud_cust@hoagy.com", password="Pass1234!", full_name="CRUD Fan")

        # 1. Menu Category CRUD
        cat = Category.objects.create(slug="test-crud", name="Test Category", sort_order=99, show_on_menu=True)
        cat_res = self.client.get("/api/catalog/categories/")
        self.assertTrue(any(c["slug"] == "test-crud" for c in cat_res.data))
        cat.name = "Updated Test Category"
        cat.show_on_menu = False
        cat.save()
        self.assertFalse(any(c["slug"] == "test-crud" for c in self.client.get("/api/catalog/categories/").data))
        cat.show_on_menu = True
        cat.save()

        # 2. Product + Variant + ModifierGroup + ModifierOption CRUD
        prod = Product.objects.create(category=cat, name="CRUD Philly", price_cents=999, is_in_stock=True)
        var = ProductVariant.objects.create(product=prod, name="12 Inch", price_cents=1499, is_default=True)
        grp = ModifierGroup.objects.create(name="CRUD Cheese", selection_type="SINGLE", is_required=True)
        opt = ModifierOption.objects.create(modifier_group=grp, name="Provolone", price_cents=150)
        prod.modifier_groups.add(grp)

        prod_res = self.client.get(f"/api/catalog/products/{prod.slug}/")
        self.assertEqual(prod_res.status_code, 200)
        self.assertEqual(prod_res.data["formattedPrice"] if "formattedPrice" in prod_res.data else prod_res.data["price"], "$9.99")
        self.assertEqual(prod_res.data["variants"][0]["name"], "12 Inch")
        self.assertEqual(prod_res.data["modifierGroups"][0]["options"][0]["name"], "Provolone")

        prod.price_cents = 1099
        prod.save()
        prod.refresh_from_db()
        self.assertEqual(prod.price_str, "$10.99")
        prod.is_in_stock = False
        prod.save()
        self.assertFalse(any(p["id"] == prod.id for p in self.client.get("/api/catalog/products/").data))
        prod.is_in_stock = True
        prod.save()

        # 3. Homepage Category Card CRUD (links visual card -> Catalog Category)
        hp_card = HomepageCategoryCard.objects.create(
            title_line_1="TEST",
            title_line_2="SPECIALS",
            full_name="Test Category Specials",
            target_category=cat,
            display_order=9,
            is_visible=True,
        )
        hp_res = self.client.get("/api/content/homepage/")
        self.assertTrue(any(c["id"] == "test-crud" and c["fullName"] == "Test Category Specials" for c in hp_res.data["homepageCategories"]))
        hp_card.title_line_2 = "EDITED"
        hp_card.save()
        self.assertTrue(any(c["nameLine2"] == "EDITED" for c in self.client.get("/api/content/homepage/").data["homepageCategories"]))
        hp_card.delete()

        # 4. Deal Sub-Category, Deal Item & Coupon CRUD
        from decimal import Decimal
        from content.models import DealCategory, DealItem

        cp = Coupon.objects.create(code="CRUD20", discount_type="PERCENTAGE", discount_value=Decimal("20.00"))
        dc = DealCategory.objects.create(name="CRUD Deals", sort_order=10)
        di = DealItem.objects.create(deal_category=dc, title="20% Off Test", deal_type="PERCENTAGE", coupon=cp, target_category=cat)
        self.assertTrue(any(d["promoCode"] == "CRUD20" for d in self.client.get("/api/content/deals/").data["deals"]))
        di.title = "Updated 20% Off Test"
        di.save()
        self.assertTrue(any(d["title"] == "Updated 20% Off Test" for d in self.client.get("/api/content/deals/").data["deals"]))
        di.delete()
        dc.delete()
        cp.delete()

        # 5. Loyalty Settings & Reward CRUD
        lcfg = LoyaltySettings.get_active_config()
        rw = LoyaltyReward.objects.create(name="Free CRUD Sub", product=prod, variant=var, points_required=800, is_active=True)
        self.assertTrue(any(r["name"] == "Free CRUD Sub" for r in self.client.get("/api/loyalty/config/").data["rewards"]))
        rw.points_required = 750
        rw.save()
        self.assertTrue(any(r["pointsRequired"] == 750 for r in self.client.get("/api/loyalty/config/").data["rewards"]))
        LoyaltyService.adjust_points_by_admin(customer, 300, "CRUD audit check", admin_user=admin_user)
        self.assertEqual(LoyaltyService.get_or_create_account(customer).current_balance, 300)
        rw.delete()

        # 6. SavedAddress & ApplicationOrder Lifecycle CRUD (Auth + Admin)
        self.client.force_authenticate(user=customer)
        addr_create = self.client.post("/api/auth/addresses/", {
            "label": "Home",
            "street_address": "7116 S Yates Blvd",
            "city": "Chicago",
            "state": "IL",
            "postal_code": "60649",
        }, format="json")
        self.assertEqual(addr_create.status_code, 201)
        addr_id = addr_create.data["id"]
        self.assertEqual(self.client.patch(f"/api/auth/addresses/{addr_id}/", {"label": "South Shore"}, format="json").data["label"], "South Shore")

        order_create = self.client.post("/api/cart/checkout-order/", {
            "customer": {"fullName": "CRUD Fan", "email": customer.email, "phone": "7738912416"},
            "fulfillmentType": "PICKUP",
            "items": [{"productId": prod.id, "variantId": var.id, "modifierIds": [opt.id], "quantity": 1}],
        }, format="json")
        self.assertEqual(order_create.status_code, 201)
        order_num = order_create.data["orderNumber"]

        self.client.force_authenticate(user=admin_user)
        trans_res = self.client.post(f"/api/orders/{order_num}/transition/", {"status": "PREPARING"}, format="json")
        self.assertEqual(trans_res.status_code, 200)
        self.assertEqual(trans_res.data["status"], "PREPARING")

        self.client.force_authenticate(user=customer)
        hist_res = self.client.get("/api/orders/history/")
        self.assertTrue(any(o["orderId"] == order_num and o["status"] == "PREPARING" for o in hist_res.data))
        self.assertEqual(self.client.delete(f"/api/auth/addresses/{addr_id}/").status_code, 204)

        # Clean up catalog CRUD objects
        opt.delete()
        grp.delete()
        var.delete()
        prod.delete()
        cat.delete()
        self.assertFalse(Category.objects.filter(slug="test-crud").exists())
