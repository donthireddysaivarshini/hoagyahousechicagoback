from django.test import TestCase
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from authentication.models import SavedAddress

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
