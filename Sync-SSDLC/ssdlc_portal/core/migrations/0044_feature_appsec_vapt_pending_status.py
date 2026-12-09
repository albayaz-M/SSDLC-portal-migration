from django.db import migrations, models


FEATURE_STATUS_CHOICES = [
    ('draft', 'Draft'),
    ('in_progress', 'In Progress'),
    ('in_review', 'In Review'),
    ('appsec_pending', 'Appsec Pending'),
    ('vapt_pending', 'VAPT Pending'),
    ('approved', 'Approved'),
    ('released', 'Released'),
    ('on hold', 'On Hold'),
    ('backlog', 'Backlog'),
]


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0043_userprofile_defectdojo_reporter_id'),
    ]

    operations = [
        migrations.AlterField(
            model_name='feature',
            name='status',
            field=models.CharField(
                choices=FEATURE_STATUS_CHOICES,
                default='draft',
                max_length=20,
            ),
        ),
        migrations.AlterField(
            model_name='historicalfeature',
            name='status',
            field=models.CharField(
                choices=FEATURE_STATUS_CHOICES,
                default='draft',
                max_length=20,
            ),
        ),
    ]
