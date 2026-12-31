from datetime import timedelta
from io import BytesIO
from unittest.mock import patch

from django.contrib.auth.models import Permission
from django.core.exceptions import ValidationError
from django.core.files.storage import InMemoryStorage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from listings.models import ListingRevision
from .agreement_services import prepare_agreement
from .models import RentalRequest, RoommateSubmission
from .services import decide_request
from .tests import RentalFixtures


class RoommateTests(RentalFixtures, TestCase):
    def setUp(self):
        storage = InMemoryStorage()
        for field in ("front_document", "back_document"):
            self.enterContext(patch.object(RoommateSubmission._meta.get_field(field), "storage", storage))
        self.client.force_login(self.tenant)
        self.url = reverse("accounts:request_create", args=[self.listing.pk])
        ListingRevision.objects.filter(pk=self.revision.pk).update(roommates_allowed=True)

    def person(self, name="Maya"):
        image = BytesIO()
        Image.new("RGB", (4, 4)).save(image, "PNG")
        return dict(full_name=name, phone="9800000000", relationship="Friend",
            document_type="national_id", document_number="PRIVATE12345", issued_date="2020-01-01",
            front_document=SimpleUploadedFile("front.png", image.getvalue()),
            back_document=SimpleUploadedFile("back.png", image.getvalue()))

    def data(self, count=1):
        data = {"mates-TOTAL_FORMS": count, "mates-INITIAL_FORMS": 0, "occupant_group": "roommates",
            "preferred_move_in": timezone.localdate(), "message": "Interested", "permission": "yes", "confirm": "on"}
        for i in range(count):
            data.update({f"mates-{i}-{key}": value for key, value in self.person(f"Maya {i}").items()})
        return data

    def test_modal_initial_values_and_submission(self):
        headers = {"HTTP_X_REQUESTED_WITH": "XMLHttpRequest"}
        response = self.client.get(self.url, **headers)
        self.assertNotContains(response, "This field is required")
        self.assertContains(response, 'name="mates-0-full_name"')
        self.assertContains(response, 'name="mates-TOTAL_FORMS" value="1"')
        self.assertContains(response, 'name="mates-INITIAL_FORMS" value="0"')
        self.assertNotContains(response, "Add occupant")
        data = self.data()
        del data["mates-TOTAL_FORMS"]
        stale = self.client.post(self.url, data, **headers)
        self.assertNotContains(stale, "Hidden field")
        self.assertContains(stale, 'name="mates-0-full_name"')
        data = self.data()
        for field in stale.context["mates"].management_form.hidden_fields():
            data[field.html_name] = field.value()
        sent = self.client.post(self.url, data, **headers)
        application = RentalRequest.objects.get()
        self.assertRedirects(sent, reverse("accounts:request_details", args=[application.pk]), fetch_redirect_response=False)
        self.assertEqual(application.current_roommates().count(), 1)
        decide_request(self.tenant, application.pk, "cancel")
        solo = self.client.post(self.url, dict(preferred_move_in=timezone.localdate(), occupant_group="just_me",
            message="Applying alone", confirm="on"), **headers)
        self.assertEqual(solo.status_code, 302)
        self.assertEqual(RentalRequest.objects.get(status="pending").total_occupancy, 1)

    def test_admin_cards_and_agreement_delivery(self):
        self.client.post(self.url, self.data())
        person = RoommateSubmission.objects.get()
        self.other.is_staff = self.other.is_superuser = True
        self.other.save()
        self.client.force_login(self.other)
        review = reverse("accounts:roommate_review", args=[person.pk])
        for name in ("admin", "admin_verifications"):
            self.assertContains(self.client.get(reverse("accounts:" + name)), review)
        page = self.client.get(review)
        for side in ("front", "back"):
            url = reverse("accounts:roommate_document", args=[person.pk, side])
            self.assertContains(page, f'<img src="{url}?preview=1"')
        self.client.post(review, dict(submitted_version=person.pk, confirm="on", decision="approved"))
        self.client.force_login(self.owner)
        agreement = decide_request(self.owner, person.application_id, "accept").agreement
        details = reverse("accounts:owner_agreement_details", args=[agreement.pk])
        draft = self.client.get(details)
        self.assertContains(draft, "Save Agreement Terms")
        self.assertNotContains(draft, "data-agreement-consent-form")
        today = timezone.localdate()
        invalid = self.client.post(reverse("accounts:owner_agreement_prepare", args=[person.application_id]),
            dict(terms_id=agreement.current_terms_id, monthly_rent=10000, security_deposit=5000,
                start_date=today, additional_terms="Quiet hours"))
        self.assertContains(invalid, "Save Agreement Terms")
        self.assertContains(invalid, "This field is required")
        self.client.post(reverse("accounts:owner_agreement_prepare", args=[person.application_id]),
            dict(terms_id=agreement.current_terms_id, monthly_rent=10000, security_deposit=5000,
                start_date=today, end_date=today+timedelta(days=30), payment_due_day=5, additional_terms="Quiet hours"))
        agreement.refresh_from_db()
        self.assertContains(self.client.get(details), "data-agreement-consent-form")
        self.client.post(reverse("accounts:owner_agreement_send", args=[agreement.pk]),
            dict(terms_id=agreement.current_terms_id, confirm="on"))
        self.client.force_login(self.tenant)
        tenant_url = reverse("accounts:agreement_details", args=[agreement.pk])
        self.assertContains(self.client.get(reverse("accounts:my_agreements")), tenant_url)
        self.assertContains(self.client.get(tenant_url), "Quiet hours")
        self.assertTrue(self.tenant.notifications.filter(title="Agreement ready for confirmation").exists())

    def test_capacity_consent_and_disallowed(self):
        self.assertContains(self.client.get(self.url), "Who will be living with you?")
        self.assertEqual(self.client.post(self.url, self.data(2)).status_code, 200)
        self.assertEqual(self.client.post(self.url, dict(self.data(), permission="")).status_code, 200)
        ListingRevision.objects.filter(pk=self.revision.pk).update(roommates_allowed=False)
        self.assertEqual(self.client.post(self.url, self.data()).status_code, 200)
        self.assertFalse(RentalRequest.objects.exists())

    def test_family_occupants_are_counted_and_reviewed_without_roommate_permission(self):
        ListingRevision.objects.filter(pk=self.revision.pk).update(roommates_allowed=False)
        page = self.client.get(self.url)
        self.assertContains(page, 'value="family"')
        self.assertNotContains(page, 'value="roommates"')
        data = self.data()
        data["occupant_group"] = "family"
        data["mates-0-relationship"] = "Spouse"
        self.assertEqual(self.client.post(self.url, data).status_code, 302)
        application = RentalRequest.objects.get()
        self.assertEqual((application.occupant_group, application.total_occupancy), ("family", 2))
        person = application.current_roommates().get()
        self.other.is_staff = self.other.is_superuser = True
        self.other.save()
        self.client.force_login(self.other)
        self.client.post(reverse("accounts:roommate_review", args=[person.pk]),
            dict(submitted_version=person.pk, confirm="on", decision="approved"))
        self.assertEqual(decide_request(self.owner, application.pk, "accept").agreement.current_terms.permitted_occupants,
            [{"full_name": person.full_name, "relationship": "Spouse"}])

    def test_two_roommates_require_distinct_ids_and_both_reviews(self):
        ListingRevision.objects.filter(pk=self.revision.pk).update(maximum_occupants=3)
        self.assertContains(self.client.post(self.url, self.data(2)), "different ID")
        self.assertFalse(RoommateSubmission.objects.exists())
        data = self.data(2)
        data["mates-1-document_number"] = "OTHER12345"
        self.assertEqual(self.client.post(self.url, data).status_code, 302)
        application = RentalRequest.objects.get()
        self.assertEqual(application.total_occupancy, 3)
        first, second = application.current_roommates()
        self.other.is_staff = True
        self.other.save()
        self.other.user_permissions.add(Permission.objects.get(codename="add_roommatereview"))
        self.client.force_login(self.other)
        self.assertContains(self.client.get(reverse("accounts:roommate_queue")), second.full_name)
        self.client.post(reverse("accounts:roommate_review", args=[first.pk]),
            dict(submitted_version=first.pk, confirm="on", decision="approved"))
        self.assertEqual(application.current_roommates().get(pk=first.pk).status, "approved")
        with self.assertRaises(ValidationError):
            decide_request(self.owner, application.pk, "accept")
        self.listing.refresh_from_db()
        self.assertEqual(self.listing.listing_status, "available")

    def test_private_review_correction_and_acceptance(self):
        self.assertEqual(self.client.post(self.url, self.data()).status_code, 302)
        application = RentalRequest.objects.get()
        self.assertEqual(application.total_occupancy, 2)
        original = application.current_roommates().get()
        file_url = reverse("accounts:roommate_document", args=[original.pk, "front"])
        review_url = reverse("accounts:roommate_review", args=[original.pk])
        correction = reverse("accounts:roommate_correct", args=[original.pk])
        self.other.is_staff = True
        self.other.save()
        for user in (self.tenant, self.owner, self.other):
            self.client.force_login(user)
            self.assertEqual(self.client.get(file_url).status_code, 403)
        self.other.user_permissions.add(Permission.objects.get(codename="add_roommatereview"))
        self.assertContains(self.client.get(review_url), "PRIVATE12345")
        self.assertEqual(self.client.get(file_url)["Cache-Control"], "private, no-store")
        decision = dict(submitted_version=original.pk, confirm="on", decision="rejected")
        self.assertEqual(self.client.post(review_url, decision).status_code, 200)
        self.assertEqual(self.client.post(review_url, dict(decision, reason="Blurry")).status_code, 302)
        self.client.force_login(self.tenant)
        self.assertContains(self.client.get(reverse("accounts:request_details", args=[application.pk])), "Blurry")
        self.assertEqual(self.client.post(correction, dict(self.person(), permission="yes")).status_code, 302)
        self.assertEqual(self.client.get(correction).status_code, 404)
        current = application.current_roommates().get()
        self.assertEqual(current.previous.review.reason, "Blurry")
        self.client.force_login(self.owner)
        self.assertNotContains(self.client.get(reverse("accounts:owner_request_details", args=[application.pk])), "PRIVATE")
        with self.assertRaises(ValidationError):
            decide_request(self.owner, application.pk, "accept")
        self.client.force_login(self.other)
        self.assertEqual(self.client.post(reverse("accounts:roommate_review", args=[current.pk]),
            dict(submitted_version=current.pk, confirm="on", decision="approved")).status_code, 302)
        accepted = decide_request(self.owner, application.pk, "accept")
        terms = accepted.agreement.current_terms
        expected = [{"full_name": "Maya", "relationship": "Friend"}]
        self.assertEqual(terms.permitted_occupants, expected)
        with self.assertRaises(ValidationError):
            terms.save()
        revised = prepare_agreement(self.owner, application.pk, dict(monthly_rent=10000, security_deposit=5000,
            payment_due_day=5, start_date=timezone.localdate(), end_date=timezone.localdate()+timedelta(days=30),
            additional_terms="House rules"), terms.pk)
        self.assertEqual(revised.current_terms.permitted_occupants, expected)
        terms.refresh_from_db()
        self.assertEqual(terms.permitted_occupants, expected)
