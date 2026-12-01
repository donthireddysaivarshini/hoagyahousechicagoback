# Google Authentication & Route Guard Audit — Hoagy House Chicago

## 1. Comparison: Reference Project (`Shruthi's Choice`) vs. Hoagy House

### 1.1 How `Shruthi's Choice` Implements Authentication
Inspecting `reference_projects/shruthis-backend/core/settings.py` and `accounts/views.py`:
- Uses `django-allauth` (`GoogleOAuth2Adapter`, `OAuth2Client`) + `dj-rest-auth` (`SocialLoginView`) + `djangorestframework-simplejwt`.
- `GoogleLogin(SocialLoginView)` sets `callback_url = "postmessage"` for SPA OAuth code exchange and enables:
  - `OAUTH_PKCE_ENABLED = True`
  - `SOCIALACCOUNT_EMAIL_AUTHENTICATION = True`
  - `SOCIALACCOUNT_EMAIL_AUTHENTICATION_AUTO_CONNECT = True` (links existing email accounts seamlessly)
  - `SOCIALACCOUNT_JWT_LEEWAY = 300` (guards against minor server clock skew)
- Returns SimpleJWT tokens (`access`, `refresh`) + serialized `UserSerializer` details via `REST_AUTH = {'USE_JWT': True}`.
- `SavedAddressViewSet` explicitly sets `pagination_class = None` so the bounded max-3 list is never wrapped in `{count, results}`.

### 1.2 Current Hoagy House Implementation Status

| Component | Backend (`backend/apps/authentication/`) | Frontend (`HoagyHouseChicago/src/`) | Audit Finding |
| :--- | :--- | :--- | :--- |
| **User Model** | `CustomUser` (`email` as `USERNAME_FIELD`, `google_sub`, `avatar_url`, `phone_number`) | N/A | **Complete**. Well-structured email-based identity. |
| **Google OAuth Endpoint** | `GoogleAuthView` (`POST /api/auth/google/`) verifies `id_token` via `google.oauth2.id_token`, creates/links `CustomUser`, runs `reconcile_guest_orders`, returns SimpleJWT `access` & `refresh`. | `LoginPage.tsx` (`handleGoogleSignIn`) and `RegisterPage.tsx` (`handleGoogleSignUp`) **do NOT call `/api/auth/google/` or load Google Identity Services** — both only run a `setTimeout(..., 700)` mock! | **Critical Gap**: Frontend Google button is purely simulated. Also, `GoogleAuthView` contains a local test shortcut (`id_token_str.startswith("mock_token_")`) that MUST be restricted strictly to `if settings.DEBUG:` or unit tests so it cannot be abused in production! |
| **Standard Email Auth** | Not exposed as REST login/register endpoints yet (`allauth` / `CustomTokenObtainPairView` / `RegisterView` not wired in `authentication/urls.py`). | `LoginPage.tsx` & `RegisterPage.tsx` prefill `"alex.morgan@example.com"` and run `setTimeout` instead of calling Django! | **Gap**: Either support email+password via `TokenObtainPairView` + `RegisterView` (as in Shruthi's Choice) OR clarify if Google-only + Guest checkout is desired. |
| **Session Persistence & Profile** | `CurrentUserView` (`GET/PATCH /api/auth/me/`, `/profile/`) + `SavedAddressViewSet` + `TokenRefreshView`. | No `AuthContext` exists! `App.tsx` does not track `isAuthenticated`, `user`, or `intendedDestination`. `ProfilePage.tsx` displays hardcoded `"Alex Morgan"`. | **Critical Gap**: Refreshing the page loses all authentication context; `OrdersPage` and `ProfilePage` do not read authenticated user state. |
| **Navigation Guards (Flows A–D)** | API `IsAuthenticated` on `/addresses/` & PATCH `/me/`. | None! Any visitor can open `/profile` unauthenticated (sees fake `"Alex Morgan"`), and logged-in users can open `/login`. | **Critical Gap**: All 4 navigation guard rules (A, B, C, D) are unimplemented. |
| **AllAuth SocialApp Config** | `SOCIALACCOUNT_PROVIDERS` for Google not yet configured in `settings.py`; `SECURE_CROSS_ORIGIN_OPENER_POLICY = "same-origin-allow-popups"` missing. | Google Client ID (`VITE_GOOGLE_CLIENT_ID`) missing from `.env.example`. | Must configure `COOP` header (`same-origin-allow-popups`) so Google Sign-In popup/One-Tap doesn't fail browser opener checks. |

---

## 2. Target Navigation & Authorization Architecture (Flows A–D)

```mermaid
flowchart TD
    A["User visits Profile / Saved Addresses"] --> CheckA{"Authenticated?"}
    CheckA -- "No" --> RedirLogin["Redirect to /auth (store redirectTo='/profile')"]
    CheckA -- "Yes" --> ShowProfile["Render ProfilePage with /api/auth/me/ & /api/auth/addresses/"]

    L["User visits /login or /register"] --> CheckC{"Already Authenticated?"}
    CheckC -- "Yes" --> RedirAcct["Flow C: Redirect immediately to /profile"]
    CheckC -- "No" --> ShowAuth["Render LoginPage / RegisterPage + Google GSI Button"]

    ShowAuth --> SubmitG["Google Sign-In / Login Success"]
    SubmitG --> StoreJWT["Store JWT + hydrate AuthContext + reconcile guest orders"]
    StoreJWT --> Dest{"Flow B: Had redirectTo?"}
    Dest -- "Yes" --> GoTarget["Navigate to originally requested destination"]
    Dest -- "No" --> GoProfile["Navigate to /profile (Account)"]

    Logout["User clicks Sign Out (Flow D)"] --> ClearAuth["POST /api/auth/logout/ + Clear JWT & AuthContext"]
    ClearAuth --> GoHome["Return to Public Storefront / Home"]
```

---

## 3. Required Backend & Frontend Remediation (For Phase Approval)
1. **Security Fix in `GoogleAuthView`**: Guard any `mock_token_` helper behind `settings.TESTING` (never active in runtime `views.py`), configure Google `SocialApp` / `GOOGLE_CLIENT_ID` verification cleanly, and add `SECURE_CROSS_ORIGIN_OPENER_POLICY = "same-origin-allow-popups"` in `settings.py`.
2. **Reuse from Shruthi's Choice**: Adopt `RegisterView`, `CustomTokenObtainPairView`, JWT `LEEWAY`, and automatic email connect patterns alongside `GoogleAuthView`.
3. **Frontend `AuthContext`**: Add central auth provider wrapping `App.tsx`, hydrating user session on boot via `GET /api/auth/me/`, refreshing JWT automatically on `401`, and enforcing Route Guards A, B, C, and D without changing the visual design of `LoginPage.tsx` or `RegisterPage.tsx`.
