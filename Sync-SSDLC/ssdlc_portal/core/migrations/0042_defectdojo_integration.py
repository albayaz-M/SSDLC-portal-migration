from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ('core', '0041_finding_risk_acceptance_url'),
    ]

    operations = [
        migrations.CreateModel(
            name='DefectDojoProjectMapping',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('test_id', models.PositiveIntegerField(help_text='DefectDojo test ID used for imported findings')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('project', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name='defectdojo_mapping', to='core.project')),
            ],
            options={
                'verbose_name': 'DefectDojo project mapping',
                'verbose_name_plural': 'DefectDojo project mappings',
            },
        ),
        migrations.CreateModel(
            name='DefectDojoFindingImport',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('defectdojo_id', models.PositiveIntegerField(blank=True, null=True)),
                ('status', models.CharField(choices=[('imported', 'Imported'), ('failed', 'Failed')], default='failed', max_length=20)),
                ('last_error', models.TextField(blank=True, default='')),
                ('payload', models.JSONField(blank=True, default=dict)),
                ('attempts', models.PositiveIntegerField(default=0)),
                ('imported_at', models.DateTimeField(blank=True, null=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('finding', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name='defectdojo_import', to='core.finding')),
            ],
            options={
                'verbose_name': 'DefectDojo finding import',
                'verbose_name_plural': 'DefectDojo finding imports',
            },
        ),
    ]
