from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR, ROUND_HALF_UP
from typing import Dict, List, Optional, Tuple
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Sum
from loyalty.models import (
    CustomerLoyaltyAccount,
    LoyaltyReward,
    LoyaltySettings,
    LoyaltyTransaction,
)


class LoyaltyError(ValidationError):
    """Domain validation error for loyalty rules and redemption checks."""


class LoyaltyService:
    """
    Authoritative server-side Loyalty Points & Rewards engine.
    All point computations, balance locks, redemptions, credits, and reversals run inside
    atomic database transactions with idempotency keys.
    """

    @staticmethod
    def get_settings() -> LoyaltySettings:
        return LoyaltySettings.get_active_config()

    @classmethod
    def get_or_create_account(cls, user, lock: bool = False) -> CustomerLoyaltyAccount:
        if lock:
            account, _ = CustomerLoyaltyAccount.objects.select_for_update().get_or_create(user=user)
            return account
        account, _ = CustomerLoyaltyAccount.objects.get_or_create(user=user)
        return account

    @classmethod
    def calculate_points_for_spend(
        cls,
        eligible_cents: int,
        settings_obj: Optional[LoyaltySettings] = None,
    ) -> int:
        cfg = settings_obj or cls.get_settings()
        if not cfg.is_enabled:
            return 0
        cents = max(0, int(eligible_cents or 0))
        if cents <= 0 or cents < int(cfg.minimum_purchase_cents or 0):
            return 0

        raw_points = (Decimal(cents) * Decimal(cfg.points_per_dollar)) / Decimal(100)
        rounding_mode = {
            "FLOOR": ROUND_FLOOR,
            "CEIL": ROUND_CEILING,
            "ROUND": ROUND_HALF_UP,
        }.get(cfg.rounding_policy, ROUND_HALF_UP)
        return max(0, int(raw_points.to_integral_value(rounding=rounding_mode)))

    @classmethod
    def get_order_eligible_spend_cents(
        cls,
        order,
        settings_obj: Optional[LoyaltySettings] = None,
    ) -> int:
        cfg = settings_obj or cls.get_settings()
        if not cfg.is_enabled:
            return 0
        if not cfg.earn_points_on_reward_orders and int(order.points_redeemed or 0) > 0:
            return 0

        basis = cfg.eligible_spend_basis
        if basis == "SUBTOTAL_BEFORE_DISCOUNT":
            return max(0, int(order.subtotal_cents or 0))
        if basis == "GRAND_TOTAL":
            return max(0, int(order.total_cents or 0))
        # Default: SUBTOTAL_AFTER_DISCOUNT (excludes tax, delivery fee, and tips)
        return max(0, int(order.subtotal_cents or 0) - int(order.discount_cents or 0))

    @classmethod
    def validate_redemptions_for_user(
        cls,
        user,
        reward_requests: List[Dict],
        has_paid_items: bool = False,
        settings_obj: Optional[LoyaltySettings] = None,
    ) -> Tuple[List[Tuple[LoyaltyReward, List[int]]], int]:
        """
        Validates reward selections against dynamic LoyaltySettings, catalog availability,
        and user balance without mutating state.
        Returns (resolved_pairs, total_points_needed).
        """
        cfg = settings_obj or cls.get_settings()
        if not reward_requests:
            return [], 0

        if not cfg.is_enabled:
            raise LoyaltyError("The Hoagy House Rewards programme is currently paused.")

        if not user or not getattr(user, "is_authenticated", False):
            raise LoyaltyError("Please sign in to redeem loyalty rewards.")

        if cfg.require_paid_item_for_redemption and not has_paid_items:
            raise LoyaltyError("Please add at least one menu item to redeem your loyalty reward.")

        max_allowed = int(cfg.max_rewards_per_order or 1)
        if len(reward_requests) > max_allowed:
            raise LoyaltyError(f"You can redeem at most {max_allowed} reward(s) per order.")

        seen_reward_ids = set()
        resolved: List[Tuple[LoyaltyReward, List[int]]] = []
        total_points_needed = 0

        for entry in reward_requests:
            raw_rid = entry.get("rewardId") or entry.get("reward_id") or entry.get("id")
            if not raw_rid or not str(raw_rid).isdigit():
                raise LoyaltyError("Invalid reward selection.")
            rid = int(raw_rid)
            if not cfg.allow_same_reward_repeat and rid in seen_reward_ids:
                raise LoyaltyError("This reward can only be redeemed once per order.")
            seen_reward_ids.add(rid)

            reward = (
                LoyaltyReward.objects.select_related("product", "variant")
                .filter(pk=rid)
                .first()
            )
            if not reward or not reward.is_active:
                raise LoyaltyError("The selected loyalty reward is no longer active.")
            if not reward.product or not reward.product.is_in_stock:
                raise LoyaltyError(f"Reward item '{reward.name}' is currently out of stock.")
            if reward.variant and not reward.variant.is_available:
                raise LoyaltyError(
                    f"Reward size '{reward.variant.name}' for '{reward.product.name}' is currently unavailable."
                )

            mod_ids = entry.get("modifierIds") or entry.get("modifier_ids") or entry.get("selectedModifierOptionIds") or []
            clean_mods = [int(m) for m in mod_ids if str(m).isdigit()]
            resolved.append((reward, clean_mods))
            total_points_needed += int(reward.points_required)

        account = cls.get_or_create_account(user, lock=False)
        if account.current_balance < total_points_needed:
            raise LoyaltyError(
                f"Insufficient points balance. You need {total_points_needed} pts but currently have {account.current_balance} pts."
            )

        return resolved, total_points_needed

    @classmethod
    def deduct_redemptions_for_order(
        cls,
        order,
        user,
        rewards: List[LoyaltyReward],
    ) -> int:
        """
        Atomically locks user's loyalty account, verifies sufficient points under lock,
        deducts points, and records immutable REDEMPTION ledger rows tied to the order.
        Must be called inside transaction.atomic().
        """
        if not rewards:
            return 0
        if not user or not getattr(user, "is_authenticated", False):
            raise LoyaltyError("Authentication is required to redeem rewards.")

        cfg = cls.get_settings()
        if not cfg.is_enabled:
            raise LoyaltyError("The Hoagy House Rewards programme is currently paused.")

        total_points_needed = sum(int(r.points_required) for r in rewards)
        with transaction.atomic():
            account = cls.get_or_create_account(user, lock=True)
            if account.current_balance < total_points_needed:
                raise LoyaltyError(
                    f"Insufficient loyalty points ({account.current_balance} pts available, {total_points_needed} pts required)."
                )

            for idx, reward in enumerate(rewards, start=1):
                idem_key = f"redeem:order:{order.id}:idx:{idx}:reward:{reward.id}"
                if LoyaltyTransaction.objects.filter(idempotency_key=idem_key).exists():
                    continue
                pts = int(reward.points_required)
                account.current_balance -= pts
                account.lifetime_redeemed += pts
                account.save(update_fields=["current_balance", "lifetime_redeemed", "updated_at"])

                LoyaltyTransaction.objects.create(
                    account=account,
                    order=order,
                    reward=reward,
                    transaction_type="REDEEMED",
                    points_delta=-pts,
                    balance_after=account.current_balance,
                    eligible_spend_cents=0,
                    description=f"Redeemed {reward.name} on Order {order.order_number}",
                    idempotency_key=idem_key,
                )

            order.points_redeemed = total_points_needed
            from orders.models import ApplicationOrder
            ApplicationOrder.objects.filter(pk=order.pk).update(points_redeemed=total_points_needed)
            return total_points_needed

    @classmethod
    def credit_order_points(cls, order) -> Optional[LoyaltyTransaction]:
        """
        Idempotently credits loyalty points for a confirmed & paid authenticated order.
        Repeated webhooks, polling, or status transitions cannot double-credit.
        """
        if not order or not order.user_id:
            return None
        if order.payment_status != "PAID" or order.status == "CANCELLED":
            return None

        cfg = cls.get_settings()
        if not cfg.is_enabled:
            return None

        idem_key = f"earn:order:{order.id}"
        with transaction.atomic():
            existing = LoyaltyTransaction.objects.filter(idempotency_key=idem_key).first()
            if existing:
                return existing

            eligible_cents = cls.get_order_eligible_spend_cents(order, cfg)
            points = cls.calculate_points_for_spend(eligible_cents, cfg)
            if points <= 0:
                return None

            account = cls.get_or_create_account(order.user, lock=True)
            account.current_balance += points
            account.lifetime_earned += points
            account.save(update_fields=["current_balance", "lifetime_earned", "updated_at"])

            tx = LoyaltyTransaction.objects.create(
                account=account,
                order=order,
                transaction_type="EARNED",
                points_delta=points,
                balance_after=account.current_balance,
                eligible_spend_cents=eligible_cents,
                description=f"Earned {points} pts on Order {order.order_number} (${eligible_cents / 100:.2f} eligible spend)",
                idempotency_key=idem_key,
            )

            from orders.models import ApplicationOrder
            order.points_earned = points
            ApplicationOrder.objects.filter(pk=order.pk).update(points_earned=points)
            return tx

    @classmethod
    def reverse_order_loyalty(cls, order, reason: str = "") -> Dict[str, int]:
        """
        Idempotently handles cancellations, failed payments, and refunds:
        - Reverses previously earned points without pushing wallet negative.
        - Restores points spent on redeemed rewards on the order.
        """
        if not order or not order.user_id:
            return {"earned_reversed": 0, "redeemed_restored": 0}

        earned_reversed = 0
        redeemed_restored = 0

        with transaction.atomic():
            account = cls.get_or_create_account(order.user, lock=True)

            # 1) Restore redeemed points if not already restored
            redemption_txs = LoyaltyTransaction.objects.filter(
                order=order, transaction_type="REDEEMED"
            )
            total_redeemed_on_order = sum(abs(t.points_delta) for t in redemption_txs)
            restore_idem = f"refund_redeem:order:{order.id}"
            if total_redeemed_on_order > 0 and not LoyaltyTransaction.objects.filter(idempotency_key=restore_idem).exists():
                account.current_balance += total_redeemed_on_order
                account.lifetime_redeemed = max(0, account.lifetime_redeemed - total_redeemed_on_order)
                account.save(update_fields=["current_balance", "lifetime_redeemed", "updated_at"])

                LoyaltyTransaction.objects.create(
                    account=account,
                    order=order,
                    transaction_type="REDEMPTION_REFUND",
                    points_delta=total_redeemed_on_order,
                    balance_after=account.current_balance,
                    eligible_spend_cents=0,
                    description=f"Restored {total_redeemed_on_order} redeemed pts from Order {order.order_number}",
                    reason=reason or f"Order {order.status} / Payment {order.payment_status}",
                    idempotency_key=restore_idem,
                )
                redeemed_restored = total_redeemed_on_order

            # 2) Reverse earned points if not already reversed
            earned_tx = LoyaltyTransaction.objects.filter(
                order=order, transaction_type="EARNED"
            ).first()
            reverse_idem = f"reverse_earn:order:{order.id}"
            if earned_tx and earned_tx.points_delta > 0 and not LoyaltyTransaction.objects.filter(idempotency_key=reverse_idem).exists():
                deduct = min(int(earned_tx.points_delta), int(account.current_balance))
                account.current_balance -= deduct
                account.lifetime_earned = max(0, account.lifetime_earned - deduct)
                account.save(update_fields=["current_balance", "lifetime_earned", "updated_at"])

                note = reason or f"Order {order.status} / Payment {order.payment_status}"
                if deduct < earned_tx.points_delta:
                    note = f"{note} (clamped from {earned_tx.points_delta} to {deduct} to keep balance >= 0)"

                LoyaltyTransaction.objects.create(
                    account=account,
                    order=order,
                    transaction_type="EARN_REVERSAL",
                    points_delta=-deduct,
                    balance_after=account.current_balance,
                    eligible_spend_cents=earned_tx.eligible_spend_cents,
                    description=f"Reversed {deduct} earned pts on Order {order.order_number}",
                    reason=note[:255],
                    idempotency_key=reverse_idem,
                )
                earned_reversed = deduct

        return {
            "earned_reversed": earned_reversed,
            "redeemed_restored": redeemed_restored,
        }

    @classmethod
    def adjust_points_by_admin(
        cls,
        user,
        points_delta: int,
        reason: str,
        admin_user=None,
    ) -> LoyaltyTransaction:
        clean_reason = (reason or "").strip()
        if not clean_reason:
            raise LoyaltyError("A mandatory reason is required for manual point adjustments.")
        delta = int(points_delta)
        if delta == 0:
            raise LoyaltyError("Point adjustment must be non-zero.")

        with transaction.atomic():
            account = cls.get_or_create_account(user, lock=True)
            next_balance = int(account.current_balance) + delta
            if next_balance < 0:
                raise LoyaltyError(
                    f"Cannot deduct {abs(delta)} pts: customer only has {account.current_balance} pts (negative balance disallowed)."
                )
            account.current_balance = next_balance
            if delta > 0:
                account.lifetime_earned += delta
            account.save(update_fields=["current_balance", "lifetime_earned", "updated_at"])

            return LoyaltyTransaction.objects.create(
                account=account,
                created_by=admin_user,
                transaction_type="ADMIN_ADJUSTMENT",
                points_delta=delta,
                balance_after=account.current_balance,
                description=f"Admin adjustment ({'+' if delta > 0 else ''}{delta} pts)",
                reason=clean_reason[:255],
            )

    @classmethod
    def sync_order_loyalty(cls, order) -> None:
        if not order or not order.user_id:
            return
        if order.status == "CANCELLED" or order.payment_status in ("REFUNDED", "FAILED"):
            cls.reverse_order_loyalty(order)
        elif order.payment_status == "PAID":
            cls.credit_order_points(order)

    @classmethod
    def get_analytics_summary(cls) -> Dict:
        issued = (
            LoyaltyTransaction.objects.filter(transaction_type="EARNED").aggregate(total=Sum("points_delta"))["total"]
            or 0
        )
        redeemed = abs(
            LoyaltyTransaction.objects.filter(transaction_type="REDEEMED").aggregate(total=Sum("points_delta"))["total"]
            or 0
        )
        outstanding = (
            CustomerLoyaltyAccount.objects.aggregate(total=Sum("current_balance"))["total"] or 0
        )
        enrolled = CustomerLoyaltyAccount.objects.count()
        rewards_claimed = LoyaltyTransaction.objects.filter(transaction_type="REDEEMED").count()
        from django.db.models import Count
        top_rewards = list(
            LoyaltyTransaction.objects.filter(transaction_type="REDEEMED", reward__isnull=False)
            .values("reward__name")
            .annotate(claim_count=Count("id"))
            .order_by("-claim_count")[:5]
        )
        return {
            "total_points_issued": int(issued),
            "total_points_redeemed": int(redeemed),
            "outstanding_points": int(outstanding),
            "enrolled_customers": int(enrolled),
            "rewards_redeemed_count": int(rewards_claimed),
            "top_rewards": top_rewards,
        }
