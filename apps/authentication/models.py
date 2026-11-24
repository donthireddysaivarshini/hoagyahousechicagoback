from django.db import models
from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.conf import settings
from django.utils import timezone
from django.core.exceptions import ValidationError


class CustomUserManager(BaseUserManager):
    """
    Custom user manager where email is the unique identifier for auth instead of username.
    """
    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("The Email field must be set")
        email = self.normalize_email(email).lower()
        user = self.model(email=email, **extra_fields)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)

        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser must have is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser must have is_superuser=True.")

        return self.create_user(email, password, **extra_fields)


class CustomUser(AbstractUser):
    """
    Primary user model for Hoagy House Chicago.
    Email-based authentication with Google OAuth ID linkage.
    """
    username = None
    email = models.EmailField(unique=True, db_index=True, max_length=255)
    full_name = models.CharField(max_length=255, blank=True)
    phone_number = models.CharField(max_length=32, blank=True)
    google_sub = models.CharField(max_length=255, unique=True, null=True, blank=True, db_index=True)
    avatar_url = models.URLField(blank=True, max_length=500)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    date_joined = models.DateTimeField(default=timezone.now)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    objects = CustomUserManager()

    class Meta:
        verbose_name = "User"
        verbose_name_plural = "Users"
        ordering = ["-date_joined"]

    def __str__(self):
        return self.email or f"User #{self.id}"

    def get_full_name(self):
        return self.full_name or self.email


class SavedAddress(models.Model):
    """
    Saved delivery addresses for registered customers (enforcing max 3 per user).
    """
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="saved_addresses"
    )
    label = models.CharField(max_length=64, default="Home", help_text="e.g. Home, Work, Apartment")
    street_address = models.CharField(max_length=255)
    apartment_suite = models.CharField(max_length=64, blank=True, help_text="Apt, Suite, Unit, Gate Code")
    city = models.CharField(max_length=64, default="Chicago")
    state = models.CharField(max_length=32, default="IL")
    postal_code = models.CharField(max_length=16, default="60649")
    delivery_notes = models.TextField(blank=True, help_text="Driver instructions (e.g. Ring buzzer 4B)")
    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)
    is_default = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Saved Address"
        verbose_name_plural = "Saved Addresses"
        ordering = ["-is_default", "-created_at"]

    def __str__(self):
        apt = f", {self.apartment_suite}" if self.apartment_suite else ""
        return f"{self.label}: {self.street_address}{apt}, {self.city}, {self.state} {self.postal_code}"

    def clean(self):
        # Enforce maximum 3 saved addresses per user
        if not self.pk:
            current_count = SavedAddress.objects.filter(user=self.user).count()
            if current_count >= 3:
                raise ValidationError("You may only save a maximum of 3 delivery addresses.")

    def save(self, *args, **kwargs):
        self.clean()
        # If this is the user's first address, make it default automatically
        if not self.pk and not SavedAddress.objects.filter(user=self.user).exists():
            self.is_default = True

        # If marked as default, unset other defaults for this user
        if self.is_default:
            SavedAddress.objects.filter(user=self.user, is_default=True).exclude(pk=self.pk).update(is_default=False)

        super().save(*args, **kwargs)
