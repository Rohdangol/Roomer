"""Render the agreement detail layout as a private PDF download."""

import base64
import mimetypes
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from django.conf import settings
from django.template.loader import render_to_string

from accounts.models import OwnerVerification, TenantIdentityAttempt


class PdfGenerationError(Exception):
    pass


def browser_executable():
    candidates = [shutil.which(name) for name in ("msedge", "chrome", "chromium")]
    if os.name == "nt":
        candidates.extend([
            Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
            Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
            Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
        ])
    return next((str(path) for path in candidates if path and Path(path).is_file()), None)


def image_data_uri(content, filename):
    media_type = mimetypes.guess_type(filename)[0] or "image/png"
    return f"data:{media_type};base64,{base64.b64encode(content).decode('ascii')}"


def agreement_html(agreement, request):
    terms = agreement.current_terms
    photo_data = ""
    # Staff without photo permission must not get the image through PDF export.
    if not request.user.is_staff or request.user.has_perm("listings.view_roomimage"):
        photo = terms.listing_revision.photos.order_by("position").first()
        if photo:
            with photo.image.open("rb") as image:
                photo_data = image_data_uri(image.read(), photo.image.name)

    profile_image = settings.BASE_DIR / "accounts" / "static" / "accounts" / "images" / "profile.png"
    context = {
        "agreement": agreement,
        "terms": terms,
        "current_version": True,
        "pdf_css": (settings.BASE_DIR / "core" / "static" / "core" / "roomer.css").read_text(encoding="utf-8"),
        "pdf_photo_data": photo_data,
        "pdf_profile_data": image_data_uri(profile_image.read_bytes(), profile_image.name),
        "tenant_verified": TenantIdentityAttempt.objects.filter(user_id=agreement.tenant_id, status="approved").exists(),
        "owner_verified": OwnerVerification.objects.filter(user_id=agreement.owner_id, status="approved").exists(),
    }
    return render_to_string("accounts/agreement_pdf.html", context, request=request)


def agreement_pdf(agreement, request):
    browser = browser_executable()
    if browser is None:
        raise PdfGenerationError("A local Chromium or Edge browser is required for PDF downloads.")

    html = agreement_html(agreement, request)
    with tempfile.TemporaryDirectory(prefix="roomer-agreement-") as directory:
        temporary = Path(directory)
        html_path = temporary / "agreement.html"
        pdf_path = temporary / "agreement.pdf"
        html_path.write_text(html, encoding="utf-8")
        command = [browser, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                   f"--user-data-dir={temporary / 'browser-profile'}", f"--print-to-pdf={pdf_path}", html_path.as_uri()]
        try:
            result = subprocess.run(command, capture_output=True, timeout=45, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except (OSError, subprocess.TimeoutExpired) as error:
            raise PdfGenerationError("The agreement PDF could not be generated.") from error
        if result.returncode != 0 or not pdf_path.is_file():
            raise PdfGenerationError("The agreement PDF could not be generated.")
        content = pdf_path.read_bytes()
    if not content.startswith(b"%PDF-"):
        raise PdfGenerationError("The agreement PDF was invalid.")
    return content
