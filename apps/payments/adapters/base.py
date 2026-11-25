from abc import ABC, abstractmethod
from typing import Dict, Any, Optional


class PaymentGatewayInterface(ABC):
    """
    Abstract interface for restaurant payment gateways (Clover, Stripe, etc).
    Enforces loose coupling so payment processor can be swapped without touching cart or order logic.
    """

    @abstractmethod
    def process_charge(
        self,
        amount_cents: int,
        token: str,
        idempotency_key: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Charge a tokenized customer card.
        Must return dict with:
        - success: bool
        - charge_id: str
        - status: str (e.g. 'succeeded', 'failed')
        - paid: bool
        - card_brand: str
        - card_last4: str
        - error_message: str
        - raw_response: dict
        """
        pass

    @abstractmethod
    def refund_charge(
        self,
        charge_id: str,
        amount_cents: Optional[int] = None,
        reason: str = "requested_by_customer",
    ) -> Dict[str, Any]:
        """
        Authorize full or partial refund for a charge.
        """
        pass
