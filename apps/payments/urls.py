from django.urls import path
from payments.views import (
    PaymentConfigView,
    ProcessChargeView,
    CreateHostedCheckoutView,
    VerifyHostedCheckoutView,
    CloverWebhookView,
)

urlpatterns = [
    path("config/", PaymentConfigView.as_view(), name="payment-config"),
    path("charge/", ProcessChargeView.as_view(), name="payment-charge"),
    path("hosted-checkout/", CreateHostedCheckoutView.as_view(), name="payment-hosted-checkout"),
    path("hosted-checkout/verify/", VerifyHostedCheckoutView.as_view(), name="payment-hosted-checkout-verify"),
    path("webhooks/clover/", CloverWebhookView.as_view(), name="clover-webhook"),
]
