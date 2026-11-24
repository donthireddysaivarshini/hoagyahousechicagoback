from rest_framework import generics, status
from rest_framework.response import Response
from orders.models import ApplicationOrder
from rest_framework import serializers


class OrderItemSerializer(serializers.ModelSerializer):
    unit_price = serializers.SerializerMethodField()
    line_total = serializers.SerializerMethodField()

    class Meta:
        from orders.models import ApplicationOrderItem
        model = ApplicationOrderItem
        fields = ["id", "item_name", "unit_price", "quantity", "modifiers_summary", "line_total"]

    def get_unit_price(self, obj):
        return f"${obj.unit_price_cents / 100:.2f}"

    def get_line_total(self, obj):
        return f"${obj.line_total_cents / 100:.2f}"


class OrderDetailSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    subtotal = serializers.SerializerMethodField()
    tax = serializers.SerializerMethodField()
    delivery_fee = serializers.SerializerMethodField()
    total = serializers.SerializerMethodField()

    class Meta:
        model = ApplicationOrder
        fields = [
            "id",
            "customer_name",
            "customer_email",
            "customer_phone",
            "fulfillment_type",
            "delivery_address",
            "status",
            "payment_status",
            "subtotal",
            "tax",
            "delivery_fee",
            "total",
            "items",
            "created_at",
        ]

    def get_subtotal(self, obj):
        return f"${obj.subtotal_cents / 100:.2f}"

    def get_tax(self, obj):
        return f"${obj.tax_cents / 100:.2f}"

    def get_delivery_fee(self, obj):
        return f"${obj.delivery_fee_cents / 100:.2f}"

    def get_total(self, obj):
        return f"${obj.total_cents / 100:.2f}"


class OrderDetailView(generics.RetrieveAPIView):
    queryset = ApplicationOrder.objects.all().prefetch_related("items")
    serializer_class = OrderDetailSerializer
