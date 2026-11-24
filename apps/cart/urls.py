from django.urls import path
from cart.views import CartCalculateView, CreateCheckoutOrderView

urlpatterns = [
    path("calculate/", CartCalculateView.as_view(), name="cart-calculate"),
    path("checkout-order/", CreateCheckoutOrderView.as_view(), name="cart-checkout-order"),
]
