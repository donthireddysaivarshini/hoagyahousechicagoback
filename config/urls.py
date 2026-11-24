from django.contrib import admin
from django.urls import path, include
from rest_framework.response import Response
from rest_framework.decorators import api_view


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
    
    path("api/cart/", include("cart.urls")),
    path("api/v1/cart/", include("cart.urls")),
    
    path("api/payments/", include("payments.urls")),
    path("api/v1/payments/", include("payments.urls")),
    
    path("api/orders/", include("orders.urls")),
    path("api/v1/orders/", include("orders.urls")),
    
    path("api/auth/", include("authentication.urls")),
    path("api/v1/auth/", include("authentication.urls")),
]
