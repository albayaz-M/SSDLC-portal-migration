from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0040_release_lifecycle_category'),
    ]

    operations = [
        migrations.AddField(
            model_name='finding',
            name='risk_acceptance_url',
            field=models.URLField(
                blank=True,
                help_text='Link to the approved risk acceptance record',
                null=True,
            ),
        ),
        migrations.AddField(
            model_name='historicalfinding',
            name='risk_acceptance_url',
            field=models.URLField(
                blank=True,
                help_text='Link to the approved risk acceptance record',
                null=True,
            ),
        ),
        migrations.AlterField(
            model_name='finding',
            name='status',
            field=models.CharField(
                choices=[
                    ('Open', 'Open'),
                    ('In-Progress', 'In-Progress'),
                    ('Review', 'Review'),
                    ('Fixed', 'Fixed'),
                    ('False positive', 'False positive'),
                    ('Dev team pending', 'Dev team pending'),
                    ('Risk Acceptance', 'Risk Acceptance'),
                ],
                default='Open',
                max_length=20,
            ),
        ),
        migrations.AlterField(
            model_name='historicalfinding',
            name='status',
            field=models.CharField(
                choices=[
                    ('Open', 'Open'),
                    ('In-Progress', 'In-Progress'),
                    ('Review', 'Review'),
                    ('Fixed', 'Fixed'),
                    ('False positive', 'False positive'),
                    ('Dev team pending', 'Dev team pending'),
                    ('Risk Acceptance', 'Risk Acceptance'),
                ],
                default='Open',
                max_length=20,
            ),
        ),
    ]