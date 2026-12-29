# Agreement workflow handoff for Shru

## Roommate integration for Shru

Branch `feature/roommate-system` starts at `feature/agreement-consent-approval`.
Apply both listings.0006 and rentals.0003 with
`.\venv\Scripts\python.exe manage.py migrate`. Grant trusted active staff
`rentals.add_roommatereview` for the custom queue and private images. Existing
account verification permissions alone do not grant roommate ID access.
Keep private_identity outside public media and include it in private backups.

Shared changes touch listing revisions, owner forms, tenant search, rental
forms/services, accounts URLs and private file delivery, custom Admin,
request modal JS, shared CSS and agreement displays. No accounts migration
or scoring change. Existing occupancy totals remain as recorded. See
[the workflow](RENTAL_WORKFLOWS.md#roommate-review) for legacy handling.

Check a two-person approved listing with sharing enabled. Submit a roommate
as Tenant, reject the ID as Admin, correct it as Tenant and approve the new
submission as Admin. Confirm Owner acceptance is blocked until approval,
then verify reservation, permitted occupants and the normal consent sequence.
Inspect the final download for names and relationships only for roommates.

## Earlier agreement handoff

Branch: feature/agreement-consent-approval. Prepared for the requested base and
recommendation commit. Canonical rules: [RENTAL_WORKFLOWS.md](RENTAL_WORKFLOWS.md).

Shared edits: rentals models/services/forms/views/admin/management command;
listings/services.py reservation/availability guard;
accounts URL additions; existing party/Admin agreement templates and shared
rental styles. One new rentals.0002 migration; never rewrite rentals.0001.

Apply `.\venv\Scripts\python.exe manage.py migrate` after review. Grant staff
view_rentalagreement, change_rentalagreement and approve_rentalagreement; Admin
review buttons are wired in the existing custom Agreement Details interface.
Party forms require consent/terms_id; reasons are required for changes/return.
Future custom views must call the same services, never update consent/status
columns directly. Services own transactions, lock ordering and version checks.

The existing every-minute activate_scheduled_agreements command now performs
activation AND completion. Legacy workflow=1 is excluded; do not infer approval
or reschedule/convert legacy records silently. Local audit found no agreements
and one accepted request, which is left untouched. Accepted legacy requests
without agreements can be explicitly prepared after resolving any conflict.

No early termination or accepted-request cancellation policy exists. Those
buttons/transitions remain absent. Preserve reservations while revisions wait.


Validation: Django system check and missing-migration check passed. Migration
plan contains only rentals.0002. Eleven focused isolated PostgreSQL checks passed
across targeted runs: consent/history, staff/ownership/CSRF, concurrent acceptance
and approval, date boundaries/catch-up, legacy upgrade preservation and listing
reservation guards. No broad suite or browser checks were performed. The migration is applied locally as of the final pre-commit check; other
checkouts must run the migrate command above.
