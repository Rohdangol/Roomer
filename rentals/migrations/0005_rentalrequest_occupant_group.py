from django.db import migrations, models


def classify_existing_requests(apps, schema_editor):
    RentalRequest = apps.get_model("rentals", "RentalRequest")
    # Older requests recorded only whether extra occupants were declared; they used the roommate flow.
    RentalRequest.objects.filter(roommate_consent=True).update(occupant_group="roommates")


class Migration(migrations.Migration):
    dependencies = [("rentals", "0004_optional_additional_terms")]

    operations = [
        migrations.AddField(
            model_name="rentalrequest", name="occupant_group",
            field=models.CharField(max_length=16, choices=[("just_me", "Just me"), ("family", "Family"), ("roommates", "Roommate(s)")], default="just_me"),
        ),
        migrations.RunPython(classify_existing_requests, migrations.RunPython.noop),
    ]
