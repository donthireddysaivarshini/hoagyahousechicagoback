from django.urls import path
from loyalty.views import LoyaltyAccountView, LoyaltyConfigView, LoyaltyTransactionsView

urlpatterns = [
    path("config/", LoyaltyConfigView.as_view(), name="loyalty-config"),
    path("account/", LoyaltyAccountView.as_view(), name="loyalty-account"),
    path("transactions/", LoyaltyTransactionsView.as_view(), name="loyalty-transactions"),
]
