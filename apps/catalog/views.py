from rest_framework import generics, filters
from catalog.models import Category, Product
from catalog.serializers import CategorySerializer, ProductSerializer


class CategoryListView(generics.ListAPIView):
    queryset = Category.objects.filter(is_active=True).order_by("sort_order", "name")
    serializer_class = CategorySerializer
    pagination_class = None  # Return all categories without pagination for sidebar/tabs


class ProductListView(generics.ListAPIView):
    serializer_class = ProductSerializer
    filter_backends = [filters.SearchFilter]
    search_fields = ["name", "details", "sub_category"]
    pagination_class = None  # Or use standard pagination

    def get_queryset(self):
        queryset = Product.objects.filter(is_in_stock=True).select_related("category").prefetch_related("modifier_groups__options")
        cat_slug = self.request.query_params.get("category")
        if cat_slug and cat_slug != "all":
            queryset = queryset.filter(category__slug=cat_slug)
        return queryset


class ProductDetailView(generics.RetrieveAPIView):
    queryset = Product.objects.all().select_related("category").prefetch_related("modifier_groups__options")
    serializer_class = ProductSerializer
