import os
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.contrib.auth import login, logout, get_user_model

User = get_user_model()


class GoogleAuthView(APIView):
    """
    Verifies Google Identity Services ID token, authenticates customer,
    and establishes secure session / returns user details.
    """
    def post(self, request):
        id_token_str = request.data.get("id_token")
        if not id_token_str:
            return Response({"error": "Missing Google ID token."}, status=status.HTTP_400_BAD_REQUEST)

        # Google token verification
        google_client_id = os.getenv("GOOGLE_CLIENT_ID")
        try:
            from google.oauth2 import id_token
            from google.auth.transport import requests as google_requests

            id_info = id_token.verify_oauth2_token(
                id_token_str, google_requests.Request(), google_client_id
            )
            email = id_info.get("email")
            google_sub = id_info.get("sub")
            full_name = id_info.get("name", "")
            avatar_url = id_info.get("picture", "")
        except Exception as e:
            return Response(
                {"error": f"Invalid Google authentication token: {str(e)}"},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        if not email:
            return Response({"error": "Google account did not return a verified email."}, status=status.HTTP_400_BAD_REQUEST)

        email = email.lower().strip()
        user, created = User.objects.get_or_create(
            email=email,
            defaults={
                "full_name": full_name,
                "google_sub": google_sub,
                "avatar_url": avatar_url,
            },
        )

        if not created:
            updated = False
            if google_sub and not user.google_sub:
                user.google_sub = google_sub
                updated = True
            if avatar_url and not user.avatar_url:
                user.avatar_url = avatar_url
                updated = True
            if full_name and not user.full_name:
                user.full_name = full_name
                updated = True
            if updated:
                user.save()

        login(request, user)

        return Response({
            "success": True,
            "user": {
                "id": user.id,
                "email": user.email,
                "name": user.full_name or user.email,
                "avatar": user.avatar_url,
                "phone": user.phone_number,
            },
        }, status=status.HTTP_200_OK)


class CurrentUserView(APIView):
    def get(self, request):
        if not request.user.is_authenticated:
            return Response({"authenticated": False})

        return Response({
            "authenticated": True,
            "user": {
                "id": request.user.id,
                "email": request.user.email,
                "name": request.user.full_name or request.user.email,
                "avatar": getattr(request.user, "avatar_url", ""),
                "phone": getattr(request.user, "phone_number", ""),
                "is_staff": request.user.is_staff,
            },
        })


class LogoutView(APIView):
    def post(self, request):
        logout(request)
        return Response({"success": True, "message": "Logged out successfully."})
