# Generated migration for adding missing BoldDesk fields

import uuid
import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0023_bolddesksynclog_bolddesksyncschedule'),
    ]

    operations = [
        # Add features_created to BoldDeskSyncLog
        migrations.AddField(
            model_name='bolddesksynclog',
            name='features_created',
            field=models.IntegerField(default=0),
        ),
        # Add alias_mappings to BoldDeskSyncSchedule
        migrations.AddField(
            model_name='bolddesksyncschedule',
            name='alias_mappings',
            field=models.JSONField(
                blank=True,
                default=dict,
                help_text='Alias mappings for project, feature_type, and severity fields (managed in admin)',
            ),
        ),
        # Create BoldDeskFeatureMapping model
        migrations.CreateModel(
            name='BoldDeskFeatureMapping',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('bolddesk_ticket_id', models.CharField(
                    help_text='BoldDesk ticket ID (e.g., 2203433)',
                    max_length=100,
                    unique=True,
                )),
                ('bolddesk_ticket_url', models.URLField(
                    help_text='Full URL to the BoldDesk ticket',
                )),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('synced_at', models.DateTimeField(
                    blank=True,
                    help_text='Last time bi-directional sync occurred',
                    null=True,
                )),
                ('feature', models.OneToOneField(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name='bolddesk_mapping',
                    to='core.feature',
                )),
            ],
            options={
                'verbose_name': 'BoldDesk Feature Mapping',
                'verbose_name_plural': 'BoldDesk Feature Mappings',
                'ordering': ['-created_at'],
            },
        ),
        # Fix the id field to use UUID default
        migrations.AlterField(
            model_name='bolddesksynclog',
            name='id',
            field=models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False),
        ),
        migrations.AlterField(
            model_name='bolddesksyncschedule',
            name='id',
            field=models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False),
        ),
        migrations.AlterField(
            model_name='bolddesksyncschedule',
            name='interval_value',
            field=models.PositiveIntegerField(default=2, help_text='How often to run the sync (default: 2)'),
        ),
        migrations.AlterField(
            model_name='bolddesksyncschedule',
            name='interval_unit',
            field=models.CharField(
                choices=[('minutes', 'Minutes'), ('hours', 'Hours'), ('days', 'Days')],
                default='hours',
                help_text='Interval unit (default: hours)',
                max_length=10,
            ),
        ),
    ]
