from django.urls import path
from orders.views import (
    OrderDetailView,
    OrderHistoryView,
    OrderStatusTransitionView,
    OrderReceiptView,
)

urlpatterns = [
    path("history/", OrderHistoryView.as_view(), name="order-history"),
    path("<str:lookup>/", OrderDetailView.as_view(), name="order-detail"),
    path("<str:lookup>/transition/", OrderStatusTransitionView.as_view(), name="order-transition"),
    path("<str:lookup>/receipt/", OrderReceiptView.as_view(), name="order-receipt"),
]
