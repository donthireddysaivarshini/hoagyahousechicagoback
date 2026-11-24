from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient
from rest_framework import status
from catalog.models import Category, Product, ModifierGroup, ModifierOption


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
