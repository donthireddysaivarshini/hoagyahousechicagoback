# Media Upload & Centralized Storage Architecture — Hoagy House Chicago

## 1. Current Implementation Audit
Inspecting the attached `ProductAdmin` screenshot (`media_1796140629381_21c6fb31.png`), `backend/apps/catalog/models.py`, `backend/config/settings.py`, and `backend/config/urls.py`:
- **Current Defect**: `Category.icon` and `Product.img` are `CharField(max_length=255)` plain text fields holding relative frontend asset strings (e.g., `products/Hoagy House Cheesesteak Feast.webp`).
- **Missing File Upload & Preview**: Store managers cannot upload a photo, preview existing images, replace an image, or upload secondary product photos in Django Admin.
- **Missing Media Routing**: While `MEDIA_URL = 'media/'` and `MEDIA_ROOT = BASE_DIR / 'media'` exist in `backend/config/settings.py`:
  1. `backend/media/` directory does **not exist** on disk yet.
  2. `backend/config/urls.py` does **not** serve `settings.MEDIA_URL` during development (`static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)` is absent).
  3. `Pillow` (`PIL`) is not yet listed in `backend/requirements.txt` (required by Django `ImageField`).

---

## 2. Findings from Reference Project (`Shruthi's Choice`)
Reviewing `reference_projects/shruthis-backend/store/models.py`, `store/admin.py`, `content/admin.py`, and `core/urls.py`:
1. **Uploaded File Fields**: `Category.image = models.ImageField(upload_to='categories/')`, `HeroSlide.desktop_image = models.ImageField(upload_to='hero/desktop/')`.
2. **Multi-Image Gallery Inline**: `ProductImage` child model with `order` field and `TabularInline` inside `ProductAdmin` rendering an HTML thumbnail preview (`format_html('<img src="{}" style="width:60px;height:auto;border-radius:4px;" />', obj.image.url)`).
3. **Upload Completeness Warnings**: `HeroSlideAdmin` flags missing images cleanly via `readonly_fields` badges.
4. **URL Mounting**: `core/urls.py` cleanly appends `if settings.DEBUG: urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)`.

---

## 3. Recommended Backend Media Directory & Validation Design

### 3.1 Organized `backend/media/` Hierarchy
```text
backend/media/
├── categories/        # Category icons & homepage poster visuals
├── products/          # Main & gallery images for menu items
├── modifiers/         # Optional visual thumbnails for premium add-ons
├── homepage/          # Hero banner photo, About section photo
└── banners/           # Promotional / seasonal homepage banners
```

### 3.2 Model & Image Gallery Schema
1. **`Category`**: Add `image = models.ImageField(upload_to='categories/', null=True, blank=True, validators=[validate_image_file])` and `homepage_image = models.ImageField(upload_to='categories/', null=True, blank=True)` (retaining `icon` fallback during migration).
2. **`Product`**: Add `image = models.ImageField(upload_to='products/', null=True, blank=True, validators=[validate_image_file])` plus child model **`ProductImage`**:
   - `product` (FK, `related_name='images'`)
   - `image` (`ImageField(upload_to='products/', validators=[validate_image_file])`)
   - `alt_text` (`CharField(200, blank=True)`)
   - `is_primary` (`BooleanField(default=False)`)
   - `sort_order` (`PositiveIntegerField(default=0)`)
3. **Clean Replacement**: Use a `post_delete` / `pre_save` file cleanup helper (or `django-cleanup`) so replacing/deleting images in Admin does not leak orphaned files on disk.

### 3.3 File Format & Size Validation (`apps/catalog/validators.py`)
```python
ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
MAX_IMAGE_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB limit
```
- Validate both file extension and MIME/Pillow integrity (`Image.open(file).verify()`) to block disguised executables or corrupt uploads.

### 3.4 Dynamic API Image URL Resolution
- Serializers must always return **absolute URLs** (`request.build_absolute_uri(obj.image.url)`) for uploaded media so the React frontend (`localhost:5175` or production CDN) renders images cleanly via `<img src={product.img} />` without prefixing `/`.
- During transition, if `obj.image` is uploaded, serve `obj.image.url`; otherwise fall back gracefully only while migrating existing seeded static images into `backend/media/` (`copy` initial assets into `backend/media/` via management command).

---

## 4. End-to-End Media Lifecycle: Storage, Serving, Backups & Frontend Consumption

### 4.1 How Uploads Are Stored
1. Admin uploads an image via `ProductAdmin`, `ProductImageInline`, `CategoryAdmin`, or `apps.content` admins.
2. `validate_image_file` checks file extension (`.jpg`, `.jpeg`, `.png`, `.webp`), size ($\le 5\text{ MB}$), and header validity via Pillow before writing to disk.
3. Django saves the sanitized file deterministically under `MEDIA_ROOT` (`backend/media/<module>/`), e.g., `backend/media/products/italian-beef-hero.webp`, and stores ONLY the relative path (`"products/italian-beef-hero.webp"`) inside SQLite/PostgreSQL.

### 4.2 How Media Is Served (Development vs. Production)
- **Development (`DEBUG=True`)**:
  - `backend/config/settings.py` defines `MEDIA_URL = '/media/'` and `MEDIA_ROOT = BASE_DIR / 'media'`.
  - `backend/config/urls.py` mounts `static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)` so `http://127.0.0.1:8001/media/products/...` resolves directly from disk.
- **Production (`DEBUG=False`)**:
  - Django WSGI workers (**Gunicorn**) NEVER serve binary media files directly (prevents tying up Python worker threads).
  - **Nginx Reverse Proxy** (`backend/deploy/nginx.conf`) serves `location /media/` directly from `alias /var/www/hoagyhouse/backend/media/` with `expires 7d` cache headers and gzip/sendfile optimization.
  - **Container / PaaS Alternative**: If hosted on ephemeral cloud dynos without persistent local volumes, swap Django `STORAGES["default"]` cleanly to **AWS S3 / Cloudflare R2** (`django-storages` + CDN domain) with zero model or API changes.

### 4.3 Backup Strategy & Disaster Recovery
- Because database rows store relative file paths referencing files on disk, **DB and Media backups must be paired**:
  1. **Database**: Daily automated `pg_dump -Fc` (PostgreSQL) or pre-migration SQLite `.bak` copy.
  2. **Media Directory**: Daily incremental `rsync -avz` or compressed snapshot (`tar -czf media_YYYYMMDD.tar.gz backend/media/`) shipped to off-site object storage (30-day retention).
  3. If using S3/R2 in production, enable **Bucket Versioning** to protect against accidental Admin image replacement/deletion.

### 4.4 How the Frontend References Media Dynamically
- Serializers wrap every uploaded `ImageField` using `request.build_absolute_uri(obj.image.url)` (producing full URLs such as `http://127.0.0.1:8001/media/products/hoagy.webp` or `https://api.hoagyhousechicago.com/media/...`).
- **Frontend Rule**: Components (`MenuPage.tsx`, `ProductDetailModal.tsx`, `CartDrawer.tsx`, `CheckoutPage.tsx`, `FeaturedSection.tsx`) MUST render `<img src={resolveMediaUrl(item.img)} />` directly from the API URL — **never** prepending `/` or hardcoding `/products/` or `/images/` paths (accepting full `http(s)://...` or `/media/...` URLs directly, with graceful placeholder fallback only if empty).
