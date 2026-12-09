from django.db import models
from catalog.models import Category
from catalog.validators import validate_image_file


class SiteSettings(models.Model):
    """
    Singleton store identity, hours, phone, address, and external delivery links.
    """
    brand_name = models.CharField(max_length=128, default="Hoagy House")
    tagline = models.CharField(
        max_length=255,
        default="Home of the Famous Sandwiches, Fresh Smash Burgers & American Flame Grill"
    )
    phone_display = models.CharField(max_length=32, default="(773) 891-2416")
    phone_href = models.CharField(max_length=32, default="7738912416")
    email = models.EmailField(default="hoagyhousechicago@gmail.com")
    address_line = models.CharField(max_length=255, default="7116 S Yates Blvd, Chicago, IL 60649")
    mon_thu_hours = models.CharField(max_length=64, default="MON – THU: 10:00 AM – 11:00 PM")
    fri_sat_hours = models.CharField(max_length=64, default="FRI – SAT: 10:00 AM – 2:00 AM")
    sunday_hours = models.CharField(max_length=64, default="SUN: 10:00 AM – 11:00 PM")
    doordash_url = models.URLField(max_length=1000, blank=True)
    ubereats_url = models.URLField(max_length=500, default="https://www.ubereats.com")

    # Dynamic Pricing & Delivery Rules (editable in Django Admin)
    tax_rate_percent = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=10.25,
        help_text="Meal tax percentage (e.g. 10.25 for 10.25%)",
    )
    local_delivery_fee_cents = models.PositiveIntegerField(
        default=399,
        help_text="Local delivery fee in cents (e.g. 399 = $3.99)",
    )
    local_delivery_radius_miles = models.DecimalField(
        max_digits=4,
        decimal_places=2,
        default=3.00,
        help_text="Maximum driving miles for local delivery (default 3.00)",
    )
    min_delivery_subtotal_cents = models.PositiveIntegerField(
        default=1500,
        help_text="Minimum order subtotal in cents for delivery (e.g. 1500 = $15.00)",
    )

    class Meta:
        verbose_name = "Site Settings & Hours"
        verbose_name_plural = "Site Settings & Hours"

    def __str__(self):
        return f"{self.brand_name} Settings"

    @classmethod
    def get_pricing_config(cls) -> dict:
        """
        Reads dynamic tax rate, delivery fee, delivery radius, and minimum delivery subtotal
        from the active SiteSettings record, falling back to settings.py defaults.
        """
        from django.conf import settings as django_settings
        obj = cls.objects.first()
        if obj:
            tax_pct = float(obj.tax_rate_percent or 0)
            fee_cents = int(obj.local_delivery_fee_cents or 0)
            radius_miles = float(obj.local_delivery_radius_miles or 0)
            min_sub_cents = int(obj.min_delivery_subtotal_cents or 0)
        else:
            tax_pct = round(float(getattr(django_settings, "CHICAGO_RESTAURANT_TAX_RATE", 0.1025)) * 100.0, 2)
            fee_cents = int(round(float(getattr(django_settings, "LOCAL_DELIVERY_FEE", 3.99)) * 100))
            radius_miles = float(getattr(django_settings, "LOCAL_DELIVERY_RADIUS_MILES", 3.0))
            min_sub_cents = 1500

        return {
            "tax_rate": tax_pct / 100.0,
            "tax_rate_percent": round(tax_pct, 2),
            "delivery_fee_cents": fee_cents,
            "delivery_fee": round(fee_cents / 100.0, 2),
            "delivery_radius_miles": round(radius_miles, 2),
            "min_delivery_subtotal_cents": min_sub_cents,
            "min_delivery_subtotal": round(min_sub_cents / 100.0, 2),
        }


