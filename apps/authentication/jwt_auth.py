from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import AuthenticationFailed, InvalidToken, TokenError


class SafeJWTAuthentication(JWTAuthentication):
    """
    Ignores expired/invalid Bearer tokens during authentication so public
    AllowAny endpoints (catalog, content, cart, payment config) still work
    even if a browser retains a stale token in localStorage. Protected
    IsAuthenticated endpoints still reject anonymous requests with HTTP 401.
    """

    def authenticate(self, request):
        try:
            return super().authenticate(request)
        except (InvalidToken, AuthenticationFailed, TokenError):
            return None
