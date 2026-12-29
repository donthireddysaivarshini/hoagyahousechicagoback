from django.db.models.signals import post_save
from django.dispatch import receiver
from orders.models import ApplicationOrder
from loyalty.services import LoyaltyService


@receiver(post_save, sender=ApplicationOrder)
def sync_loyalty_on_order_save(sender, instance: ApplicationOrder, created: bool, **kwargs):
    """
    Ensures every order confirmation, inline Django Admin status update,
    cancellation, or refund automatically reconciles the loyalty ledger idempotently.
    """
    if instance.user_id:
        LoyaltyService.sync_order_loyalty(instance)
