from django.urls import path
from content.views import HomepageContentView, HomepageCategoryCardListView

urlpatterns = [
    path("homepage/", HomepageContentView.as_view(), name="homepage-content"),
    path("homepage-categories/", HomepageCategoryCardListView.as_view(), name="homepage-category-cards"),
]
