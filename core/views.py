from django.shortcuts import redirect, render
from django.views.decorators.http import require_GET

from accounts.permissions import account_destination, owner_needs_verification


@require_GET
def information_page(request):
    return render(request, "core/information.html", {
        "page": request.resolver_match.url_name,
        "account_destination": account_destination(request.user) if request.user.is_authenticated else "accounts:login",
    })


def home(request):
    if owner_needs_verification(request.user):
        return redirect("accounts:verification")
    return render(request, "core/home.html", {
        "account_destination": account_destination(request.user) if request.user.is_authenticated else None,
    })
