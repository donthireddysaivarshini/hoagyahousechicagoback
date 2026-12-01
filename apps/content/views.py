from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny
from content.models import (
    SiteSettings,
    HomepageHero,
    HomepageAbout,
    HomepageCategoryCard,
    AnnouncementBanner,
)
from content.serializers import (
    SiteSettingsSerializer,
    HomepageHeroSerializer,
    HomepageAboutSerializer,
    HomepageCategoryCardSerializer,
    AnnouncementBannerSerializer,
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
