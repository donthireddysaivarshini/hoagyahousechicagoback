from django.urls import path
from catalog.views import (
    CategoryListView,
    ProductListView,
    ProductDetailView,
    ProductAvailabilityToggleView,
)
from content.views import HomepageCategoryCardListView

urlpatterns = [
    path("categories/", CategoryListView.as_view(), name="category-list"),
    path("homepage-categories/", HomepageCategoryCardListView.as_view(), name="catalog-homepage-categories"),
    path("products/", ProductListView.as_view(), name="product-list"),
    path("products/<int:pk>/toggle-stock/", ProductAvailabilityToggleView.as_view(), name="product-toggle-stock"),
    path("products/<str:lookup>/", ProductDetailView.as_view(), name="product-detail"),
]
