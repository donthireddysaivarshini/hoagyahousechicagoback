# 12. Security, Hardening & Production Deployment

## 1. Overview
The Hoagy House Chicago platform handles electronic financial transactions and customer location data. The security posture is designed according to industry standards: **PCI DSS SAQ-A**, OWASP Top 10 API Security Risks, and Django security best practices.

---

## 2. Security Controls & Architecture

### 2.1 PCI DSS SAQ-A Compliance
- **Zero Cardholder Storage**: No PAN, CVV, PIN, or magnetic stripe equivalent is ever written to disks, application logs, database tables, or memory heaps.
- **Hosted Fields**: Card capture is physically isolated within Clover's hosted iFrame domain (`checkout.clover.com`).
- **Encrypted Transmission**: All communication between customer browsers, Django servers, and Clover APIs requires TLS 1.3 encryption with strict cipher suites.

### 2.2 Django Security Hardening
In production (`settings.py`):
```python
# SSL & Cookie Security
SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_BROWSER_XSS_FILTER = True
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = 'DENY'
SECURE_HSTS_SECONDS = 31536000  # 1 year
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True

# CORS Whitelisting
CORS_ALLOWED_ORIGINS = [
    "https://hoagyhousechicago.com",
    "https://www.hoagyhousechicago.com",
]
CORS_ALLOW_CREDENTIALS = True
```

### 2.3 API Rate Limiting & Throttling
To protect against carding attacks, menu scraping, and denial-of-service attempts:
```python
REST_FRAMEWORK = {
    'DEFAULT_THROTTLE_CLASSES': [
        'rest_framework.throttling.AnonRateThrottle',
        'rest_framework.throttling.UserRateThrottle',
        'apps.payments.throttling.PaymentAttemptThrottle',
    ],
    'DEFAULT_THROTTLE_RATES': {
        'anon': '60/minute',
        'user': '300/minute',
        'payment_attempts': '5/minute',  # Strict limit on checkout card submission
    }
}
```

### 2.4 Secrets Management & Environment Isolation
All sensitive credentials are stored in `.env` files managed via `python-decouple` and never committed to Git:
```env
DJANGO_SECRET_KEY=super-secret-random-64-char-string
DEBUG=False
ALLOWED_HOSTS=api.hoagyhousechicago.com,localhost
DATABASE_URL=postgres://hoagy_user:password@db.internal:5432/hoagy_db
CLOVER_ENVIRONMENT=SANDBOX  # or PRODUCTION
CLOVER_API_KEY=clv_private_...
CLOVER_MERCHANT_ID=RBTV5BG94XV61
GOOGLE_OAUTH_CLIENT_ID=...apps.googleusercontent.com
GOOGLE_OAUTH_CLIENT_SECRET=...
```

---

## 3. Production Deployment Architecture

```mermaid
flowchart TD
    DNS["Cloudflare DNS & Edge CDN (DDoS Protection & SSL)"] --> Nginx["Nginx Reverse Proxy (Load Balancer & Static Caching)"]
    Nginx -- "Gunicorn WSGI (Unix Sockets)" --> Gunicorn["Gunicorn Application Workers (Django 5)"]
    Gunicorn --> Postgres[("PostgreSQL 16 High-Availability DB")]
    Gunicorn --> Redis[("Redis (Caching & Rate Limiting)")]
    Gunicorn -- "HTTPS Outbound" --> CloverCloud["Clover Payment Cloud"]
```

### Deployment Topology:
- **Web Server**: Nginx handling SSL termination, gzip/brotli compression, and proxying to Gunicorn via Unix sockets.
- **Application Server**: Gunicorn running 4–8 asynchronous/sync workers (`gunicorn config.wsgi:application --workers 4 --bind unix:/run/gunicorn.sock`).
- **Database**: PostgreSQL 16 with automatic daily backups, point-in-time recovery, and connection pooling (`pgbouncer`).
- **Process Supervisor**: Systemd service managing Gunicorn auto-restart on failure.