class HomepageHero(models.Model):
    """
    Controls Hero heading, description, CTAs, trust pills, and main hoagy photo.
    """
    badge_text = models.CharField(max_length=64, default="HOAGY HOUSE · CHICAGO")
    heading_lead = models.CharField(max_length=64, default="Home of the")
    heading_accent = models.CharField(max_length=64, default="Famous Hoagies")
    subtext = models.TextField(
        default="Fresh hoagies, Philly steaks, wings and fish, made to order on Chicago's South Side. 100% turkey and beef. No pork."
    )
    hero_image = models.ImageField(
        upload_to="homepage/",
        null=True,
        blank=True,
        validators=[validate_image_file],
        help_text="Main hero hoagy photo (JPG/PNG/WEBP, max 5MB)"
    )
    legacy_hero_image = models.CharField(max_length=255, default="images/italian-beef-sandwich.webp", blank=True)
    primary_cta_label = models.CharField(max_length=64, default="Order Now")
    secondary_cta_label = models.CharField(max_length=64, default="Call Us")
    trust_pills = models.JSONField(
        default=list,
        blank=True,
        help_text='JSON list e.g. ["100% Turkey & Beef", "Strictly No Pork", "Made Fresh to Order"]'
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Homepage Hero"
        verbose_name_plural = "Homepage Hero"

    def __str__(self):
        return f"{self.heading_lead} {self.heading_accent}"


class HomepageAbout(models.Model):
    """
    Controls Section 2 (About Our Business) copy, photo, and highlights.
    """
    eyebrow = models.CharField(max_length=128, default="ABOUT OUR BUSINESS")
    heading = models.CharField(max_length=128, default="20 YEARS ON THE SOUTH SIDE")
    description = models.TextField(
        default="For 20 years, Hoagy House has proudly served Chicago’s South Side with love, fresh food, and friendly faces. We’re back under a fresh new look with our famous made-to-order menu — hoagies, Philly steaks, Italian beef, smash burgers, chicken wings, fish & shrimp."
    )
    about_image = models.ImageField(
        upload_to="homepage/",
        null=True,
        blank=True,
        validators=[validate_image_file],
    )
    legacy_about_image = models.CharField(max_length=255, default="products/Hoagy House Cheesesteak Feast.webp", blank=True)
    highlights = models.JSONField(default=list, blank=True)
    closing_quote = models.CharField(max_length=255, default="“We’re glad to be serving you again.”")
    is_active = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Homepage About Section"
        verbose_name_plural = "Homepage About Sections"

    def __str__(self):
        return self.heading


class HomepageCategoryCard(models.Model):
    """
    Independent 8-card Homepage Showcase Grid (FeaturedSection).
    Keeps the 8 homepage visuals separate from the 7 Menu categories.
    """
    title_line_1 = models.CharField(max_length=32)
    title_line_2 = models.CharField(max_length=32)
    full_name = models.CharField(max_length=128)
    target_category = models.ForeignKey(
        Category,
        related_name="homepage_cards",
        on_delete=models.CASCADE,
        help_text="Menu category opened when clicked"
    )
    target_sub_category = models.CharField(
        max_length=128,
        blank=True,
        help_text="Optional comma-separated sub_category filter (e.g. 'Chicken Wings')"
    )
    image = models.ImageField(
        upload_to="categories/",
        null=True,
        blank=True,
        validators=[validate_image_file],
        help_text="Homepage poster cutout image"
    )
    legacy_image = models.CharField(max_length=255, blank=True)
    particles_json = models.JSONField(default=list, blank=True)
    display_order = models.PositiveIntegerField(default=0)
    is_visible = models.BooleanField(default=True)

    class Meta:
        ordering = ["display_order", "id"]
        verbose_name = "Homepage Category Card"
        verbose_name_plural = "Homepage Category Cards (8)"

    def __str__(self):
        vis = "" if self.is_visible else " [HIDDEN]"
        return f"{self.display_order}. {self.title_line_1} {self.title_line_2}{vis}"


class AnnouncementBanner(models.Model):
    """
    Promotional & seasonal banners manageable via Django Admin.
    """
    title = models.CharField(max_length=128)
    message = models.CharField(max_length=255)
    image = models.ImageField(
        upload_to="banners/",
        null=True,
        blank=True,
        validators=[validate_image_file],
    )
    cta_label = models.CharField(max_length=64, blank=True)
    cta_link = models.CharField(max_length=255, blank=True)
    sort_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["sort_order", "-created_at"]
        verbose_name = "Promotional Banner"
        verbose_name_plural = "Promotional Banners"

    def __str__(self):
        return self.title
