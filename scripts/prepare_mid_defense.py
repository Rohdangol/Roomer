"""Add clearly labelled, repeatable demo listings using the normal review workflow."""

from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.db import transaction
from django.utils import timezone

from listings.models import Amenity, ListingRevision
from listings.services import (
    DRAFT_FIELDS,
    add_listing_photo,
    create_listing,
    review_listing_revision,
    submit_listing_revision,
)


DEMO_LISTINGS = (
    ("Demo room - Sanepa", 2, "12000.00", ("Wi-Fi", "Water Supply")),
    ("Demo room - Kirtipur", 3, "22000.00", ("Attached Bathroom", "Laundry")),
    ("Demo room - Tokha", 7, "28000.00", ("Wi-Fi", "Parking", "Water Supply")),
)


def run():
    user_model = get_user_model()
    owner = user_model.objects.get(email="ownerdai@gmail.com", role="owner", is_active=True)
    reviewer = user_model.objects.get(email="admin@roomer.com", is_staff=True, is_active=True)
    if owner.owner_verification.status != "approved":
        raise RuntimeError("Demo owner must be verified before publishing listings.")

    for title, source_listing_id, rent, amenity_names in DEMO_LISTINGS:
        existing = ListingRevision.objects.filter(title=title).exclude(approval_status="rejected").first()
        if existing:
            print(f"Existing: listing #{existing.listing_id}, {title}")
            continue

        source = (
            ListingRevision.objects.filter(listing_id=source_listing_id, approval_status="approved")
            .order_by("-version")
            .first()
        )
        if source is None or not source.photos.exists():
            raise RuntimeError(f"Source listing #{source_listing_id} needs an approved photo.")

        details = {field: getattr(source, field) for field in DRAFT_FIELDS}
        details.update(
            title=title,
            description="Mid-defense demonstration listing. Photos and location are reused from an existing approved listing; this is sample data.",
            monthly_rent=Decimal(rent),
            security_deposit=Decimal(rent),
            available_from=max(source.available_from, timezone.localdate() + timedelta(days=1)),
        )
        with transaction.atomic():
            revision = create_listing(owner, **details)
            for name in amenity_names:
                revision.amenity_links.create(amenity=Amenity.objects.get(name=name))
            photo = source.photos.order_by("position").first()
            with photo.image.open("rb") as image:
                content = ContentFile(image.read(), name=f"demo-{source_listing_id}.jpg")
                add_listing_photo(owner, revision.pk, content, 1)
            submit_listing_revision(owner, revision.pk)
            review_listing_revision(reviewer, revision.pk, "approved")
        print(f"Added: listing #{revision.listing_id}, {title}, NPR {rent}")


run()
