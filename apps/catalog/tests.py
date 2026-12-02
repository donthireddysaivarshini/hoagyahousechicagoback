from io import BytesIO
from PIL import Image
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from rest_framework.test import APIClient
from rest_framework import status
from catalog.models import Category, Product, ProductImage, ModifierGroup, ModifierOption
from catalog.validators import validate_image_file
import tempfile


def _make_test_image_bytes(fmt="WEBP"):
    buf = BytesIO()
    img = Image.new("RGB", (40, 40), color=(255, 184, 52))
    img.save(buf, format=fmt)
    return buf.getvalue()


class CatalogModelTests(TestCase):
    def setUp(self):
        self.category = Category.objects.create(
            name="Sandwiches",
            slug="sandwiches",
            sort_order=1
        )
        self.product = Product.objects.create(
            category=self.category,
            name="Famous Chicago Sweet Steak",
            price_cents=1199,
            sub_category="Signature Hoagies",
            details="Ribeye steak, sweet sauce, grilled onions",
            is_in_stock=True
        )

    def test_product_price_and_slug(self):
        self.assertEqual(self.product.numeric_price, 11.99)
        self.assertEqual(self.product.price_str, "$11.99")
        self.assertTrue(self.product.slug.startswith("famous-chicago-sweet-steak"))

    def test_category_item_count(self):
        self.assertEqual(self.category.item_count, 1)
        # Mark item 86 (out of stock)
        self.product.is_in_stock = False
        self.product.save()
        self.assertEqual(self.category.item_count, 0)

    def test_modifier_group_and_options(self):
        bread_group = ModifierGroup.objects.create(
            name="Choice of Bread / Roll",
            internal_name="BREAD",
            selection_type="SINGLE",
            is_required=True,
            min_required=1,
            max_allowed=1
        )
        opt1 = ModifierOption.objects.create(
            modifier_group=bread_group,
            name="French Hoagy Roll",
            price_cents=0
        )
        opt2 = ModifierOption.objects.create(
            modifier_group=bread_group,
            name="Toasted Garlic Brioche",
            price_cents=75
        )
        self.product.modifier_groups.add(bread_group)

        self.assertEqual(bread_group.options_count, 2)
        self.assertEqual(opt1.price_adjustment, 0.0)
        self.assertEqual(opt2.price_adjustment, 0.75)
        self.assertIn(bread_group, self.product.modifier_groups.all())


class CatalogAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.category = Category.objects.create(
            name="Burgers",
            slug="burgers",
            sort_order=2
        )
        self.product_active = Product.objects.create(
            category=self.category,
            name="Double Angus Cheeseburger",
            price_cents=1099,
            is_in_stock=True,
            sort_order=1
        )
        self.product_sold_out = Product.objects.create(
            category=self.category,
            name="Turkey Burger Deluxe",
            price_cents=999,
            is_in_stock=False,  # 86'd
            sort_order=2
        )

    def test_category_list_api(self):
        response = self.client.get(reverse("category-list"))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(any(c["slug"] == "burgers" for c in response.data))

    def test_product_list_default_excludes_sold_out_items(self):
        response = self.client.get(reverse("product-list"))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        product_names = [p["name"] for p in response.data]
        self.assertIn("Double Angus Cheeseburger", product_names)
        self.assertNotIn("Turkey Burger Deluxe", product_names)

    def test_product_list_includes_sold_out_when_requested(self):
        response = self.client.get(reverse("product-list") + "?include_all=true")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        product_names = [p["name"] for p in response.data]
        self.assertIn("Double Angus Cheeseburger", product_names)
        self.assertIn("Turkey Burger Deluxe", product_names)

    def test_product_toggle_stock_api(self):
        # 86 the active product
        url = reverse("product-toggle-stock", kwargs={"pk": self.product_active.id})
        response = self.client.patch(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(response.data["isInStock"])

        self.product_active.refresh_from_db()
        self.assertFalse(self.product_active.is_in_stock)

        # Toggle back to in stock
        response2 = self.client.patch(url, {"is_in_stock": True}, format="json")
        self.assertEqual(response2.status_code, status.HTTP_200_OK)
        self.assertTrue(response2.data["isInStock"])

        self.product_active.refresh_from_db()
        self.assertTrue(self.product_active.is_in_stock)

    def test_product_detail_nested_modifiers(self):
        group = ModifierGroup.objects.create(
            name="Peppers",
            selection_type="MULTI"
        )
        ModifierOption.objects.create(
            modifier_group=group,
            name="Hot Giardiniera",
            price_cents=0
        )
        self.product_active.modifier_groups.add(group)

        url = reverse("product-detail", kwargs={"lookup": self.product_active.slug})
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["name"], "Double Angus Cheeseburger")
        self.assertEqual(len(response.data["modifierGroups"]), 1)
        self.assertEqual(response.data["modifierGroups"][0]["name"], "Peppers")
        self.assertEqual(
            response.data["modifierGroups"][0]["options"][0]["name"], "Hot Giardiniera"
        )


class CatalogMediaTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.category = Category.objects.create(name="Media Cat", slug="media-cat", sort_order=1)

    def test_validator_rejects_invalid_extension_and_oversized(self):
        bad_file = SimpleUploadedFile("script.exe", b"not-an-image", content_type="application/octet-stream")
        with self.assertRaises(ValidationError):
            validate_image_file(bad_file)

        fake_big = SimpleUploadedFile("huge.jpg", b"x" * (5 * 1024 * 1024 + 10), content_type="image/jpeg")
        with self.assertRaises(ValidationError):
            validate_image_file(fake_big)

    def test_product_upload_gallery_and_serializer_urls(self):
        with tempfile.TemporaryDirectory() as tmp_media:
            with override_settings(MEDIA_ROOT=tmp_media):
                img_file = SimpleUploadedFile("hoagy.webp", _make_test_image_bytes("WEBP"), content_type="image/webp")
                gallery_file = SimpleUploadedFile("hoagy2.png", _make_test_image_bytes("PNG"), content_type="image/png")

                cat_img = SimpleUploadedFile("cat.jpg", _make_test_image_bytes("JPEG"), content_type="image/jpeg")
                self.category.image = cat_img
                self.category.full_clean()
                self.category.save()

                prod = Product.objects.create(
                    category=self.category,
                    name="Gallery Philly",
                    price_cents=1099,
                    image=img_file,
                )
                ProductImage.objects.create(
                    product=prod,
                    image=gallery_file,
                    alt_text="Cross-section view",
                    is_primary=False,
                    sort_order=2,
                )

                cat_res = self.client.get(reverse("category-list"))
                self.assertEqual(cat_res.status_code, status.HTTP_200_OK)
                cat_obj = next(c for c in cat_res.data if c["slug"] == "media-cat")
                self.assertIn("/media/categories/", cat_obj["imageUrl"])

                prod_res = self.client.get(reverse("product-detail", kwargs={"lookup": prod.slug}))
                self.assertEqual(prod_res.status_code, status.HTTP_200_OK)
                self.assertIn("/media/products/", prod_res.data["img"])
                self.assertEqual(len(prod_res.data["images"]), 2)
                self.assertEqual(prod_res.data["images"][1]["altText"], "Cross-section view")


class CatalogAdminAndMenuSyncTests(TestCase):
    def test_price_str_always_syncs_and_prep_time_optional(self):
        cat = Category.objects.create(name="Sandwiches Sync", slug="sandwiches-sync")
        prod = Product.objects.create(
            category=cat,
            name="Test Philly Sync",
            price_cents=899,
            prep_time_minutes=None,
        )
        prod.full_clean()
        self.assertEqual(prod.price_str, "$8.99")

        # Update price_cents and verify price_str updates automatically
        prod.price_cents = 999
        prod.save()
        prod.refresh_from_db()
        self.assertEqual(prod.price_str, "$9.99")

    def test_product_admin_pagination_20_and_30_toggle(self):
        from django.contrib.auth import get_user_model
        from catalog.admin import ProductAdmin
        User = get_user_model()
        admin_user = User.objects.create_superuser(email="adminpag@hoagy.com", password="AdminPassword123!")
        cat = Category.objects.create(name="Bulk Cat", slug="bulk-cat")
        for i in range(25):
            Product.objects.create(category=cat, name=f"Bulk Item {i:02d}", price_cents=599)

        self.client.force_login(admin_user)
        url = reverse("admin:catalog_product_changelist")
        res20 = self.client.get(url)
        self.assertEqual(res20.status_code, 200)
        self.assertContains(res20, "20 / page")

        res30 = self.client.get(url + "?per_page=30")
        self.assertEqual(res30.status_code, 200)
        self.assertEqual(self.client.session.get("product_admin_per_page"), 30)

        res_back_20 = self.client.get(url + "?per_page=20")
        self.assertEqual(res_back_20.status_code, 200)
        self.assertEqual(self.client.session.get("product_admin_per_page"), 20)
        self.assertEqual(ProductAdmin.list_per_page, 20)

    def test_sync_menu_pdf_catalog_is_idempotent(self):
        from django.core.management import call_command
        sandwiches = Category.objects.create(name="Hot Sandwichess", slug="sandwiches", sort_order=1)
        chicken = Category.objects.create(name="Chicken & Wings", slug="chicken", sort_order=3)
        fish = Category.objects.create(name="Fish & Seafood", slug="fish", sort_order=4)
        beverages = Category.objects.create(name="Beverages & Shakes", slug="beverages", sort_order=7)

        philly = Product.objects.create(category=sandwiches, name="Hoagy Philly Steak", slug="hoagy-philly-steak", price_cents=899)
        nuggets = Product.objects.create(category=chicken, name="Chicken Nuggets", slug="chicken-nuggets", price_cents=799)
        shrimp = Product.objects.create(category=fish, name="Shrimp", slug="shrimp", price_cents=1899)
        jumbo = Product.objects.create(category=fish, name="Jumbo Shrimp", slug="jumbo-shrimp", price_cents=2699)
        two_l = Product.objects.create(category=beverages, name="2 Liter Pop", slug="2-liter-pop", price_cents=349)

        call_command("sync_menu_pdf_catalog")
        first_count = Product.objects.count()
        call_command("sync_menu_pdf_catalog")
        self.assertEqual(Product.objects.count(), first_count)

        sandwiches.refresh_from_db()
        self.assertEqual(sandwiches.name, "Hoagies & Hot Sandwiches")
        philly.refresh_from_db()
        self.assertEqual(philly.price_cents, 999)
        self.assertEqual(philly.price_str, "$9.99")
        self.assertEqual(nuggets.variants.count(), 2)
        self.assertEqual(shrimp.variants.count(), 2)
        self.assertEqual(jumbo.variants.count(), 4)
        self.assertEqual(Product.objects.filter(sub_category="Hoagy Sandwiches").count(), 14)
        self.assertTrue(two_l.modifier_groups.filter(internal_name="BEVERAGE_FLAVOR_2L").exists())
