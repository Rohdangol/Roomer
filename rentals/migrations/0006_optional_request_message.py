from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("rentals", "0005_rentalrequest_occupant_group"),
    ]

    operations = [
        migrations.RemoveConstraint(
            model_name="rentalrequest",
            name="request_message_required",
        ),
        migrations.AlterField(
            model_name="rentalrequest",
            name="message",
            field=models.TextField(blank=True),
        ),
    ]
