"""Publish 20 labelled demo rooms for Owner Dai through the normal review workflow."""

from datetime import timedelta
from decimal import Decimal
from pathlib import Path
import random

from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.db import transaction
from django.utils import timezone

from listings.choices import Furnishing, RoomType
from listings.models import Amenity, ListingRevision, RoomListing
from listings.services import (
    add_listing_photo,
    create_listing,
    create_listing_draft,
    review_listing_revision,
    save_listing_draft,
    submit_listing_revision,
)


# Approximate area points checked against Photon on 2027-01-02, not property addresses.
LOCATIONS = (
    ("Sorakhutte", "27.718342", "85.309315"),
    ("Durbarmarg", "27.711114", "85.317712"),
    ("Gongabu", "27.732976", "85.308109"),
    ("Dallu", "27.710896", "85.295996"),
    ("Swoyambhu", "27.715693", "85.284102"),
    ("Basantapur", "27.704292", "85.306555"),
    ("New Road", "27.703393", "85.311526"),
    ("Mhepi", "27.726414", "85.308834"),
    ("Balaju", "27.730946", "85.298082"),
)

ADJECTIVES = (
    "Beautiful", "Lovely", "Attractive", "Unique", "Cozy", "Bright", "Spacious",
    "Elegant", "Peaceful", "Modern", "Charming", "Comfortable", "Inviting",
    "Airy", "Stylish", "Sunny", "Welcoming", "Tranquil", "Vibrant", "Delightful",
)


def run():
    users = get_user_model()
    owner = users.objects.get(email="ownerdai@gmail.com", role="owner", is_active=True)
    reviewer = users.objects.get(email="admin@roomer.com", is_staff=True, is_active=True)
    if owner.owner_verification.status != "approved":
        raise RuntimeError("Owner verification must be approved before publishing.")

    source_photos = [
        listing.published_revision.photos.order_by("position").first()
        for listing in RoomListing.objects.filter(pk__in=range(1, 8)).select_related("published_revision").order_by("pk")
    ]
    if not source_photos or any(photo is None for photo in source_photos):
        raise RuntimeError("Approved sample photos are needed before publishing demo rooms.")
    amenities = list(Amenity.objects.order_by("name"))
    if len(amenities) < 4:
        raise RuntimeError("At least four amenities are needed for varied demo rooms.")

    randomizer = random.Random(20270102)
    room_types = list(RoomType.values) * 5
    furnishing = list(Furnishing.values) * 10
    sharing = [True] * 10 + [False] * 10
    rents = list(range(12000, 32000, 1000))
    for values in (room_types, furnishing, sharing, rents):
        randomizer.shuffle(values)

    for index in range(20):
        place, latitude, longitude = LOCATIONS[index % len(LOCATIONS)]
        title = f"{ADJECTIVES[index]} Demo Room in {place}"
        existing = ListingRevision.objects.filter(listing__owner=owner, title=title).first()
        if existing:
            if existing.approval_status != "approved":
                raise RuntimeError(f"An unfinished listing already uses {title}.")
            print(f"Existing: listing #{existing.listing_id}, {title}")
            continue

        old_title = f"Demo Room {index + 1:02d} - {place}"
        old = ListingRevision.objects.filter(listing__owner=owner, title=old_title, approval_status="approved").first()
        if old:
            if old.listing.published_revision_id != old.pk:
                raise RuntimeError(f"Listing #{old.listing_id} changed after the demo seed.")
            # Published snapshots are immutable; keep the old version in history.
            with transaction.atomic():
                draft = create_listing_draft(owner, old.listing_id)
                save_listing_draft(owner, draft.pk, {"title": title})
                submit_listing_revision(owner, draft.pk)
                review_listing_revision(reviewer, draft.pk, "approved")
            print(f"Renamed: listing #{old.listing_id}, {title}")
            continue

        selected_amenities = randomizer.sample(amenities, randomizer.randint(1, 4))
        has_attached_bathroom = any(item.name == "Attached Bathroom" for item in selected_amenities)
        monthly_rent = Decimal(rents[index])
        roommates_allowed = sharing[index]
        details = {
            "title": title,
            "description": "Mid-defense demo listing. Photo is reused from an approved sample room; the map pin is an approximate area point, not an exact property address.",
            "city": "Kathmandu",
            "locality": place,
            "address": f"{place}, Kathmandu (approximate demo location)",
            "latitude": Decimal(latitude),
            "longitude": Decimal(longitude),
            "room_type": room_types[index],
            "furnishing": furnishing[index],
            "monthly_rent": monthly_rent,
            "security_deposit": monthly_rent,
            "available_from": timezone.localdate() + timedelta(days=1 + index % 10),
            "roommates_allowed": roommates_allowed,
            "maximum_occupants": randomizer.choice((2, 3)) if roommates_allowed else randomizer.choice((1, 2)),
            "floor": randomizer.choice(("Ground", "First", "Second")),
            "bathroom_details": "Attached" if has_attached_bathroom else "Shared",
            "cooking_allowed": randomizer.choice((True, False)),
            "visitors_allowed": randomizer.choice((True, False)),
            "smoking_allowed": False,
            "pets_allowed": randomizer.choice((True, False)),
            "quiet_hours_start": None,
            "quiet_hours_end": None,
            "additional_rules": "Demo listing for mid-defense presentation only.",
        }
        with transaction.atomic():
            revision = create_listing(owner, **details)
            for amenity in selected_amenities:
                revision.amenity_links.create(amenity=amenity)
            photo = source_photos[index % len(source_photos)]
            with photo.image.open("rb") as image:
                upload = ContentFile(image.read(), name=f"demo-room-{index + 1:02d}{Path(photo.image.name).suffix.lower()}")
                add_listing_photo(owner, revision.pk, upload, 1)
            submit_listing_revision(owner, revision.pk)
            review_listing_revision(reviewer, revision.pk, "approved")
        print(f"Added: listing #{revision.listing_id}, {title}, Rs {monthly_rent}, {room_types[index]}, {furnishing[index]}, roommates={roommates_allowed}")


run()
