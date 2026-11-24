from django.db import models
from django.contrib.auth.models import User


class CustomerProfile(models.Model):
    user = models.OneToOneField(User, related_name="profile", on_delete=models.CASCADE)
    google_sub = models.CharField(max_length=64, unique=True, null=True, blank=True, db_index=True)
    avatar_url = models.URLField(blank=True)
    phone_number = models.CharField(max_length=32, blank=True)
    default_delivery_address = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Profile for {self.user.email or self.user.username}"
