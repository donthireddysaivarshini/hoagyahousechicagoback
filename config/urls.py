from django.contrib import admin
from django.urls import path, include, re_path
from django.conf import settings
from django.conf.urls.static import static
from django.views.static import serve
from rest_framework.response import Response
from rest_framework.decorators import api_view
from authentication.views import SavedAddressViewSet


@api_view(["GET"])
def health_check(request):
    return Response({
        "status": "healthy",
        "service": "Hoagy House Chicago Backend API",
        "clover_env": getattr(settings, "CLOVER_ENV", "sandbox"),
        "version": "1.0.0",
    })


urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", health_check, name="health-check"),
    path("api/v1/health/", health_check, name="health-check-v1"),

    # Both /api/ and /api/v1/ supported for frontend compatibility
    path("api/catalog/", include("catalog.urls")),
    path("api/v1/catalog/", include("catalog.urls")),

    path("api/content/", include("content.urls")),
    path("api/v1/content/", include("content.urls")),
    
    path("api/cart/", include("cart.urls")),
    path("api/v1/cart/", include("cart.urls")),
    
    path("api/payments/", include("payments.urls")),
    path("api/v1/payments/", include("payments.urls")),
    
    path("api/orders/", include("orders.urls")),
    path("api/v1/orders/", include("orders.urls")),
    
    path("api/auth/", include("authentication.urls")),
    path("api/v1/auth/", include("authentication.urls")),

    path("api/loyalty/", include("loyalty.urls")),
    path("api/v1/loyalty/", include("loyalty.urls")),

    # Direct address endpoints for convenience
    path(
        "api/addresses/",
        SavedAddressViewSet.as_view({"get": "list", "post": "create"}),
        name="direct-address-list",
    ),
    path(
        "api/addresses/<int:pk>/",
        SavedAddressViewSet.as_view(
            {"get": "retrieve", "put": "update", "patch": "partial_update", "delete": "destroy"}
        ),
        name="direct-address-detail",
    ),
    path(
        "api/v1/addresses/",
        SavedAddressViewSet.as_view({"get": "list", "post": "create"}),
        name="direct-address-list-v1",
    ),
    path(
        "api/v1/addresses/<int:pk>/",
        SavedAddressViewSet.as_view(
            {"get": "retrieve", "put": "update", "patch": "partial_update", "delete": "destroy"}
        ),
        name="direct-address-detail-v1",
    ),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
else:
    urlpatterns += [
        re_path(r"^media/(?P<path>.*)$", serve, {"document_root": settings.MEDIA_ROOT}),
    ]
