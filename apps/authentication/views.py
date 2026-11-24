import os
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.contrib.auth import login, logout
from django.contrib.auth.models import User
from authentication.models import CustomerProfile


class GoogleAuthView(APIView):
    """
    Verifies Google Identity Services ID token, authenticates customer,
    and establishes secure session.
    """
    def post(self, request):
        id_token_str = request.data.get("id_token")
        if not id_token_str:
            return Response({"error": "Missing Google ID token."}, status=status.HTTP_400_BAD_REQUEST)

        # In local development/mock testing or production Google token verification
        google_client_id = os.getenv("GOOGLE_CLIENT_ID")
        try:
            from google.oauth2 import id_token
            from google.auth.transport import requests as google_requests

            id_info = id_token.verify_oauth2_token(
                id_token_str, google_requests.Request(), google_client_id
            )
            email = id_info.get("email")
            google_sub = id_info.get("sub")
            first_name = id_info.get("given_name", "")
            last_name = id_info.get("family_name", "")
            avatar_url = id_info.get("picture", "")
        except Exception as e:
            # If Google token verification fails or client_id is not yet registered
            return Response(
                {"error": f"Invalid Google authentication token: {str(e)}"},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        if not email:
            return Response({"error": "Google account did not return a verified email."}, status=status.HTTP_400_BAD_REQUEST)

        user, created = User.objects.get_or_create(
            username=email,
            defaults={
                "email": email,
                "first_name": first_name,
                "last_name": last_name,
            },
        )

        profile, _ = CustomerProfile.objects.get_or_create(
            user=user,
            defaults={
                "google_sub": google_sub,
                "avatar_url": avatar_url,
            },
        )

        login(request, user)

        return Response({
            "success": True,
            "user": {
                "id": user.id,
                "email": user.email,
                "name": user.get_full_name() or user.username,
                "avatar": profile.avatar_url,
            },
        }, status=status.HTTP_200_OK)


class CurrentUserView(APIView):
    def get(self, request):
        if not request.user.is_authenticated:
            return Response({"authenticated": False})

        profile = getattr(request.user, "profile", None)
        return Response({
            "authenticated": True,
            "user": {
                "id": request.user.id,
                "email": request.user.email,
                "name": request.user.get_full_name() or request.user.username,
                "avatar": profile.avatar_url if profile else "",
                "phone": profile.phone_number if profile else "",
            },
        })


class LogoutView(APIView):
    def post(self, request):
        logout(request)
        return Response({"success": True, "message": "Logged out successfully."})
