from contextlib import contextmanager

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from accounts.permissions import owner_needs_verification
from listings.models import RoomListing
from listings.services import require_owner
from notifications.services import create_notification
from .models import RentalAgreement, RentalRequest, RoommateReview


def require_tenant(actor):
    if not actor.is_authenticated or not actor.is_active or actor.is_staff or actor.role != "tenant":
        raise PermissionDenied("An active Tenant account is required.")


def require_verified_owner(actor, listing=None):
    require_owner(actor, listing)
    if owner_needs_verification(actor):
        raise PermissionDenied("Owner identity approval is required.")


def validate_request_listing(listing, move_in, occupancy):
    revision = listing.published_revision
    if (listing.archived_at or listing.listing_status != "available" or not revision
        or revision.approval_status != "approved" or not listing.owner.is_active
        or listing.owner.is_staff or listing.owner.role != "owner" or owner_needs_verification(listing.owner)):
        raise ValidationError("This listing is no longer available for rental requests.")
    if RentalAgreement.objects.filter(listing=listing).exclude(status__in=["completed", "pending"]).exists():
        raise ValidationError("This listing already has a reserved or active rental agreement.")
    if move_in < max(timezone.localdate(), revision.available_from):
        raise ValidationError("Move-in must be today or later and on or after the listing availability date.")
    if not 1 <= occupancy <= revision.maximum_occupants:
        raise ValidationError("Total occupancy must include you and fit the listing capacity.")


@contextmanager
def roommate_transaction():
    # Database rollback cannot undo file writes. Only discard new, UUID-named files.
    uploads = []
    try:
        with transaction.atomic():
            yield uploads
    except Exception:
        for document in uploads:
            if document._committed:
                document.storage.delete(document.name)
        raise


def save_roommate(form, application, uploads, previous=None):
    if not form.is_valid() or form.instance.pk:
        raise ValidationError("Complete all occupant details.")
    submission = form.save(commit=False)
    # A single ID cannot occupy two places on the same request.
    others = application.current_roommates()
    if previous:
        others = others.exclude(pk=previous.pk)
    if others.filter(document_type=submission.document_type, document_number__iexact=submission.document_number).exists():
        raise ValidationError("Each occupant must have a different ID on this request.")
    submission.application = application
    submission.previous = previous
    uploads.extend([submission.front_document, submission.back_document])
    submission.save()


def submit_request(actor, listing_id, *, preferred_move_in, message, roommates=(), consent=False, total_occupancy=None,
        occupant_group=None):
    require_tenant(actor)
    occupant_group = occupant_group or ("roommates" if roommates else "just_me")
    count = 1 + len(roommates)
    if total_occupancy is not None and total_occupancy != count:
        raise ValidationError("Occupancy must match the declared occupants.")
    if occupant_group not in RentalRequest.OccupantGroup.values or bool(roommates) != (occupant_group != "just_me"):
        raise ValidationError("Choose who will live with you and provide their details.")
    if occupant_group == "family" and (len(roommates) != 1 or roommates[0].cleaned_data.get("relationship") != "Spouse"):
        raise ValidationError("Family requests can include one spouse only.")
    if occupant_group == "roommates" and any(form.cleaned_data.get("relationship") == "Spouse" for form in roommates):
        raise ValidationError("Select Family when applying with a spouse.")
    if roommates and consent is not True:
        raise ValidationError("Each additional occupant must give permission.")
    with roommate_transaction() as uploads:
        return _submit_locked(actor, listing_id, preferred_move_in, count, message, roommates, uploads, occupant_group)


def _submit_locked(actor, listing_id, preferred_move_in, total_occupancy, message, roommates, uploads, occupant_group):
    from accounts.models import TenantIdentityAttempt

    # All listing decisions lock this row first, serializing applications and availability changes.
    listing = RoomListing.objects.select_for_update().get(pk=listing_id)
    # An upload alone is insufficient: only an Admin-approved tenant ID permits a request.
    if not TenantIdentityAttempt.objects.filter(user=actor, status="approved").exists():
        raise ValidationError("Your government ID must be approved by Admin before sending a rental request.")
    validate_request_listing(listing, preferred_move_in, total_occupancy)
    # The listing's roommate rule applies to friends/roommates; family is limited by capacity.
    if occupant_group == "roommates" and not listing.published_revision.roommates_allowed:
        raise ValidationError("This listing does not allow roommates.")
    if RentalRequest.objects.filter(tenant=actor, listing=listing, status__in=["pending", "accepted"]).exists():
        raise ValidationError("You already have a pending or accepted request for this listing.")
    application = RentalRequest(tenant=actor, listing=listing, listing_revision=listing.published_revision,
        preferred_move_in=preferred_move_in, total_occupancy=total_occupancy, occupant_group=occupant_group,
        message=message, roommate_consent=bool(roommates))
    application.full_clean()
    application.save()
    for form in roommates:
        save_roommate(form, application, uploads)
    create_notification(listing.owner, "New rental request", f"Request #{application.pk} was submitted for listing #{listing.pk}. Open Rental Requests to review it.")
    return application


