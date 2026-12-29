from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from loyalty.models import LoyaltyReward, LoyaltyTransaction
from loyalty.serializers import (
    CustomerLoyaltyAccountSerializer,
    LoyaltyRewardSerializer,
    LoyaltySettingsSerializer,
    LoyaltyTransactionSerializer,
)
from loyalty.services import LoyaltyService


def _build_public_loyalty_payload(request):
    cfg = LoyaltyService.get_settings()
    rewards_qs = (
        LoyaltyReward.objects.select_related("product", "variant")
        .prefetch_related("product__modifier_settings__modifier_group__options", "product__modifier_groups__options")
        .filter(is_active=True, product__is_in_stock=True)
        .order_by("-is_primary_featured", "display_order", "points_required", "id")
    )
    active_rewards = [r for r in rewards_qs if r.is_redeemable_now]
    primary_reward = next((r for r in active_rewards if r.is_primary_featured), None) or (
        active_rewards[0] if active_rewards else None
    )
    ctx = {"request": request, "primary_reward": primary_reward}
    serialized_rewards = LoyaltyRewardSerializer(active_rewards, many=True, context=ctx).data
    serialized_settings = LoyaltySettingsSerializer(cfg, context=ctx).data
    primary_data = LoyaltyRewardSerializer(primary_reward, context=ctx).data if primary_reward else None
    return {
        "settings": serialized_settings,
        "primaryReward": primary_data,
        "rewards": serialized_rewards,
    }


def _compute_progress(balance: int, rewards_list: list, primary_reward: dict | None):
    target = primary_reward
    if not target and rewards_list:
        target = rewards_list[0]
    if not target:
        return {
            "targetRewardName": "Reward",
            "pointsRequired": 0,
            "currentPoints": balance,
            "pointsRemaining": 0,
            "progressPercent": 0,
            "isUnlocked": False,
        }
    req = max(1, int(target["pointsRequired"]))
    remaining = max(0, req - balance)
    pct = min(100, int(round((balance / req) * 100)))
    return {
        "targetRewardId": target["id"],
        "targetRewardName": target["name"],
        "pointsRequired": req,
        "currentPoints": balance,
        "pointsRemaining": remaining,
        "progressPercent": pct,
        "isUnlocked": balance >= req,
    }


class LoyaltyConfigView(APIView):
    """
    Public endpoint returning dynamic loyalty settings, promotional messaging,
    and currently available catalog-linked rewards.
    """
    permission_classes = [AllowAny]

    def get(self, request):
        return Response(_build_public_loyalty_payload(request))


class LoyaltyAccountView(APIView):
    """
    Authenticated customer loyalty dashboard payload: balance, lifetime stats,
    progress toward next/primary reward, unlocked rewards, and recent ledger entries.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        public_payload = _build_public_loyalty_payload(request)
        account = LoyaltyService.get_or_create_account(request.user, lock=False)
        tx_qs = (
            LoyaltyTransaction.objects.filter(account=account)
            .select_related("order", "reward")
            .order_by("-created_at", "-id")[:50]
        )
        progress = _compute_progress(
            account.current_balance,
            public_payload["rewards"],
            public_payload["primaryReward"],
        )
        unlocked_rewards = [
            r for r in public_payload["rewards"] if account.current_balance >= r["pointsRequired"]
        ]
        return Response({
            **public_payload,
            "account": CustomerLoyaltyAccountSerializer(account).data,
            "progress": progress,
            "unlockedRewards": unlocked_rewards,
            "transactions": LoyaltyTransactionSerializer(tx_qs, many=True).data,
        })


class LoyaltyTransactionsView(APIView):
    """
    Full transaction history ledger for the currently authenticated user.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        account = LoyaltyService.get_or_create_account(request.user, lock=False)
        tx_qs = (
            LoyaltyTransaction.objects.filter(account=account)
            .select_related("order", "reward")
            .order_by("-created_at", "-id")
        )
        return Response(LoyaltyTransactionSerializer(tx_qs, many=True).data)
