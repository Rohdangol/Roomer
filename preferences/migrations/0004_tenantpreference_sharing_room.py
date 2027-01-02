from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("preferences", "0003_remove_tenantpreference_preference_valid_coordinates_and_more"),
    ]

    operations = [
        migrations.AddField(
            model_name="tenantpreference",
            name="sharing_room",
            field=models.CharField(blank=True, choices=[("yes", "Yes"), ("no", "No")], default="", max_length=3),
        ),
        migrations.AddConstraint(
            model_name="tenantpreference",
            constraint=models.CheckConstraint(condition=models.Q(sharing_room__in=["", "yes", "no"]), name="preference_valid_sharing_room"),
        ),
    ]
