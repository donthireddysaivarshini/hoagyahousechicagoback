from django.test import TestCase
from rest_framework.test import APIClient
from catalog.models import Category, Product


class CartAndTaxTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.category = Category.objects.create(name="Burgers", slug="burgers")
        self.product = Product.objects.create(
            category=self.category,
            name="1/2 Lb Steak Burger",
            price_str="$10.99",
            price_cents=1099,
            is_in_stock=True,
        )

    def test_cart_calculation_pickup(self):
        # 1 burger at $10.99 = 1099 cents
        # Chicago tax @ 10.25% of 1099 = 113 cents ($1.13)
        # Total = 1099 + 113 = 1212 cents ($12.12)
        payload = {
            "items": [{"product_id": self.product.id, "quantity": 1}],
            "fulfillment_type": "PICKUP",
        }
        response = self.client.post("/api/v1/cart/calculate/", payload, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["subtotal_cents"], 1099)
        self.assertEqual(response.data["tax_cents"], 113)
        self.assertEqual(response.data["delivery_fee_cents"], 0)
        self.assertEqual(response.data["total_cents"], 1212)
        self.assertEqual(response.data["total"], 12.12)

    def test_cart_calculation_delivery(self):
        # Delivery adds $3.99 (399 cents)
        # Total = 1099 + 113 + 399 = 1611 cents ($16.11)
        payload = {
            "items": [{"product_id": self.product.id, "quantity": 1}],
            "fulfillment_type": "DELIVERY",
        }
        response = self.client.post("/api/v1/cart/calculate/", payload, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["delivery_fee_cents"], 399)
        self.assertEqual(response.data["total_cents"], 1611)
        self.assertEqual(response.data["total"], 16.11)
