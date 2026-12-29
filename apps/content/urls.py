from django.urls import path
from content.views import HomepageContentView, HomepageCategoryCardListView, DealsPromotionsView

urlpatterns = [
    path("homepage/", HomepageContentView.as_view(), name="homepage-content"),
    path("homepage-categories/", HomepageCategoryCardListView.as_view(), name="homepage-category-cards"),
    path("deals/", DealsPromotionsView.as_view(), name="content-deals"),
]
