import re
import unicodedata

from django.db import migrations, models
from django.db.models import Q


def backfill_number_keys(apps, schema_editor):
    attempt_model = apps.get_model("accounts", "TenantIdentityAttempt")
    for attempt in attempt_model.objects.all().only("pk", "document_number").iterator():
        key = re.sub(r"[\s-]+", "", unicodedata.normalize("NFKC", attempt.document_number)).upper()
        attempt_model.objects.filter(pk=attempt.pk).update(document_number_key=key)


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0005_user_email_verified_at_user_verified_email_and_more"),
    ]

    operations = [
        migrations.AddField(
            model_name="tenantidentityattempt",
            name="document_number_key",
            field=models.CharField(default="", editable=False, max_length=100),
        ),
        migrations.RunPython(backfill_number_keys, migrations.RunPython.noop),
        migrations.AddConstraint(
            model_name="tenantidentityattempt",
            constraint=models.UniqueConstraint(
                fields=["document_number_key"],
                condition=Q(status__in=["pending", "approved"]),
                name="tenant_identity_unique_active_number",
            ),
        ),
    ]
