from decimal import Decimal

from django import forms
from django.utils import timezone

from accounts.profile_forms import TenantIdentityForm
from .models import RentalRequest, RoommateSubmission


class RoommateForm(TenantIdentityForm):
    relationship = forms.ChoiceField(choices=(("", "Select relationship"), ("Spouse", "Spouse"),
        ("Parent", "Parent"), ("Sibling", "Sibling"), ("Friend", "Friend"), ("Other", "Other")))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Every displayed row is mandatory, including rows cloned from empty_form.
        for field in self.fields.values():
            field.widget.attrs["required"] = True
            field.error_messages["required"] = "Complete this roommate detail."

    class Meta(TenantIdentityForm.Meta):
        model = RoommateSubmission
        fields = ("full_name", "phone", "relationship", *TenantIdentityForm.Meta.fields)
        widgets = {**TenantIdentityForm.Meta.widgets, "document_type": forms.Select}


class RentalRequestForm(forms.Form):
    preferred_move_in = forms.DateField(label="Preferred Move-in Date", widget=forms.DateInput(attrs={"type": "date"}))
    occupant_group = forms.ChoiceField(label="Who will be living with you?", choices=RentalRequest.OccupantGroup.choices,
        widget=forms.RadioSelect)
    message = forms.CharField(label="Message to Owner", required=False, widget=forms.Textarea(attrs={"rows": 4}))
    confirm = forms.BooleanField(label="I confirm that I want to send this rental request.")

    def __init__(self, *args, listing, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.error_messages["required"] = "Complete the marked field."
        self.fields["preferred_move_in"].widget.attrs["min"] = max(timezone.localdate(), listing.published_revision.available_from).isoformat()
        choices = [("just_me", "Just me")]
        if listing.published_revision.maximum_occupants > 1:
            choices.append(("family", "Family"))
            if listing.published_revision.roommates_allowed:
                choices.append(("roommates", "Roommate(s)"))
        self.fields["occupant_group"].choices = choices

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("occupant_group") not in ("family", "roommates"):
            if any(key.startswith("mates-") for key in self.data) or self.files:
                raise forms.ValidationError("Additional occupant details require Family or Roommate(s).")
        elif self.data.get("permission") != "yes":
            raise forms.ValidationError("Confirm each occupant's permission.")
        return cleaned


class ConfirmActionForm(forms.Form):
    confirm = forms.BooleanField(label="I confirm this action.")


class AgreementTermsForm(forms.Form):
    monthly_rent = forms.DecimalField(label="Monthly Rent", max_digits=12, decimal_places=2, min_value=Decimal("0.01"))
    security_deposit = forms.DecimalField(label="Security Deposit", max_digits=12, decimal_places=2, min_value=0)
    payment_due_day = forms.IntegerField(label="Payment Due Day", min_value=1, max_value=28)
    start_date = forms.DateField(label="Start Date", widget=forms.DateInput(attrs={"type": "date"}))
    end_date = forms.DateField(label="End Date (inclusive)", widget=forms.DateInput(attrs={"type": "date"}))
    additional_terms = forms.CharField(required=False, label="Additional Terms & Conditions (optional)", widget=forms.Textarea(attrs={"rows": 6}))


class AgreementActionForm(ConfirmActionForm):
    terms_id = forms.IntegerField(min_value=1, widget=forms.HiddenInput)


class AgreementReasonForm(forms.Form):
    terms_id = forms.IntegerField(min_value=1, widget=forms.HiddenInput)
    reason = forms.CharField(label="Explanation", max_length=4000, strip=True, widget=forms.Textarea(attrs={"rows": 4}))
