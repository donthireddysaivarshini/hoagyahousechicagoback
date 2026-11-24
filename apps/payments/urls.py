from django.urls import path
from payments.views import PaymentConfigView, ProcessChargeView

urlpatterns = [
    path("config/", PaymentConfigView.as_view(), name="payment-config"),
    path("charge/", ProcessChargeView.as_view(), name="payment-charge"),
]
