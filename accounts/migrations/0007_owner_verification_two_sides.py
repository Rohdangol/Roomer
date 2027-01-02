import accounts.storage
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0006_tenant_identity_unique_number"),
    ]

    operations = [
        migrations.RenameField(
            model_name="ownerverification",
            old_name="document",
            new_name="front_document",
        ),
        migrations.AlterField(
            model_name="ownerverification",
            name="front_document",
            field=models.FileField(storage=accounts.storage.PrivateDocumentStorage(), upload_to=accounts.storage.verification_document_path, validators=[accounts.storage.validate_tenant_identity_document]),
        ),
        migrations.AddField(
            model_name="ownerverification",
            name="back_document",
            field=models.FileField(blank=True, storage=accounts.storage.PrivateDocumentStorage(), upload_to=accounts.storage.verification_document_path, validators=[accounts.storage.validate_tenant_identity_document]),
        ),
    ]
