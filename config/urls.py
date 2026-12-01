from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from rest_framework.response import Response
from rest_framework.decorators import api_view
from authentication.views import SavedAddressListCreateView, SavedAddressDetailView


@api_view(["GET"])
def health_check(request):
    return Response({
        "status": "healthy",
        "service": "Hoagy House Chicago Backend API",
        "clover_env": "sandbox",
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

    # Direct address endpoints for convenience
    path("api/addresses/", SavedAddressListCreateView.as_view(), name="direct-address-list"),
    path("api/addresses/<int:pk>/", SavedAddressDetailView.as_view(), name="direct-address-detail"),
    path("api/v1/addresses/", SavedAddressListCreateView.as_view(), name="direct-address-list-v1"),
    path("api/v1/addresses/<int:pk>/", SavedAddressDetailView.as_view(), name="direct-address-detail-v1"),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
