from django.urls import path
from cart.views import (
    CartCalculateView,
    ValidateCouponView,
    CreateCheckoutOrderView,
    CartSyncView,
)

urlpatterns = [
    path("calculate/", CartCalculateView.as_view(), name="cart-calculate"),
    path("validate-coupon/", ValidateCouponView.as_view(), name="validate-coupon"),
    path("checkout-order/", CreateCheckoutOrderView.as_view(), name="cart-checkout-order"),
    path("items/", CartSyncView.as_view(), name="cart-sync"),
]
