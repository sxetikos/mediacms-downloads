import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("files", "0022_alter_media_options"),
    ]

    operations = [
        migrations.CreateModel(
            name="VideoDownloadStats",
            fields=[
                ("media", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, primary_key=True, related_name="download_stats", serialize=False, to="files.media")),
                ("starts", models.PositiveBigIntegerField(default=0)),
            ],
        ),
    ]
