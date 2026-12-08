from django.urls import path
from cart.views import (
    CartCalculateView,
    DeliveryAddressCheckView,
    ReverseGeocodeView,
    ValidateCouponView,
    CreateCheckoutOrderView,
    CartSyncView,
)

urlpatterns = [
    path("calculate/", CartCalculateView.as_view(), name="cart-calculate"),
    path("check-address/", DeliveryAddressCheckView.as_view(), name="cart-check-address"),
    path("reverse-geocode/", ReverseGeocodeView.as_view(), name="cart-reverse-geocode"),
    path("validate-coupon/", ValidateCouponView.as_view(), name="validate-coupon"),
    path("checkout-order/", CreateCheckoutOrderView.as_view(), name="cart-checkout-order"),
    path("items/", CartSyncView.as_view(), name="cart-sync"),
]
