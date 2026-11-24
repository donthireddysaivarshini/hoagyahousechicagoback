from django.urls import path
from catalog.views import (
    CategoryListView,
    ProductListView,
    ProductDetailView,
    ProductAvailabilityToggleView,
)

urlpatterns = [
    path("categories/", CategoryListView.as_view(), name="category-list"),
    path("products/", ProductListView.as_view(), name="product-list"),
    path("products/<str:lookup>/", ProductDetailView.as_view(), name="product-detail"),
    path("products/<int:pk>/toggle-stock/", ProductAvailabilityToggleView.as_view(), name="product-toggle-stock"),
]
