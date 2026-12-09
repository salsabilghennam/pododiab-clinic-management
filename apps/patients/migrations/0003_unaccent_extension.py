# La recherche de patients ignore les accents (« Bénali » == « benali »).
# unaccent est une extension « trusted » depuis PostgreSQL 13 : le propriétaire
# de la base peut la créer sans être superutilisateur.
from django.contrib.postgres.operations import UnaccentExtension
from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("patients", "0002_patient_updated_by"),
    ]

    operations = [UnaccentExtension()]
