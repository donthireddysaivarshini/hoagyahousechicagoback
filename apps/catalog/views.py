from rest_framework import generics, filters, status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny
from django.shortcuts import get_object_or_404
from catalog.models import Category, Product
from catalog.serializers import CategorySerializer, ProductSerializer


class CategoryListView(generics.ListAPIView):
    """
    Returns all active menu categories sorted by sort_order (strictly preserved 7 categories).
    """
    queryset = Category.objects.filter(is_active=True, show_on_menu=True).order_by("sort_order", "name")
    serializer_class = CategorySerializer
    pagination_class = None
    permission_classes = [AllowAny]


class ProductListView(generics.ListAPIView):
    """
    Returns menu items with optional category filtering, search, and 86-list status.
    """
    serializer_class = ProductSerializer
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["name", "details", "sub_category"]
    ordering_fields = ["sort_order", "price_cents", "name"]
    ordering = ["sort_order", "id"]
    pagination_class = None
    permission_classes = [AllowAny]

    def get_queryset(self):
        queryset = Product.objects.select_related("category").prefetch_related(
            "images",
            "variants",
            "modifier_settings__modifier_group",
            "modifier_groups__options",
        )
        
        # 86-list filtering: default to in-stock items unless client explicitly requests all
        include_all = self.request.query_params.get("include_all", "false").lower() == "true"
        if not include_all:
            queryset = queryset.filter(is_in_stock=True)

        cat_slug = self.request.query_params.get("category")
        if cat_slug and cat_slug != "all":
            queryset = queryset.filter(category__slug=cat_slug)

        sub_cat = self.request.query_params.get("sub_category")
        if sub_cat:
            sub_list = [s.strip() for s in sub_cat.split(",") if s.strip()]
            if sub_list:
                queryset = queryset.filter(sub_category__in=sub_list)

        is_popular = self.request.query_params.get("popular")
        if is_popular and is_popular.lower() == "true":
            queryset = queryset.filter(is_popular=True)

        return queryset


class ProductDetailView(generics.RetrieveAPIView):
    """
    Returns detailed product information including all associated modifier groups.
    Supports lookup by either ID (int) or slug (string).
    """
    serializer_class = ProductSerializer
    permission_classes = [AllowAny]

    def get_object(self):
        queryset = Product.objects.select_related("category").prefetch_related(
            "images",
            "variants",
            "modifier_settings__modifier_group",
            "modifier_groups__options",
        )
        lookup = self.kwargs.get("lookup")
        if lookup.isdigit():
            return get_object_or_404(queryset, pk=int(lookup))
        return get_object_or_404(queryset, slug=lookup)


class ProductAvailabilityToggleView(APIView):
    """
    Instant 1-click toggle for kitchen staff to 86 an item or mark it back in stock.
    """
    permission_classes = [AllowAny]  # Can be tightened to IsAdminUser in production

    def patch(self, request, pk):
        product = get_object_or_404(Product, pk=pk)
        
        # If client explicitly specifies new status, use it; otherwise flip it
        new_status = request.data.get("is_in_stock")
        if new_status is not None:
            product.is_in_stock = bool(new_status)
        else:
            product.is_in_stock = not product.is_in_stock
            
        product.save(update_fields=["is_in_stock", "updated_at"])
        
        status_label = "IN STOCK" if product.is_in_stock else "86'D (OUT OF STOCK)"
        return Response({
            "success": True,
            "id": product.id,
            "name": product.name,
            "isInStock": product.is_in_stock,
            "message": f"{product.name} is now marked {status_label}."
        }, status=status.HTTP_200_OK)
