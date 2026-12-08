from django.db import migrations


class Migration(migrations.Migration):
    dependencies = []

    # The patient app also uses this extension. Leave it installed on rollback.
    operations = [
        migrations.RunSQL("CREATE EXTENSION IF NOT EXISTS unaccent", migrations.RunSQL.noop),
    ]
