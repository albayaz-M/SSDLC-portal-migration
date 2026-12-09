# Manually authored — adds Release.category, Release.lifecycle,
# Release.lifecycle_confirmed_closed, Release.version_normalized, and
# replaces the (project, version) unique_together with a unique
# constraint on (project, version_normalized) so that 'V16.1' and
# '16.1' are treated as the same release.

from django.db import migrations, models


def backfill_version_normalized(apps, schema_editor):
    """
    Populate ``version_normalized`` for every existing Release row using
    the same normalization rules as the model's ``save()`` method.
    Also populates ``lifecycle`` and ``category`` with safe defaults
    when missing (model defaults cover new rows).
    """
    Release = apps.get_model('core', 'Release')

    def normalize(raw_version):
        if not raw_version:
            return ''
        v = str(raw_version).strip().lower()
        if not v:
            return ''
        if v.startswith('version'):
            v = v[len('version'):].lstrip()
        while v.startswith('v'):
            v = v[1:]
        v = ''.join(v.split())
        return v

    for release in Release.objects.all():
        release.version_normalized = normalize(release.version)
        # category/lifecycle have model defaults, but be explicit so the
        # historical rows are written deterministically.
        if not release.category:
            release.category = 'minor'
        if not release.lifecycle:
            release.lifecycle = 'open'
        release.save(update_fields=['version_normalized', 'category', 'lifecycle'])


def recompute_release_lifecycle(apps, schema_editor):
    """
    After the data migration populates ``version_normalized``, run
    ``recompute_lifecycle`` for every release so the initial values
    match the real feature state.
    """
    Release = apps.get_model('core', 'Release')
    for release in Release.objects.all():
        features = release.features.all()
        statuses = list(features.values_list('status', flat=True))
        if not statuses:
            new_lifecycle = 'open'
        else:
            completed = {'approved', 'released'}
            pre_work = {'draft', 'backlog', 'on hold'}
            all_done = all(s in completed for s in statuses)
            any_active = any(s not in pre_work for s in statuses)
            if all_done:
                new_lifecycle = 'closed'
            elif any_active:
                new_lifecycle = 'in_progress'
            else:
                new_lifecycle = 'open'

        if release.lifecycle != new_lifecycle:
            release.lifecycle = new_lifecycle
            release.save(update_fields=['lifecycle'])


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0039_finding_json_import_fields'),
    ]

    # ``django-simple-history`` registers triggers on
    # ``core_release`` (and its historical table). PostgreSQL will
    # refuse to ALTER the live table — including adding a unique
    # constraint — while the triggers have unprocessed events from
    # the same transaction. ``atomic = False`` lets each step commit
    # independently so the trigger queue drains between operations.
    atomic = False

    operations = [
        # ------------------------------------------------------------------
        # 1. Add the new fields to the live + historical tables.
        # ------------------------------------------------------------------
        migrations.AddField(
            model_name='release',
            name='version_normalized',
            field=models.CharField(
                blank=True,
                default='',
                help_text=(
                    "Lowercased, stripped of any leading 'v'/'version' "
                    "prefix. Populated automatically from `version` on "
                    "save. Used for matching and unique-together "
                    "validation."
                ),
                max_length=100,
            ),
        ),
        migrations.AddField(
            model_name='historicalrelease',
            name='version_normalized',
            field=models.CharField(
                blank=True,
                default='',
                help_text=(
                    "Lowercased, stripped of any leading 'v'/'version' "
                    "prefix. Populated automatically from `version` on "
                    "save. Used for matching and unique-together "
                    "validation."
                ),
                max_length=100,
            ),
        ),
        migrations.AddField(
            model_name='release',
            name='category',
            field=models.CharField(
                choices=[
                    ('major', 'Major Release'),
                    ('minor', 'Minor Release'),
                    ('hotfix', 'Hotfix Release'),
                    ('internal', 'Internal Release'),
                ],
                default='minor',
                help_text='Type of release: major, minor, hotfix, or internal.',
                max_length=20,
            ),
        ),
        migrations.AddField(
            model_name='historicalrelease',
            name='category',
            field=models.CharField(
                choices=[
                    ('major', 'Major Release'),
                    ('minor', 'Minor Release'),
                    ('hotfix', 'Hotfix Release'),
                    ('internal', 'Internal Release'),
                ],
                default='minor',
                help_text='Type of release: major, minor, hotfix, or internal.',
                max_length=20,
            ),
        ),
        migrations.AddField(
            model_name='release',
            name='lifecycle',
            field=models.CharField(
                choices=[
                    ('open', 'Open'),
                    ('in_progress', 'In Progress'),
                    ('closed', 'Closed'),
                ],
                default='open',
                help_text=(
                    "Lifecycle: open → in_progress (auto, when any linked "
                    "feature moves out of draft/backlog/on hold) → closed "
                    "(auto, when all features are approved/released). "
                    "Auto-reopens to 'in_progress' if a new feature is "
                    "added or an existing feature is moved back to an "
                    "active status."
                ),
                max_length=20,
            ),
        ),
        migrations.AddField(
            model_name='historicalrelease',
            name='lifecycle',
            field=models.CharField(
                choices=[
                    ('open', 'Open'),
                    ('in_progress', 'In Progress'),
                    ('closed', 'Closed'),
                ],
                default='open',
                help_text=(
                    "Lifecycle: open → in_progress (auto, when any linked "
                    "feature moves out of draft/backlog/on hold) → closed "
                    "(auto, when all features are approved/released). "
                    "Auto-reopens to 'in_progress' if a new feature is "
                    "added or an existing feature is moved back to an "
                    "active status."
                ),
                max_length=20,
            ),
        ),
        migrations.AddField(
            model_name='release',
            name='lifecycle_confirmed_closed',
            field=models.BooleanField(
                default=False,
                help_text=(
                    "Set to True when the user explicitly confirms "
                    "closure. While False, the release can be "
                    "auto-reopened by a new feature. Once confirmed-closed, "
                    "the release is locked unless an admin manually "
                    "re-opens it."
                ),
            ),
        ),
        migrations.AddField(
            model_name='historicalrelease',
            name='lifecycle_confirmed_closed',
            field=models.BooleanField(
                default=False,
                help_text=(
                    "Set to True when the user explicitly confirms "
                    "closure. While False, the release can be "
                    "auto-reopened by a new feature. Once confirmed-closed, "
                    "the release is locked unless an admin manually "
                    "re-opens it."
                ),
            ),
        ),

        # ------------------------------------------------------------------
        # 2. Drop the old (project, version) uniqueness rule.
        # ------------------------------------------------------------------
        migrations.AlterUniqueTogether(
            name='release',
            unique_together=set(),
        ),

        # ------------------------------------------------------------------
        # 3. Backfill version_normalized + safe defaults for the new fields.
        # ------------------------------------------------------------------
        migrations.RunPython(backfill_version_normalized, migrations.RunPython.noop),

        # ------------------------------------------------------------------
        # 4. Recompute lifecycle for existing releases so the planner
        #    shows the right state from the first request.
        # ------------------------------------------------------------------
        migrations.RunPython(recompute_release_lifecycle, migrations.RunPython.noop),

        # ------------------------------------------------------------------
        # 5. Add the new (project, version_normalized) unique constraint.
        # ------------------------------------------------------------------
        migrations.AddConstraint(
            model_name='release',
            constraint=models.UniqueConstraint(
                fields=('project', 'version_normalized'),
                name='unique_project_release_version_normalized',
            ),
        ),
    ]
