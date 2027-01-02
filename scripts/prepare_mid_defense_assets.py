"""Prepare local demo assets and an unverified tenant with a pending sample identity."""

from datetime import date
from pathlib import Path
import secrets
import shutil

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from PIL import Image, ImageDraw

from accounts.models import TenantIdentityAttempt
from accounts.verification_services import submit_tenant_identity
from listings.models import RoomImage


assets = settings.BASE_DIR / "demo_assets" / "mid_defense"
photos_folder = assets / "room_photos"
identity_folder = assets / "identity_samples"
photos_folder.mkdir(parents=True, exist_ok=True)
identity_folder.mkdir(parents=True, exist_ok=True)

# Use approved demonstration listings as the source so the folder matches the DB.
for listing_id in (8, 9, 10):
    photo = RoomImage.objects.get(revision__listing_id=listing_id, position=1)
    target = photos_folder / f"demo_listing_{listing_id}.jpg"
    with photo.image.open("rb") as source, target.open("wb") as destination:
        shutil.copyfileobj(source, destination)

for side in ("front", "back"):
    target = identity_folder / f"demo_identity_{side}.png"
    image = Image.new("RGB", (1200, 760), "white")
    canvas = ImageDraw.Draw(image)
    canvas.rectangle((35, 35, 1165, 725), outline="#b91c1c", width=10)
    canvas.text((100, 130), "DEMO ONLY - NOT A VALID ID", fill="#b91c1c")
    canvas.text((100, 250), f"SAMPLE IDENTITY DOCUMENT - {side.upper()}", fill="#111827")
    canvas.text((100, 340), "Name: Mid Defense Demo Tenant", fill="#111827")
    canvas.text((100, 420), "Document number: DEMO-NOT-VALID-001", fill="#111827")
    image.save(target, format="PNG")

user_model = get_user_model()
email = "middefense.unverified@roomer.local"
credentials = assets / "demo_credentials.txt"
user = user_model.objects.filter(email=email).first()
if user is None:
    password = secrets.token_urlsafe(24)
    user = user_model(username="middefense_unverified", email=email, role="tenant", full_name="Mid Defense Demo Tenant")
    user.set_password(password)
    user.full_clean()
    user.save()
    credentials.write_text(f"Unverified tenant email: {email}\nPassword: {password}\n", encoding="utf-8")
elif not credentials.exists():
    raise RuntimeError("Demo account exists but its local credentials file is missing.")

if not TenantIdentityAttempt.objects.filter(user=user).exists():
    details = {
        "document_type": "national_id",
        "document_number": "DEMO-NOT-VALID-001",
        "issued_date": date(2020, 1, 1),
        "front_document": ContentFile((identity_folder / "demo_identity_front.png").read_bytes(), name="demo_identity_front.png"),
        "back_document": ContentFile((identity_folder / "demo_identity_back.png").read_bytes(), name="demo_identity_back.png"),
    }
    submit_tenant_identity(user, details)

print(f"Demo tenant #{user.pk}: {email}; email unverified; identity pending")
print(f"Local credentials and samples: {assets}")
