from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0042_defectdojo_integration'),
    ]

    operations = [
        migrations.AddField(
            model_name='historicaluserprofile',
            name='defectdojo_reporter_id',
            field=models.PositiveIntegerField(
                blank=True,
                help_text='DefectDojo reporter user ID used for imported findings.',
                null=True,
            ),
        ),
        migrations.AddField(
            model_name='userprofile',
            name='defectdojo_reporter_id',
            field=models.PositiveIntegerField(
                blank=True,
                help_text='DefectDojo reporter user ID used for imported findings.',
                null=True,
            ),
        ),
    ]