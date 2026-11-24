from django.test import TestCase
from rest_framework.test import APIClient
from catalog.models import Category, Product


class CatalogAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.category = Category.objects.create(
            name="Hot Sandwiches",
            slug="sandwiches",
            sort_order=1,
        )
        self.product = Product.objects.create(
            category=self.category,
            name="Hoagy Italian Beef",
            price_str="$9.99",
            price_cents=999,
            is_in_stock=True,
        )

    def test_category_list(self):
        response = self.client.get("/api/v1/catalog/categories/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["id"], "sandwiches")

    def test_product_list_filter(self):
        response = self.client.get("/api/v1/catalog/products/?category=sandwiches")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["name"], "Hoagy Italian Beef")
        self.assertEqual(response.data[0]["numericPrice"], 9.99)
