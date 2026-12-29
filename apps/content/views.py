from django.utils import timezone
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny
from content.models import (
    SiteSettings,
    HomepageHero,
    HomepageAbout,
    HomepageCategoryCard,
    AnnouncementBanner,
    DealCategory,
    DealItem,
)
from content.serializers import (
    SiteSettingsSerializer,
    HomepageHeroSerializer,
    HomepageAboutSerializer,
    HomepageCategoryCardSerializer,
    AnnouncementBannerSerializer,
    DealCategorySerializer,
    DealItemSerializer,
)


class HomepageContentView(APIView):
    """
    Returns complete dynamic Homepage CMS payload: site settings, hero, about section,
    8 independent homepage category cards, and active promotional banners.
    """
    permission_classes = [AllowAny]

    def get(self, request):
        ctx = {"request": request}
        site = SiteSettings.objects.first()
        hero = HomepageHero.objects.filter(is_active=True).first()
        about = HomepageAbout.objects.filter(is_active=True).first()
        cards = HomepageCategoryCard.objects.filter(is_visible=True).select_related("target_category")
        banners = AnnouncementBanner.objects.filter(is_active=True)

        return Response({
            "siteSettings": SiteSettingsSerializer(site, context=ctx).data if site else None,
            "hero": HomepageHeroSerializer(hero, context=ctx).data if hero else None,
            "about": HomepageAboutSerializer(about, context=ctx).data if about else None,
            "homepageCategories": HomepageCategoryCardSerializer(cards, many=True, context=ctx).data,
            "banners": AnnouncementBannerSerializer(banners, many=True, context=ctx).data,
        })


class HomepageCategoryCardListView(APIView):
    """
    Dedicated endpoint returning visible Homepage Category Cards (8 cards).
    """
    permission_classes = [AllowAny]

    def get(self, request):
        cards = HomepageCategoryCard.objects.filter(is_visible=True).select_related("target_category")
        return Response(HomepageCategoryCardSerializer(cards, many=True, context={"request": request}).data)


class DealsPromotionsView(APIView):
    """
    Returns active Deal Sub-Categories (e.g. 10% Offer, Combo Offers, etc.)
    and valid active Promotion / Deal items managed dynamically in Django Admin.
    """
    permission_classes = [AllowAny]

    def get(self, request):
        now = timezone.now()
        ctx = {"request": request, "now": now}
        cat_slug = (request.query_params.get("category") or "").strip()

        categories_qs = DealCategory.objects.filter(is_active=True).prefetch_related(
            "deals__coupon",
            "deals__linked_product__category",
            "deals__target_category",
        ).order_by("sort_order", "name")

        deals_qs = DealItem.objects.filter(
            is_active=True,
            deal_category__is_active=True,
        ).select_related(
            "deal_category",
            "coupon",
            "linked_product__category",
            "target_category",
        )
        if cat_slug and cat_slug != "all":
            deals_qs = deals_qs.filter(deal_category__slug=cat_slug)

        valid_deals = [d for d in deals_qs if d.is_currently_valid(now)]

        return Response({
            "categories": DealCategorySerializer(categories_qs, many=True, context=ctx).data,
            "deals": DealItemSerializer(valid_deals, many=True, context=ctx).data,
        })
