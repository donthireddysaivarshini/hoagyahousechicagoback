# 07. Authentication Architecture & User Lifecycle

## 1. Overview
The Hoagy House Chicago authentication architecture balances two critical priorities:
1. **Low-Friction Customer Experience**: Fast food ordering must never hit a login barrier. The system provides Google One-Tap social sign-in alongside first-class **Guest Checkout**.
2. **Account Retention & Convenience**: Authenticated customers enjoy stored delivery addresses, instant reordering, and unified order histories across mobile and desktop.

---

## 2. Authentication Strategy
Following the battle-tested pattern audited in `reference_projects/shruthis-backend/`:
- **Identity Provider**: Google OAuth 2.0 (Google Identity Services).
- **Django Engine**: `django-allauth` combined with `dj-rest-auth` and `djangorestframework-simplejwt`.
- **Primary Identity Field**: `email` (case-insensitive normalized). No traditional username exists.
- **Tokens**: Stateless JSON Web Tokens (JWT) adhering to RFC 7519.
  - `access_token`: Short-lived (15 minutes). Sent in `Authorization: Bearer <token>` header.
  - `refresh_token`: Long-lived (7 days). Stored securely with token rotation and blacklisting on logout.

---

## 3. Google OAuth 2.0 Token Handoff Flow

```mermaid
sequenceDiagram
    autonumber
    actor User as Customer
    participant Frontend as React SPA (AuthModal)
    participant Google as Google Identity Services
    participant API as Django Backend (/api/auth/google/)
    participant DB as PostgreSQL / User DB

    User->>Frontend: Clicks "Sign in with Google"
    Frontend->>Google: Opens Google One-Tap / OAuth Popup
    User->>Google: Consents to share email & profile
    Google-->>Frontend: Returns Google OAuth Access Token / ID Token
    
    Frontend->>API: POST /api/auth/google/ { "access_token": "ya29.a0AfH..." }
    API->>Google: Verifies token with Google TokenInfo API (checks audience & validity)
    Google-->>API: Returns { "sub": "104928...", "email": "customer@gmail.com", "name": "Elena Smith" }
    
    API->>DB: Query CustomUser by email or google_sub
    alt User Does Not Exist
        API->>DB: Creates new CustomUser (email, full_name, google_sub)
    else User Exists
        API->>DB: Updates google_sub and last_login timestamp
    end
    
    API->>API: SimpleJWT generates (access_token, refresh_token)
    API-->>Frontend: HTTP 200 { access, refresh, user: { id, email, fullName } }
    Frontend->>Frontend: Stores tokens in AuthContext / Secure Storage
    Frontend-->>User: UI updates to show User Profile & Saved Addresses
```

---

## 4. Custom User & Saved Address Models

### 4.1 CustomUser Attributes
```python
class CustomUser(AbstractBaseUser, PermissionsMixin):
    email = models.EmailField(unique=True, db_index=True)
    full_name = models.CharField(max_length=255, blank=True)
    phone_number = models.CharField(max_length=20, blank=True)
    google_sub = models.CharField(max_length=255, unique=True, null=True, blank=True)
    is_staff = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    date_joined = models.DateTimeField(default=timezone.now)

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = []
```

### 4.2 SavedAddress Constraints (Max 3 Addresses)
To maintain clean customer data and prevent address clutter:
- Each customer can save up to **3 addresses** (e.g. "Home", "Work", "Mom's House").
- A database-level or serializer-level validator enforces:
```python
if user.saved_addresses.count() >= 3 and not self.instance:
    raise ValidationError("You may save a maximum of 3 delivery addresses.")
```

---

## 5. Guest Checkout & Post-Order Account Reconciliation

A common customer friction point is ordering as a guest and later creating an account. Hoagy House solves this through **Email Reconciliation**:
1. When a guest checks out, their `guest_email` and `guest_phone` are recorded on the `Order`.
2. When a user subsequently signs up or signs in via Google OAuth matching that email:
   - A background signal or query matches unassigned historical orders where `guest_email.lower() == user.email.lower()`.
   - The orders are linked (`order.user = user`), immediately populating the customer's order history dashboard.

---

## 6. Role-Based Access Control (RBAC)

| Role | Access Permissions |
| :--- | :--- |
| **Anonymous / Guest** | Browse public menu, calculate cart pricing, create orders, process card payments, track orders via order number + phone match. |
| **Registered Customer** | All guest permissions + save delivery addresses, view order history, 1-click reorder. |
| **Kitchen Staff (`is_staff = True`)** | Access to Django Admin / Kitchen Console; can view live order queue, update order states (`CONFIRMED` -> `PREPARING` -> `READY`), and toggle item availability (86-list). |
| **Store Owner / Superuser (`is_superuser = True`)** | Full system administration, menu item creation, modifier editing, coupon configuration, tax adjustments, payment refund authorization. |
