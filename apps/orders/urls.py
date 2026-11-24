from django.urls import path
from orders.views import OrderDetailView

urlpatterns = [
    path("<int:pk>/", OrderDetailView.as_view(), name="order-detail"),
]
