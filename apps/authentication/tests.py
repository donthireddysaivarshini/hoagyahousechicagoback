from unittest.mock import patch
from django.test import TestCase, override_settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from rest_framework.test import APIClient
from rest_framework import status
from authentication.models import SavedAddress
from orders.models import ApplicationOrder

User = get_user_model()


class CustomUserModelTests(TestCase):
    def test_create_user_with_email(self):
        user = User.objects.create_user(
            email="Customer@Example.com",
            password="SecurePassword123!",
            full_name="Marcus Johnson",
            phone_number="(773) 555-0199"
        )
        self.assertEqual(user.email, "customer@example.com")  # Normalized lowercase
        self.assertTrue(user.check_password("SecurePassword123!"))
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertTrue(user.is_active)

    def test_create_user_without_email_raises_error(self):
        with self.assertRaises(ValueError):
            User.objects.create_user(email="", password="SomePassword")

    def test_create_superuser(self):
        admin = User.objects.create_superuser(
            email="admin@hoagyhouse.com",
            password="AdminPassword123!"
        )
        self.assertTrue(admin.is_staff)
        self.assertTrue(admin.is_superuser)
        self.assertTrue(admin.is_active)

    def test_duplicate_email_raises_error(self):
        User.objects.create_user(email="user@test.com", password="Pass1")
        with self.assertRaises(Exception):
            User.objects.create_user(email="user@test.com", password="Pass2")


class SavedAddressModelTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="customer@chicago.com",
            password="PassWord456!"
        )

    def test_first_address_automatically_default(self):
        addr1 = SavedAddress.objects.create(
            user=self.user,
            label="Home",
            street_address="7300 S Shore Dr",
            apartment_suite="Apt 4B",
            city="Chicago",
            state="IL",
            postal_code="60649",
            is_default=False  # Should be forced to True because it's first
        )
        self.assertTrue(addr1.is_default)

    def test_new_default_unsets_previous_default(self):
        addr1 = SavedAddress.objects.create(
            user=self.user,
            label="Home",
            street_address="7300 S Shore Dr",
            city="Chicago",
            state="IL",
            postal_code="60649"
        )
        self.assertTrue(addr1.is_default)

        addr2 = SavedAddress.objects.create(
            user=self.user,
            label="Work",
            street_address="5801 S Ellis Ave",
            city="Chicago",
            state="IL",
            postal_code="60637",
            is_default=True
        )
        addr1.refresh_from_db()
        self.assertTrue(addr2.is_default)
        self.assertFalse(addr1.is_default)

    def test_max_three_addresses_enforced(self):
        SavedAddress.objects.create(
            user=self.user, label="Addr 1", street_address="7100 S Yates Blvd"
        )
        SavedAddress.objects.create(
            user=self.user, label="Addr 2", street_address="7200 S Yates Blvd"
        )
        SavedAddress.objects.create(
            user=self.user, label="Addr 3", street_address="7300 S Yates Blvd"
        )
        self.assertEqual(self.user.saved_addresses.count(), 3)

        # 4th address should fail validation
        with self.assertRaises(ValidationError):
            SavedAddress.objects.create(
                user=self.user, label="Addr 4", street_address="7400 S Yates Blvd"
            )


class AuthenticationAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()

    @override_settings(ALLOW_MOCK_AUTH=True)
    def test_google_auth_success_and_jwt_issuance(self):
        # Using mock token hook explicitly enabled for unit test
        response = self.client.post("/api/auth/google/", {
            "id_token": "mock_token_elena@gmail.com"
        }, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["success"])
        self.assertIn("access", response.data)
        self.assertIn("refresh", response.data)
        self.assertEqual(response.data["user"]["email"], "elena@gmail.com")

        # Verify user was created in DB
        user = User.objects.get(email="elena@gmail.com")
        self.assertEqual(user.google_sub, "sub_elena@gmail.com")

    @override_settings(ALLOW_MOCK_AUTH=True)
    def test_google_auth_reconciles_guest_orders(self):
        # Create a historical guest order before user creates account
        guest_order = ApplicationOrder.objects.create(
            customer_name="Elena Guest",
            customer_email="elena@gmail.com",
            customer_phone="7735550100",
            total_cents=2500,
            status="CONFIRMED"
        )
        self.assertIsNone(guest_order.user)

        # User logs in with Google for the first time
        response = self.client.post("/api/auth/google/", {
            "id_token": "mock_token_elena@gmail.com"
        }, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # Guest order should now be linked to the newly created user
        guest_order.refresh_from_db()
        user = User.objects.get(email="elena@gmail.com")
        self.assertEqual(guest_order.user, user)

    def test_google_auth_missing_token_returns_400(self):
        response = self.client.post("/api/auth/google/", {}, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_current_user_unauthenticated(self):
        response = self.client.get("/api/auth/me/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(response.data["authenticated"])

    def test_current_user_authenticated(self):
        user = User.objects.create_user(
            email="sam@example.com",
            full_name="Sam Jackson",
            phone_number="7735551234"
        )
        self.client.force_authenticate(user=user)

        response = self.client.get("/api/auth/me/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["authenticated"])
        self.assertEqual(response.data["user"]["email"], "sam@example.com")
        self.assertEqual(response.data["user"]["full_name"], "Sam Jackson")

    def test_update_profile(self):
        user = User.objects.create_user(
            email="update_me@example.com",
            full_name="Old Name"
        )
        self.client.force_authenticate(user=user)

        response = self.client.patch("/api/auth/me/", {
            "full_name": "New Name",
            "phone_number": "7735559999"
        }, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        user.refresh_from_db()
        self.assertEqual(user.full_name, "New Name")
        self.assertEqual(user.phone_number, "7735559999")


class SavedAddressAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            email="addressuser@example.com",
            password="Password123!"
        )
        self.client.force_authenticate(user=self.user)

    def test_create_and_list_saved_addresses(self):
        create_res = self.client.post("/api/auth/addresses/", {
            "label": "Home",
            "street_address": "7116 S Yates Blvd",
            "city": "Chicago",
            "state": "IL",
            "postal_code": "60649"
        }, format="json")
        self.assertEqual(create_res.status_code, status.HTTP_201_CREATED)
        self.assertTrue(create_res.data["is_default"])

        list_res = self.client.get("/api/auth/addresses/")
        self.assertEqual(list_res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(list_res.data), 1)

    def test_max_three_addresses_enforced_in_api(self):
        # Create 3 addresses
        for i in range(3):
            res = self.client.post("/api/auth/addresses/", {
                "label": f"Addr {i+1}",
                "street_address": f"{7100 + i * 10} S Yates Blvd",
                "city": "Chicago",
                "state": "IL",
                "postal_code": "60649"
            }, format="json")
            self.assertEqual(res.status_code, status.HTTP_201_CREATED)

        # 4th address must return HTTP 400
        res4 = self.client.post("/api/auth/addresses/", {
            "label": "Addr 4",
            "street_address": "7500 S Yates Blvd",
            "city": "Chicago",
            "state": "IL",
            "postal_code": "60649"
        }, format="json")
        self.assertEqual(res4.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("maximum of 3", str(res4.data))

    def test_delete_default_address_reassigns_default(self):
        addr1 = SavedAddress.objects.create(
            user=self.user, label="Home", street_address="7116 S Yates Blvd", is_default=True
        )
        addr2 = SavedAddress.objects.create(
            user=self.user, label="Work", street_address="5801 S Ellis Ave", is_default=False
        )

        del_res = self.client.delete(f"/api/auth/addresses/{addr1.id}/")
        self.assertEqual(del_res.status_code, status.HTTP_204_NO_CONTENT)

        addr2.refresh_from_db()
        self.assertTrue(addr2.is_default)


class AuthAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()

    @override_settings(ALLOW_MOCK_AUTH=True)
    def test_google_auth_endpoint_and_jwt_generation(self):
        # Place an unassigned guest order first to test reconciliation
        guest_order = ApplicationOrder.objects.create(
            customer_name="Elena Guest",
            customer_email="elena@southside.com",
            customer_phone="773-555-9000",
            total_cents=2500,
            status="CONFIRMED",
            payment_status="PAID"
        )
        self.assertIsNone(guest_order.user)

        response = self.client.post("/api/v1/auth/google/", {
            "id_token": "mock_token_elena@southside.com"
        }, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["success"])
        self.assertIn("access", response.data)
        self.assertIn("refresh", response.data)
        self.assertEqual(response.data["user"]["email"], "elena@southside.com")

        # Verify historical guest order reconciliation
        guest_order.refresh_from_db()
        self.assertIsNotNone(guest_order.user)
        self.assertEqual(guest_order.user.email, "elena@southside.com")

    def test_current_user_unauthenticated(self):
        response = self.client.get("/api/v1/auth/me/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(response.data["authenticated"])

    def test_current_user_authenticated_and_profile_patch(self):
        user = User.objects.create_user(
            email="marcus@chicago.com",
            full_name="Marcus",
            phone_number="773-000-1111"
        )
        self.client.force_authenticate(user=user)

        # Check me
        response = self.client.get("/api/v1/auth/me/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["authenticated"])
        self.assertEqual(response.data["user"]["email"], "marcus@chicago.com")

        # Patch profile
        patch_resp = self.client.patch("/api/v1/auth/profile/", {
            "full_name": "Marcus Johnson Jr.",
            "phone_number": "773-999-8888"
        }, format="json")
        self.assertEqual(patch_resp.status_code, status.HTTP_200_OK)
        user.refresh_from_db()
        self.assertEqual(user.full_name, "Marcus Johnson Jr.")
        self.assertEqual(user.phone_number, "773-999-8888")

    def test_saved_addresses_crud_api(self):
        user = User.objects.create_user(email="addresses@southside.com")
        self.client.force_authenticate(user=user)

        # Create address 1
        res1 = self.client.post("/api/v1/auth/addresses/", {
            "label": "Home",
            "street_address": "7116 S Yates Blvd",
            "city": "Chicago",
            "state": "IL",
            "postal_code": "60649"
        }, format="json")
        self.assertEqual(res1.status_code, status.HTTP_201_CREATED)
        self.assertTrue(res1.data["is_default"])  # First should automatically default
        addr1_id = res1.data["id"]

        # Create address 2 (set default)
        res2 = self.client.post("/api/v1/auth/addresses/", {
            "label": "Office",
            "street_address": "5801 S Ellis Ave",
            "city": "Chicago",
            "state": "IL",
            "postal_code": "60637",
            "is_default": True
        }, format="json")
        self.assertEqual(res2.status_code, status.HTTP_201_CREATED)
        self.assertTrue(res2.data["is_default"])

        # Check addr 1 is no longer default
        addr1 = SavedAddress.objects.get(pk=addr1_id)
        self.assertFalse(addr1.is_default)

        # Create address 3
        res3 = self.client.post("/api/v1/auth/addresses/", {
            "label": "Cousin's Place",
            "street_address": "2200 E 71st St",
            "city": "Chicago",
            "state": "IL",
            "postal_code": "60649"
        }, format="json")
        self.assertEqual(res3.status_code, status.HTTP_201_CREATED)

        # Create address 4 should be rejected with 400 (max 3)
        res4 = self.client.post("/api/v1/auth/addresses/", {
            "label": "Gym",
            "street_address": "7500 S South Shore Dr",
            "city": "Chicago",
            "state": "IL",
            "postal_code": "60649"
        }, format="json")
        self.assertEqual(res4.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("maximum of 3", str(res4.data))

    def test_mock_token_blocked_when_allow_mock_auth_false(self):
        response = self.client.post("/api/v1/auth/google/", {
            "id_token": "mock_token_attacker@evil.com"
        }, format="json")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_email_register_login_and_protected_api(self):
        # Unauthenticated protected endpoints reject cleanly
        unauth_addr = self.client.get("/api/v1/auth/addresses/")
        self.assertEqual(unauth_addr.status_code, status.HTTP_401_UNAUTHORIZED)
        unauth_patch = self.client.patch("/api/v1/auth/profile/", {"full_name": "X"}, format="json")
        self.assertEqual(unauth_patch.status_code, status.HTTP_401_UNAUTHORIZED)

        # Register new customer
        reg = self.client.post("/api/v1/auth/register/", {
            "email": "newcust@southside.com",
            "full_name": "New Customer",
            "phone_number": "773-555-3333",
            "password": "StrongPassword123!"
        }, format="json")
        self.assertEqual(reg.status_code, status.HTTP_201_CREATED)
        self.assertIn("access", reg.data)

        # Login with password
        self.client.logout()
        login_res = self.client.post("/api/v1/auth/login/", {
            "email": "newcust@southside.com",
            "password": "StrongPassword123!"
        }, format="json")
        self.assertEqual(login_res.status_code, status.HTTP_200_OK)
        self.assertEqual(login_res.data["user"]["email"], "newcust@southside.com")