@transaction.atomic
def decide_request(actor, request_id, action, reason=""):
    # Scope before locking so an unrelated ID cannot disclose another participant's record.
    if action == "cancel":
        require_tenant(actor)
        records = RentalRequest.objects.filter(tenant=actor)
    else:
        require_verified_owner(actor)
        records = RentalRequest.objects.filter(listing__owner=actor)
    listing_id = records.values_list("listing_id", flat=True).get(pk=request_id)
    listing = RoomListing.objects.select_for_update().get(pk=listing_id)
    application = records.select_for_update().get(pk=request_id)
    if action == "accept" and application.status == "accepted":
        # Retried clicks return the same draft; they never reserve a second room/version.
        from .models import RentalAgreement
        if RentalAgreement.objects.filter(rental_request=application).exists():
            return application
    if application.status != "pending":
        raise ValidationError("This request has already changed. Only pending requests can be updated.")
    if action not in ("cancel", "accept", "reject"):
        raise ValidationError("Choose a supported request action.")
    if action == "accept":
        require_verified_owner(actor, listing)
        require_tenant(application.tenant)
        validate_request_listing(listing, application.preferred_move_in, application.total_occupancy)
    if action == "reject":
        if not reason.strip():
            raise ValidationError("Give a reason for rejecting this request.")
        application.rejection_reason = reason.strip()
    application.status = {"cancel": "cancelled", "accept": "accepted", "reject": "rejected"}[action]
    application.responded_at = timezone.now()
    application.save(update_fields=["status", "responded_at", "rejection_reason"])
    if action == "accept":
        from .agreement_services import create_draft_locked
        create_draft_locked(actor, listing, application)
    recipient = listing.owner if action == "cancel" else application.tenant
    create_notification(recipient, f"Rental request {application.status}", f"Request #{application.pk} for listing #{listing.pk} has been {application.status}.")
    # Acceptance, reservation and draft creation commit together under the listing lock.
    return application


def require_roommate_reviewer(actor):
    if not (actor.is_active and actor.is_staff and actor.has_perm("rentals.add_roommatereview")):
        raise PermissionDenied


@transaction.atomic
def review_roommate(actor, submission, decision, reason):
    require_roommate_reviewer(actor)
    # Acceptance, cancellation and correction also serialize on this request.
    application = RentalRequest.objects.select_for_update().get(pk=submission.application_id)
    if application.status != "pending" or application.tenant_id == actor.pk or application.listing.owner_id == actor.pk:
        raise PermissionDenied
    current = application.current_roommates().filter(pk=submission.pk).first()
    if not current or current.status != "pending":
        raise ValidationError("This submission has already been reviewed.")
    if decision not in ("approved", "rejected") or (decision == "rejected" and not reason.strip()):
        raise ValidationError("Choose a decision and provide a reason for rejection.")
    RoommateReview.objects.create(submission=current, reviewer=actor, decision=decision,
        reason=reason.strip() if decision == "rejected" else "")
    create_notification(application.tenant, f"Occupant ID {decision}", f"Open request #{application.pk} for details.")
    if all(person.status == "approved" for person in application.current_roommates()):
        create_notification(application.listing.owner, "Occupants verified", f"Request #{application.pk} is ready for your decision.")


def correct_roommate(actor, submission, form, consent):
    require_tenant(actor)
    with roommate_transaction() as uploads:
        application = RentalRequest.objects.select_for_update().get(pk=submission.application_id, tenant=actor)
        current = application.current_roommates().filter(pk=submission.pk).first()
        if application.status != "pending" or not current or current.status != "rejected" or not consent:
            raise ValidationError("Only a rejected ID on a pending request can be resubmitted with permission.")
        save_roommate(form, application, uploads, previous=current)
