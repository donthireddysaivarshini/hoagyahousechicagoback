from rest_framework import serializers
from django.contrib.auth import get_user_model
from authentication.models import SavedAddress

User = get_user_model()


class SavedAddressSerializer(serializers.ModelSerializer):
    class Meta:
        model = SavedAddress
        fields = [
            "id",
            "label",
            "street_address",
            "apartment_suite",
            "city",
            "state",
            "postal_code",
            "delivery_notes",
            "latitude",
            "longitude",
            "is_default",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate(self, attrs):
        user = self.context["request"].user
        # If creating a new address, check maximum 3
        if not self.instance:
            if SavedAddress.objects.filter(user=user).count() >= 3:
                raise serializers.ValidationError(
                    "You may only save a maximum of 3 delivery addresses."
                )
        return attrs

    def create(self, validated_data):
        user = self.context["request"].user
        # If user has no existing addresses, this one becomes default automatically
        if not SavedAddress.objects.filter(user=user).exists():
            validated_data["is_default"] = True

        address = SavedAddress.objects.create(user=user, **validated_data)

        # If created as default, unset other defaults
        if address.is_default:
            SavedAddress.objects.filter(user=user).exclude(pk=address.pk).update(is_default=False)

        return address

    def update(self, instance, validated_data):
        is_default = validated_data.get("is_default", instance.is_default)
        instance = super().update(instance, validated_data)

        if is_default:
            SavedAddress.objects.filter(user=instance.user).exclude(pk=instance.pk).update(is_default=False)

        return instance


class UserProfileSerializer(serializers.ModelSerializer):
    saved_addresses = SavedAddressSerializer(many=True, read_only=True)
    order_count = serializers.SerializerMethodField()
    loyalty = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "full_name",
            "phone_number",
            "avatar_url",
            "is_staff",
            "date_joined",
            "saved_addresses",
            "order_count",
            "loyalty",
        ]
        read_only_fields = ["id", "email", "is_staff", "date_joined", "saved_addresses", "order_count", "loyalty"]

    def get_order_count(self, obj):
        if hasattr(obj, "orders"):
            return obj.orders.count()
        return 0

    def get_loyalty(self, obj):
        from loyalty.services import LoyaltyService
        account = LoyaltyService.get_or_create_account(obj, lock=False)
        return {
            "currentBalance": account.current_balance,
            "lifetimeEarned": account.lifetime_earned,
            "lifetimeRedeemed": account.lifetime_redeemed,
        }


class GoogleAuthSerializer(serializers.Serializer):
    id_token = serializers.CharField(required=True)


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=6)

    class Meta:
        model = User
        fields = ["email", "full_name", "phone_number", "password"]

    def validate_email(self, value):
        normalized = value.lower().strip()
        if User.objects.filter(email=normalized).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return normalized

    def create(self, validated_data):
        password = validated_data.pop("password")
        return User.objects.create_user(password=password, **validated_data)


class EmailLoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)
