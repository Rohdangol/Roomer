from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods

from accounts.admin_verification_forms import IdentityDecisionForm
from accounts.verification_views import identity_file_response
from .forms import RoommateForm
from .models import RoommateSubmission
from .services import correct_roommate, require_roommate_reviewer, require_tenant, review_roommate


def reviewable(user):
    require_roommate_reviewer(user)
    return RoommateSubmission.objects.exclude(application__tenant=user).exclude(
        application__listing__owner=user).select_related("review", "application")


@login_required(login_url="accounts:login")
@require_GET
@never_cache
def queue(request):
    rows = reviewable(request.user)
    history = request.GET.get("history") == "1"
    if not history:
        rows = rows.filter(application__status="pending", review__isnull=True)
    page = Paginator(rows.order_by("-pk"), 10).get_page(request.GET.get("page"))
    return render(request, "custom_admin/roommates.html", {"page": page, "history": history})


@login_required(login_url="accounts:login")
@require_GET
def document(request, pk, side):
    submission = get_object_or_404(reviewable(request.user), pk=pk)
    return identity_file_response(request, submission, side)


@login_required(login_url="accounts:login")
@require_http_methods(["GET", "POST"])
@never_cache
def review(request, pk):
    person = get_object_or_404(reviewable(request.user), pk=pk)
    form = IdentityDecisionForm(request.POST if request.method == "POST" else None, initial={"submitted_version": pk})
    if form.is_valid():
        if form.cleaned_data["submitted_version"] != str(pk):
            form.add_error(None, "Reload this submission before reviewing.")
        else:
            try:
                review_roommate(request.user, person, form.cleaned_data["decision"], form.cleaned_data["reason"])
            except ValidationError as error:
                form.add_error(None, error.messages)
            else:
                messages.success(request, "Roommate review recorded.")
                return redirect("accounts:admin_verifications")
    return render(request, "custom_admin/roommates.html", {"person": person, "form": form})


@login_required(login_url="accounts:login")
@require_http_methods(["GET", "POST"])
@never_cache
def correct(request, pk):
    require_tenant(request.user)
    person = get_object_or_404(RoommateSubmission, pk=pk, application__tenant=request.user,
        application__status="pending", review__decision="rejected", replacement__isnull=True)
    # Use a fresh instance so neither previous file can be reused or exposed.
    initial = {name: getattr(person, name) for name in ("full_name", "phone", "relationship", "document_type", "document_number", "issued_date")}
    form = RoommateForm(request.POST if request.method == "POST" else None, request.FILES or None, initial=initial)
    if form.is_valid():
        try:
            correct_roommate(request.user, person, form, request.POST.get("permission") == "yes")
        except ValidationError as error:
            form.add_error(None, error.messages)
        else:
            messages.success(request, "New documents sent for review.")
            return redirect("accounts:request_details", pk=person.application_id)
    return render(request, "accounts/roommate_correct.html", {"person": person, "form": form})
