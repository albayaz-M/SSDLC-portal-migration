"""
Core app models for SSDLC Portal
Defines all entities: User, Team, Project, Feature, SDLCPhase, Review, Document, AuditLog
"""

import uuid
from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
from simple_history.models import HistoricalRecords

from django.core.exceptions import ValidationError
from django.core.validators import URLValidator, MaxLengthValidator
import datetime


# ============================================================================
# User Role Choices
# ============================================================================
USER_ROLE_CHOICES = [
    ('admin', 'System Administrator'),
    ('project_owner', 'Project Owner'),
    ('team_lead', 'Team Lead'),
    ('reviewer', 'Reviewer'),
    ('viewer', 'Viewer'),
]


# ============================================================================
# Team Model
# ============================================================================
class Team(models.Model):
    """
    Represents security/compliance teams (AppSec, Network, VAPT, etc.)
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255, unique=True)
    description = models.TextField()
    strength = models.IntegerField(default=0, help_text="Number of team members")
    role_description = models.TextField(help_text="Description of what reviews this team performs")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    history = HistoricalRecords()

    class Meta:
        verbose_name = 'Team'
        verbose_name_plural = 'Teams'
        ordering = ['name']

    def __str__(self):
        return self.name


# ============================================================================
# User Extension (for role and team assignment)
# ============================================================================
class UserProfile(models.Model):
    """
    Extended user profile to store application-specific role, team membership,
    and per-user integration credentials (e.g. BoldDesk PAT token).
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    role = models.CharField(max_length=20, choices=USER_ROLE_CHOICES, default='viewer')
    team = models.ForeignKey(Team, on_delete=models.SET_NULL, null=True, blank=True, related_name='members')
    is_active = models.BooleanField(default=True)
    # ------------------------------------------------------------------
    # Per-user BoldDesk credentials (override the .env BOLDDESK_API_KEY).
    # When both are set, ticket updates originating from this user are
    # attributed to their BoldDesk account instead of the shared service
    # account. Stored encrypted-at-rest is left to the deployment; the
    # CharField is hidden from the admin list and excluded from dumps.
    # ------------------------------------------------------------------
    bolddesk_api_key = models.CharField(
        max_length=512,
        blank=True,
        default='',
        help_text=(
            "Per-user BoldDesk Personal Access Token. When set, ticket "
            "updates from this user are attributed to their BoldDesk "
            "account. Falls back to BOLDDESK_API_KEY (env) when blank."
        ),
    )
    bolddesk_domain = models.CharField(
        max_length=255,
        blank=True,
        default='',
        help_text=(
            "Optional per-user BoldDesk domain override "
            "(e.g. acme.bolddesk.com). Falls back to BOLDDESK_DOMAIN env."
        ),
    )
    defectdojo_reporter_id = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="DefectDojo reporter user ID used for imported findings.",
    )
    bolddesk_token_set_at = models.DateTimeField(
        null=True,
        blank=True,
        editable=False,
        help_text="When the BoldDesk PAT token was last saved for this user.",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    history = HistoricalRecords()

    class Meta:
        verbose_name = 'User Profile'
        verbose_name_plural = 'User Profiles'

    def __str__(self):
        return f"{self.user.get_full_name() or self.user.username} ({self.get_role_display()})"

    # ------------------------------------------------------------------
    # Convenience helpers for the BoldDesk integration layer
    # ------------------------------------------------------------------
    def has_bolddesk_token(self) -> bool:
        """Return True when this user has a usable PAT token configured."""
        return bool((self.bolddesk_api_key or '').strip())

    def get_bolddesk_credentials(self):
        """
        Return ``(api_key, domain)`` for this user, falling back to the
        global environment variables when the user has not configured a
        personal override. Used by the BoldDesk API client when it needs
        to act on behalf of a specific engineer.
        """
        from django.conf import settings

        api_key = (self.bolddesk_api_key or '').strip() or getattr(
            settings, 'BOLDDESK_API_KEY', ''
        )
        domain = (self.bolddesk_domain or '').strip() or getattr(
            settings, 'BOLDDESK_DOMAIN', 'vapt.bolddesk.com'
        )
        return api_key, domain


# ============================================================================
# SDLC Phase Model
# ============================================================================
class SDLCPhase(models.Model):
    """
    Represents the phases in the secure software development lifecycle
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=100, unique=True)
    order_index = models.IntegerField(unique=True, help_text="Order of phase in workflow")
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    # When True, more than one Review per (feature, team) is allowed for
    # this phase. Useful for the Testing phase which may have multiple
    # distinct reviews (e.g. one for DAST, one for Pentest requirements).
    # The Review model relies on this flag in a database-level
    # UniqueConstraint to skip the standard "one review per team" rule.
    allow_multiple_reviews_per_team = models.BooleanField(
        default=False,
        help_text=(
            "When checked, the (feature, team) combination may have "
            "multiple reviews for this phase. All other phases enforce a "
            "strict (feature, team, sdlc_phase) unique constraint."
        ),
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    history = HistoricalRecords()

    class Meta:
        verbose_name = 'SDLC Phase'
        verbose_name_plural = 'SDLC Phases'
        ordering = ['order_index']

    def clean(self):
        """
        Validate that the name cannot be changed if reviews exist.
        """
        # During creation, Django might assign a UUID before saving.
        # Use a try-except block to safely handle cases where the phase is being created.
        if self.pk:
            try:
                # Use .get() but catch DoesNotExist to confirm this is a new record
                original = SDLCPhase.objects.get(pk=self.pk)
                if original.name != self.name and self.reviews.exists():
                    raise ValidationError(
                        {'name': "Cannot change the phase name because there are existing reviews assigned to it."}
                    )
            except (SDLCPhase.DoesNotExist, ValidationError) as e:
                if isinstance(e, ValidationError):
                    raise e
                # If DoesNotExist, it's a new record, so validation is not needed
                pass
        super().clean()

    def save(self, *args, **kwargs):
        """
        Persist the phase, then mirror the new value of
        ``allow_multiple_reviews_per_team`` onto every existing Review
        that references this phase. This keeps the partial unique
        constraint in ``Review.Meta`` accurate even when an admin flips
        the flag after reviews have already been created.

        Note for admins:
        Disabling the flag is a one-way action that can ONLY succeed when
        the existing reviews do not violate the new constraint. If the
        phase already has multiple reviews for the same (feature, team),
        the bulk update will fail with ``IntegrityError`` — in that case
        the admin should clean up duplicates manually before disabling
        the flag.
        """
        # Detect a transition of the flag so we only run the bulk update
        # when the value actually changes (avoids unnecessary writes).
        previous_value = None
        if self.pk:
            try:
                previous_value = SDLCPhase.objects.get(pk=self.pk).allow_multiple_reviews_per_team
            except SDLCPhase.DoesNotExist:
                previous_value = None
        super().save(*args, **kwargs)
        if previous_value is not None and previous_value != self.allow_multiple_reviews_per_team:
            from .models import Review  # local import to avoid circular
            try:
                Review.objects.filter(sdlc_phase_id=self.pk).update(
                    allow_multiple_reviews_for_phase=self.allow_multiple_reviews_per_team
                )
            except Exception as exc:
                # Enabling the flag is always safe; disabling it can
                # fail if the database already contains more than one
                # review for the same (feature, team) pair. Revert the
                # flag in that case and re-raise so the admin gets a
                # clear error message.
                import logging
                logging.getLogger(__name__).error(
                    "Failed to propagate allow_multiple_reviews_per_team=%s "
                    "to existing reviews for phase %s: %s. The flag has "
                    "been reverted to its previous value. Clean up the "
                    "duplicate reviews first and try again.",
                    self.allow_multiple_reviews_per_team, self.pk, exc,
                )
                self.allow_multiple_reviews_per_team = previous_value
                # Bypass our own save() to avoid infinite recursion and
                # since the field value is already the only thing that
                # changed.
                SDLCPhase.objects.filter(pk=self.pk).update(
                    allow_multiple_reviews_per_team=previous_value
                )
                raise

    def __str__(self):
        return self.name


# ============================================================================
# Project Model
# ============================================================================
PRODUCT_TYPE_CHOICES = [
    ('saas', 'SaaS'),
    ('component', 'Component'),
    ('library', 'Library'),
    ('on_prem', 'On-Premises'),
    ('mobile', 'Mobile App'),
    ('web', 'Web Application'),
    ('api', 'API'),
    ('other', 'Other'),
]


class Project(models.Model):
    """
    Represents a product/project that needs SSDLC governance
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255)
    product_type = models.CharField(max_length=50, choices=PRODUCT_TYPE_CHOICES)
    description = models.TextField(blank=True)
    urls = models.TextField(blank=True, help_text="Comma-separated URLs (prod, staging, API endpoints, etc.)")
    owner = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='owned_projects')
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    history = HistoricalRecords()

    class Meta:
        verbose_name = 'Project'
        verbose_name_plural = 'Projects'
        ordering = ['-created_at']
        unique_together = ['name', 'product_type']

    def __str__(self):
        return self.name


class DefectDojoProjectMapping(models.Model):
    """DefectDojo test configured for a SSDLC project."""
    project = models.OneToOneField(
        Project, on_delete=models.CASCADE, related_name='defectdojo_mapping'
    )
    test_id = models.PositiveIntegerField(help_text='DefectDojo test ID used for imported findings')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'DefectDojo project mapping'
        verbose_name_plural = 'DefectDojo project mappings'

    def __str__(self):
        return f'{self.project.name} -> test {self.test_id}'

    def get_urls_list(self):
        """Parse URLs as a list"""
        if self.urls:
            return [url.strip() for url in self.urls.split(',')]
        return []


# ============================================================================
# ProjectAlias Model (external name → Project mapping)
# ============================================================================
class ProjectAlias(models.Model):
    """
    Maps an "external" product/platform name (the value that arrives
    from a third-party integration such as BoldDesk's
    ``cf_productplatform`` custom field) to an existing SSDLC
    ``Project`` row.

    This exists so the sync layer never has to auto-create a new
    Project for a slightly-mismatched label such as ``"BoldSign"`` vs
    the canonical ``"Bold Sign"``. Instead, an admin (or Project owner)
    declares the alias from the project detail page, and the next sync
    resolves the external name back to the right project.

    Each alias row is unique per ``(project, value)`` pair. Aliases are
    matched case-insensitively and whitespace-insensitively — see
    ``ProjectAlias.find_project()`` for the exact matching rules.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(
        Project,
        on_delete=models.CASCADE,
        related_name='aliases',
        help_text="The Project this external name should resolve to.",
    )
    value = models.CharField(
        max_length=255,
        help_text=(
            "External product/platform name to map to this Project. "
            "Example: 'BoldSign' or 'bold sign' will both map to a "
            "Project whose real name is 'Bold Sign'."
        ),
    )
    note = models.CharField(
        max_length=255,
        blank=True,
        default='',
        help_text="Optional free-text note (e.g. 'Used by BoldDesk picklist')",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='project_aliases_created',
    )

    history = HistoricalRecords()

    class Meta:
        verbose_name = 'Project Alias'
        verbose_name_plural = 'Project Aliases'
        ordering = ['value']
        constraints = [
            # The same external name cannot map to two different projects
            # — otherwise the sync would have to pick one arbitrarily.
            models.UniqueConstraint(
                fields=['value'],
                name='unique_project_alias_value',
            ),
        ]

    def __str__(self):
        return f"{self.value} → {self.project.name}"

    @staticmethod
    def _normalize(value: str) -> str:
        """Lower-case + collapse whitespace so 'BoldSign' == 'Bold Sign'."""
        return ''.join((value or '').lower().split())

    @classmethod
    def find_project(cls, external_name: str):
        """
        Return the Project that ``external_name`` maps to, or ``None``
        if no alias matches.

        Match rules:
          * case-insensitive
          * whitespace-insensitive (so "BoldSign" and "Bold Sign"
            both resolve to the same alias row)
        """
        if not external_name:
            return None
        target = cls._normalize(external_name)
        for alias in cls.objects.select_related('project').only('value', 'project__id', 'project__name', 'project__is_active'):
            if cls._normalize(alias.value) == target:
                return alias.project
        return None


# ============================================================================
# Release Model
# ============================================================================
# Release category choices
RELEASE_CATEGORY_CHOICES = [
    ('major', 'Major Release'),
    ('minor', 'Minor Release'),
    ('hotfix', 'Hotfix Release'),
    ('internal', 'Internal Release'),
]

# Release lifecycle choices (auto-derived by signal but editable in admin/form)
RELEASE_LIFECYCLE_CHOICES = [
    ('open', 'Open'),
    ('in_progress', 'In Progress'),
    ('closed', 'Closed'),
]


def normalize_release_version(raw_version):
    """
    Normalize a release version string so that variants like
    ``'V16.1'``, ``'vvv16.1'``, ``'Vv16.1'``, ``'version16.1'`` and
    ``'16.1'`` all map to the same value.

    Rules (applied in order):
      1. Lower-case the value.
      2. Strip a leading ``'version'`` token (e.g. ``'version16.1'`` → ``'16.1'``).
      3. Strip any leading ``'v'`` characters (one or more, e.g. ``'vvv'``).
      4. Strip surrounding whitespace.
      5. Collapse internal whitespace.

    Returns ``''`` for ``None`` or empty input.
    """
    if not raw_version:
        return ''
    v = str(raw_version).strip().lower()
    if not v:
        return ''
    # Strip a leading literal "version" token (with optional whitespace after it)
    if v.startswith('version'):
        v = v[len('version'):].lstrip()
    # Strip any leading 'v' characters (e.g. vvv16.1, v16.1)
    while v.startswith('v'):
        v = v[1:]
    # Collapse remaining internal whitespace
    v = ''.join(v.split())
    return v


class Release(models.Model):
    """
    Represents a specific release version for a project
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='releases')
    version = models.CharField(max_length=100)
    # Normalized version used for matching/releases equality. Always
    # populated by ``save()`` so two releases created with
    # ``'V16.1'`` and ``'16.1'`` are recognised as the same version.
    version_normalized = models.CharField(
        max_length=100,
        blank=True,
        default='',
        help_text=(
            "Lowercased, stripped of any leading 'v'/'version' prefix. "
            "Populated automatically from `version` on save. Used for "
            "matching and unique-together validation."
        ),
    )
    category = models.CharField(
        max_length=20,
        choices=RELEASE_CATEGORY_CHOICES,
        default='minor',
        help_text="Type of release: major, minor, hotfix, or internal.",
    )
    lifecycle = models.CharField(
        max_length=20,
        choices=RELEASE_LIFECYCLE_CHOICES,
        default='open',
        help_text=(
            "Lifecycle: open → in_progress (auto, when any linked "
            "feature moves out of draft/backlog/on hold) → closed "
            "(auto, when all features are approved/released). "
            "Auto-reopens to 'in_progress' if a new feature is "
            "added or an existing feature is moved back to an "
            "active status."
        ),
    )
    lifecycle_confirmed_closed = models.BooleanField(
        default=False,
        help_text=(
            "Set to True when the user explicitly confirms closure. "
            "While False, the release can be auto-reopened by a new "
            "feature. Once confirmed-closed, the release is locked "
            "unless an admin manually re-opens it."
        ),
    )
    planned_release_date = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    history = HistoricalRecords()

    class Meta:
        verbose_name = 'Release'
        verbose_name_plural = 'Releases'
        ordering = ['-planned_release_date', '-version']
        # Use the normalized version in the unique constraint so that
        # `V16.1` and `16.1` cannot co-exist for the same project.
        constraints = [
            models.UniqueConstraint(
                fields=['project', 'version_normalized'],
                name='unique_project_release_version_normalized',
            ),
        ]

    def __str__(self):
        return f"{self.project.name} - {self.version}"

    def save(self, *args, **kwargs):
        # Keep ``version_normalized`` in sync with ``version`` so any
        # downstream matching (Feature.release assignment, version
        # filters, list views) treats ``V16.1`` and ``16.1`` as
        # equivalent.
        self.version_normalized = normalize_release_version(self.version)
        super().save(*args, **kwargs)

    def recompute_lifecycle(self, save=True):
        """
        Recompute ``self.lifecycle`` from the status of linked features.

        Rules (per the agreed product behaviour):
          * ``open``  – no active features, OR all features are still in
            a pre-work status (``draft`` / ``backlog`` / ``on hold``).
          * ``in_progress`` – at least one feature has moved out of
            the pre-work statuses but not all features are completed.
          * ``closed`` – every linked feature is in
            ``approved`` or ``released``.

        A release the user has explicitly confirmed-closed
        (``lifecycle_confirmed_closed=True``) is *not* automatically
        re-opened by ``recompute_lifecycle``; the admin can still
        toggle ``lifecycle_confirmed_closed`` off to resume auto
        management. Until confirmed, adding a new feature (or moving
        an existing one back to an active status) reopens a closed
        release to ``in_progress``.
        """
        # A release with no linked features stays "open" – there is
        # nothing to close yet.
        features = self.features.all()
        if not features.exists():
            new_lifecycle = 'open'
        else:
            feature_statuses = list(features.values_list('status', flat=True))
            completed = {'approved', 'released'}
            pre_work = {'draft', 'backlog', 'on hold'}
            all_done = all(s in completed for s in feature_statuses)
            any_active = any(s not in pre_work for s in feature_statuses)

            if all_done:
                new_lifecycle = 'closed'
            elif any_active:
                new_lifecycle = 'in_progress'
            else:
                new_lifecycle = 'open'

        if self.lifecycle_confirmed_closed and new_lifecycle != 'closed':
            # User has locked the release. Don't override the lock.
            return self.lifecycle

        if self.lifecycle != new_lifecycle:
            self.lifecycle = new_lifecycle
            if save:
                # Use update() to avoid re-triggering the post_save
                # signal chain (which itself calls recompute_lifecycle
                # on the same instance, risking recursion).
                Release.objects.filter(pk=self.pk).update(lifecycle=new_lifecycle)
        return new_lifecycle

    def reopen(self, user=None, save=True):
        """
        Manually re-open a confirmed-closed release. Clears
        ``lifecycle_confirmed_closed`` and flips ``lifecycle`` back to
        ``in_progress`` so the auto-derivation can take over again.
        """
        self.lifecycle_confirmed_closed = False
        self.lifecycle = 'in_progress'
        if save:
            Release.objects.filter(pk=self.pk).update(
                lifecycle=self.lifecycle,
                lifecycle_confirmed_closed=False,
            )
        return self.lifecycle


# ============================================================================
# Feature Model
# ============================================================================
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


FEATURE_Type_CHOICES = [
    ('Feature', 'Feature'),
    ('Query', 'Query'),
    ('Feature_improvement', 'Feature Improvement'),
    ('Scan', 'Scan'),
    ('released', 'Released'),
    ('Other', 'Other'),
]

FEATURE_severity_CHOICES = [
    ('Critical', 'Critical'),
    ('High', 'High'),
    ('Medium', 'Medium'),
    ('Low', 'Low'),
    ('Info', 'Info'),
]


FEATURE_COMPLEXITY_CHOICES = [
    ('micro', 'Micro (very small like 1 endpoint changes or very small changes)'),
    ('mini', 'Mini (2-3 endpoints, which doesn\'t need DFD)'),
    ('medium', 'Medium (5- 10 endpoints) need DFD'),
    ('large', 'Large (10 - 30 endpoints)'),
    ('big', 'Big (more than 30 - 50 endpoints)'),
    ('giant', 'Giant (more than 50 endpoints)'),
]


# ============================================================================
# BoldDesk custom field choices
# ============================================================================
# These mirror the BoldDesk `cf_release_type`, `cf_app_type` and
# `cf_type_of_change` picklists. The exact label text is shown to the user
# in the feature detail page; the values stored on the Feature model are
# the BoldDesk numeric IDs (stored as strings for forward-compat with
# multi-select inputs from BoldDesk).
#
# The numeric IDs are also used by the BoldDesk sync service when it
# decides which team(s) should pick up the ticket (AppSec vs. VAPT), so
# the values MUST match the IDs published in the BoldDesk admin.
# ============================================================================
FEATURE_RELEASE_TYPE_CHOICES = [
    ('95', 'Major Release'),
    ('96', 'Minor Release'),
    ('97', 'Hotfix Release'),
]

FEATURE_APP_TYPE_CHOICES = [
    ('98', 'Web Application'),
    ('99', 'API'),
    ('100', 'Mobile Application'),
    ('101', 'Desktop Application'),
    ('102', 'SDK / Library'),
]

# type_of_change has the largest impact on review creation:
#  - 79 (Code Changes), 88 (New component/repo), 89 (New product) → AppSec
#  - 94 (3rd party / Dependency changes) → VAPT only AND the OSL approval
#    URL must be included in the VAPT Development phase review
#  - 81 (Cloud/Infrastructure) → VAPT only
#  - 80, 82, 83, 84, 85, 86, 87, 90, 91, 92, 93 → reserved / not in current
#    BoldDesk picklist. Listed as choices in case they are re-introduced
#    in the future; sync logic falls back to VAPT-only for any non-AppSec
#    code.
FEATURE_TYPE_OF_CHANGE_CHOICES = [
    ('79', 'Code Changes'),
    ('94', '3rd party / Dependency changes'),
    ('81', 'Cloud/Infrastructure'),
    ('88', 'New component/repo'),
    ('89', 'New product'),
]

# Helper sets that the sync service consumes. Defined here so the
# "what triggers AppSec vs. VAPT" policy is in one place.
APPSEC_TYPE_OF_CHANGE_IDS = {'79', '88', '89'}
VAPT_TYPE_OF_CHANGE_IDS = {'79', '81', '88', '89', '94'}
# 3rd party / Dependency changes (id 94) needs the OSL URL injected in
# the VAPT Development phase review.
OSL_APPROVAL_TYPE_OF_CHANGE_IDS = {'94'}


class Feature(models.Model):
    """
    Represents a feature within a project that requires SSDLC review
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='features')
    release = models.ForeignKey(Release, on_delete=models.SET_NULL, null=True, blank=True, related_name='features')
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=FEATURE_STATUS_CHOICES, default='draft')
    feature_type = models.CharField(max_length=20, choices=FEATURE_Type_CHOICES, default='Feature')
    severity = models.CharField(max_length=20, choices=FEATURE_severity_CHOICES, default='Medium')
    complexity = models.CharField(max_length=20, choices=FEATURE_COMPLEXITY_CHOICES)
    planned_start_date = models.DateTimeField(null=True, blank=True)
    planned_release_date = models.DateTimeField(null=True, blank=True)
    is_released = models.BooleanField(default=False)
    is_noc_feature = models.BooleanField(default=False, help_text="Is this a NOC (Network Operations Center) related feature?")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    NocDoc_url = models.URLField(blank=True, help_text="Link to the Noc Document Center")
    urls = models.JSONField(default=list, blank=True, help_text="Comma-separated URLs (pentesting, SAST ticket, etc.)")

    # ------------------------------------------------------------------
    # BoldDesk custom field mirrors
    # ------------------------------------------------------------------
    # The IDs from `cf_release_type`, `cf_app_type` and `cf_type_of_change`
    # are persisted here so they can be displayed on the feature detail
    # page and used by the sync service when it decides which review(s)
    # to create. The OSL approval URL is intentionally NOT stored on the
    # Feature model — per the stakeholder requirement it is injected as
    # an HTML block into the VAPT Development phase review's
    # `input_details` at sync time. Storing it on every Feature would
    # duplicate the link on tickets that do not need it.
    release_type = models.CharField(
        max_length=20,
        choices=FEATURE_RELEASE_TYPE_CHOICES,
        blank=True,
        default='',
        help_text=(
            "BoldDesk cf_release_type. Stored as the BoldDesk numeric ID "
            "(e.g. '95' = Major Release). Populated automatically by the "
            "BoldDesk sync service."
        ),
    )
    app_type = models.CharField(
        max_length=20,
        choices=FEATURE_APP_TYPE_CHOICES,
        blank=True,
        default='',
        help_text=(
            "BoldDesk cf_app_type. Stored as the BoldDesk numeric ID "
            "(e.g. '98' = Web Application). Populated automatically by the "
            "BoldDesk sync service."
        ),
    )
    type_of_change = models.CharField(
        max_length=255,
        blank=True,
        default='',
        help_text=(
            "BoldDesk cf_type_of_change. Comma-separated list of "
            "BoldDesk numeric IDs (e.g. '79,94'). Drives which team(s) "
            "(AppSec / VAPT) the BoldDesk sync creates reviews for. "
            "Populated automatically by the BoldDesk sync service."
        ),
    )
    
    # def clean(self):
            # super().clean()
            # if self.urls in (None, ""):
            #     return

            # if not isinstance(self.urls, list):
            #     raise ValidationError({"urls": "Must be a list of objects like [{'name': '...', 'url': '...'}]."})

            # url_validator = URLValidator()

            # for i, item in enumerate(self.urls):
            #     if not isinstance(item, dict):
            #         raise ValidationError({"urls": f"Item #{i+1} must be an object/dict."})

            #     name = item.get("name")
            #     url = item.get("url")

            #     if not name or not isinstance(name, str):
            #         raise ValidationError({"urls": f"Item #{i+1}: 'name' is required."})

            #     if not url or not isinstance(url, str):
            #         raise ValidationError({"urls": f"Item #{i+1}: 'url' is required."})

            #     try:
            #         url_validator(url)
            #     except ValidationError:
            #         raise ValidationError({"urls": f"Item #{i+1}: invalid URL '{url}'."})

    history = HistoricalRecords()

    class Meta:
        verbose_name = 'Feature'
        verbose_name_plural = 'Features'
        ordering = ['-created_at']
        unique_together = ['project', 'name']

    def __str__(self):
        return f"{self.project.name} - {self.name}"

    def get_urls_list(self):
        """Parse URLs as a list"""
        if self.urls:
            return [url.strip() for url in self.urls.split(',')]
        return []

    # ------------------------------------------------------------------
    # BoldDesk custom field helpers
    # ------------------------------------------------------------------
    def get_type_of_change_ids(self) -> set:
        """
        Return the BoldDesk ``cf_type_of_change`` values as a set of
        trimmed strings. Empty / None / blank values yield an empty set.

        Stored on the Feature as a comma-separated list (e.g. ``"79,94"``)
        so the column works for both single- and multi-select BoldDesk
        inputs and is trivial to display in admin / templates.
        """
        raw = (self.type_of_change or '').strip()
        if not raw:
            return set()
        return {piece.strip() for piece in raw.split(',') if piece.strip()}

    def has_type_of_change_id(self, code_id) -> bool:
        """
        Return True if the given BoldDesk numeric ID (e.g. ``'79'``) is
        present in this Feature's ``type_of_change`` field. Accepts both
        string and int inputs.
        """
        return str(code_id).strip() in self.get_type_of_change_ids()


# ============================================================================
# Review Model (SSDLC Record - Team x Feature x Phase)
# ============================================================================
REVIEW_STATUS_CHOICES = [
    ('open', 'Open'),
    ('started', 'Started'),
    ('in_progress', 'In Progress'),
    ('approved', 'Approved'),
    ('declined', 'Declined'),
    ('review', 'Review'),
    ('closed', 'Closed'),
]


class Review(models.Model):
    """
    Core entity: Captures SSDLC review status for a team at a specific phase for a feature
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    feature = models.ForeignKey(Feature, on_delete=models.CASCADE, related_name='reviews')
    team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name='reviews')
    sdlc_phase = models.ForeignKey(SDLCPhase, on_delete=models.CASCADE, related_name='reviews')
    # Review Details
    input_details = models.TextField(blank=True, help_text="Review details, checklist, findings")
    result_summary = models.TextField(blank=True, help_text="Summary of review results and decisions")
    status = models.CharField(max_length=20, choices=REVIEW_STATUS_CHOICES, default='open')
    comments = models.TextField(blank=True)
    username = models.CharField(max_length=150, blank=True, help_text="Reviewer username")
    # Azure DevOps Integration
    ado_url = models.URLField(blank=True, null=True, help_text="Link to Azure DevOps Work Item")
    sync_to_ado = models.BooleanField(default=False, help_text="Automatically sync status changes to ADO")
    total_time_spent = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True, help_text="Total time spent on the task from ADO")
    
    # BoldDesk Integration
    created_by_bolddesk_sync = models.BooleanField(default=False, help_text="Indicates if review was auto-created by BoldDesk sync")
    
    # Denormalised flag mirroring ``SDLCPhase.allow_multiple_reviews_per_team``.
    # When True, the (feature, team, sdlc_phase) unique constraint is
    # intentionally skipped so multiple reviews for the same
    # (feature, team) pair can exist (e.g. several Testing phase reviews
    # for DAST, Pentest, etc.). The value is refreshed automatically by
    # ``_sync_phase_multi_review_flag`` whenever the row is saved.
    allow_multiple_reviews_for_phase = models.BooleanField(
        default=False,
        editable=False,
        help_text=(
            "Mirror of SDLCPhase.allow_multiple_reviews_per_team. When "
            "True, multiple reviews per (feature, team) are allowed for "
            "this phase. Maintained automatically — do not edit."
        ),
    )
    
    # Threat and Finding Metrics
    suspected_threats = models.IntegerField(default=0, help_text="Number of suspected threats identified in Design Phase")
    tested_threats = models.IntegerField(default=0, help_text="Number of threats tested in Testing Phase")
    findings_count = models.IntegerField(default=0, help_text="Total number of findings discovered")
    
    # Severity Breakdown
    finding_critical = models.IntegerField(default=0, verbose_name="Critical Findings")
    finding_high = models.IntegerField(default=0, verbose_name="High Findings")
    finding_medium = models.IntegerField(default=0, verbose_name="Medium Findings")
    finding_low = models.IntegerField(default=0, verbose_name="Low Findings")
    finding_info = models.IntegerField(default=0, verbose_name="Info Findings")

    # Assignments and Tracking
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='reviews_created')
    assigned_to = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='reviews_assigned')
    assigned_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='reviews_assigned_by')
    assigned_by_at = models.DateTimeField(null=True, blank=True)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    approved_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='reviews_approved',
        help_text='User who approved this review'
    )
    
    is_active = models.BooleanField(default=True)
    
    history = HistoricalRecords()

    class Meta:
        verbose_name = 'Review'
        verbose_name_plural = 'Reviews'
        ordering = ['-created_at']
        # Uniqueness rules:
        #   * For ALL reviews where ``allow_multiple_reviews_for_phase`` is
        #     False, enforce a strict (feature, team, sdlc_phase) unique
        #     constraint so we never end up with two reviews for the same
        #     (team, feature, phase) combination.
        #   * For reviews where ``allow_multiple_reviews_for_phase`` is True
        #     (e.g. "Testing phase"), multiple reviews per (feature, team)
        #     pair are intentionally allowed (one for DAST, one for Pentest
        #     requirements review, etc.).
        #
        # The condition references a LOCAL boolean column
        # (``allow_multiple_reviews_for_phase``) so the database can build
        # a real partial unique index. Joined-field conditions are not
        # permitted by Django's constraint validation, hence the
        # denormalised flag below. The flag is kept in sync with the
        # related ``SDLCPhase.allow_multiple_reviews_per_team`` via the
        # ``_sync_phase_multi_review_flag`` helper called from
        # ``save()``.
        constraints = [
            models.UniqueConstraint(
                fields=['feature', 'team', 'sdlc_phase'],
                condition=models.Q(allow_multiple_reviews_for_phase=False),
                name='unique_review_per_feature_team_phase',
            ),
        ]

    def __str__(self):
        return f"{self.feature.name} - {self.team.name} - {self.sdlc_phase.name}"

    def save(self, *args, **kwargs):
        """
        Keep ``allow_multiple_reviews_for_phase`` in sync with the linked
        ``SDLCPhase.allow_multiple_reviews_per_team`` before persisting.
        This is what allows the partial unique constraint in ``Meta`` to
        skip the standard "one review per team" rule for the Testing phase
        (and any other phase that opts in).
        """
        self._sync_phase_multi_review_flag()
        super().save(*args, **kwargs)

    def _sync_phase_multi_review_flag(self):
        """
        Mirror the ``SDLCPhase.allow_multiple_reviews_per_team`` value
        onto the local ``allow_multiple_reviews_for_phase`` column.
        Safe to call when ``sdlc_phase`` is unset.
        """
        if self.sdlc_phase_id is None:
            return
        try:
            phase = self.sdlc_phase
        except SDLCPhase.DoesNotExist:
            return
        self.allow_multiple_reviews_for_phase = bool(
            getattr(phase, 'allow_multiple_reviews_per_team', False)
        )

    def can_approve(self):
        """Check if review can transition to approved"""
        return self.status in ['in_progress'] and self.result_summary.strip() != ''


class FindingReport(models.Model):
    """A titled external finding report link attached to a review."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    review = models.ForeignKey(
        Review,
        on_delete=models.CASCADE,
        related_name='finding_reports',
    )
    title = models.CharField(max_length=255)
    url = models.URLField(max_length=2000)
    is_reviewed = models.BooleanField(default=False)
    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='finding_reports_created',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at', 'id']
        verbose_name = 'Finding report'
        verbose_name_plural = 'Finding reports'

    def __str__(self):
        return self.title


# ============================================================================
# Document Model
# ============================================================================

from django.utils.text import get_valid_filename
import os
def review_document_upload_path(instance, original_filename):
    """
    Save to: documents/<review_id>/<file_name>.<ext>
    - review_id comes from instance.review_id
    - file_name comes from instance.file_name (form field)
    - ext comes from uploaded file (original_filename)
    """
    # extension from uploaded file
    ext = os.path.splitext(original_filename)[1].lower()

    # use user-entered file_name if provided, else fallback to original name (without ext)
    base = (instance.file_name or os.path.splitext(original_filename)[0]).strip()

    # sanitize filename (avoid path traversal, weird chars)
    base = get_valid_filename(base)

    
    # short unique suffix from document UUID
    suffix = str(instance.id)[:8]


    # IMPORTANT: instance.review_id must be set before save()
    return f"documents/{instance.review_id}/{base}_{suffix}{ext}"



class Document(models.Model):
    """
    Stores document metadata for features and reviews
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    feature = models.ForeignKey(Feature, on_delete=models.CASCADE, null=True, blank=True, related_name='documents')
    review = models.ForeignKey(Review, on_delete=models.CASCADE, null=True, blank=True, related_name='documents')
    
    document_type = models.CharField(
        max_length=100,
        choices=[
            ('threat_model', 'Threat Model'),
            ('design_doc', 'Design Document'),
            ('test_report', 'Test Report'),
            ('security_review', 'Security Review'),
            ('architecture', 'Architecture'),
            ('risk_assessment', 'Risk Assessment'),
            ('checklist', 'Checklist'),
            ('other', 'Other'),
        ],
        default='other'
    )
    
    file_name = models.CharField(max_length=255)
    file_path = models.FileField(upload_to=review_document_upload_path, blank=True, null=True)

    file_url = models.URLField(blank=True, help_text="External URL if not uploading file")
    
    uploaded_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    version = models.IntegerField(default=1)
    
    is_active = models.BooleanField(default=True)
    
    class Meta:
        verbose_name = 'Document'
        verbose_name_plural = 'Documents'
        ordering = ['-uploaded_at']

    def __str__(self):
        return self.file_name


# ============================================================================
# Audit Log Model
# ============================================================================
class AuditLog(models.Model):
    """
    Immutable audit trail for compliance and security
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    
    entity_type = models.CharField(
        max_length=50,
        choices=[
            ('user', 'User'),
            ('team', 'Team'),
            ('project', 'Project'),
            ('feature', 'Feature'),
            ('review', 'Review'),
            ('sdlc_phase', 'SDLC Phase'),
            ('document', 'Document'),
        ]
    )
    entity_id = models.CharField(max_length=255)
    
    action = models.CharField(
        max_length=50,
        choices=[
            ('created', 'Created'),
            ('updated', 'Updated'),
            ('deleted', 'Deleted'),
            ('status_changed', 'Status Changed'),
            ('approved', 'Approved'),
            ('declined', 'Declined'),
            ('reassigned', 'Reassigned'),
        ]
    )
    
    previous_value = models.JSONField(null=True, blank=True)
    new_value = models.JSONField(null=True, blank=True)
    
    performed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    performed_at = models.DateTimeField(auto_now_add=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    
    class Meta:
        verbose_name = 'Audit Log'
        verbose_name_plural = 'Audit Logs'
        ordering = ['-performed_at']
        indexes = [
            models.Index(fields=['entity_type', 'entity_id']),
            models.Index(fields=['performed_by', 'performed_at']),
        ]

    def __str__(self):
        return f"{self.action.upper()} - {self.entity_type} ({self.entity_id})"


# ============================================================================
# ADO Bulk-Sync Scheduler Configuration
# ============================================================================
SYNC_INTERVAL_UNIT_CHOICES = [
    ('minutes', 'Minutes'),
    ('hours', 'Hours'),
    ('days', 'Days'),
]


class ADOSyncSchedule(models.Model):
    """
    Singleton-style configuration record that governs automatic ADO bulk-sync.
    Only one row should exist (enforced in save() and admin).
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    is_enabled = models.BooleanField(
        default=False,
        help_text="Enable or disable the automatic scheduler"
    )
    interval_value = models.PositiveIntegerField(
        default=6,
        help_text="How often to run the sync (combined with interval unit)"
    )
    interval_unit = models.CharField(
        max_length=10,
        choices=SYNC_INTERVAL_UNIT_CHOICES,
        default='hours',
        help_text="Unit for the interval value"
    )
    sync_all = models.BooleanField(
        default=False,
        help_text="If True, sync all reviews including approved/closed ones"
    )
    last_triggered_at = models.DateTimeField(null=True, blank=True, editable=False)
    next_run_at = models.DateTimeField(null=True, blank=True, editable=False)
    updated_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, editable=False,
        related_name='ado_schedule_updates'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'ADO Sync Schedule'
        verbose_name_plural = 'ADO Sync Schedules'

    def __str__(self):
        status = "Enabled" if self.is_enabled else "Disabled"
        return f"ADO Sync Schedule — every {self.interval_value} {self.interval_unit} ({status})"

    def save(self, *args, **kwargs):
        # Enforce singleton: only one schedule config row allowed
        if not self.pk and ADOSyncSchedule.objects.exists():
            raise ValidationError("Only one ADO Sync Schedule configuration is allowed.")
        super().save(*args, **kwargs)

    @classmethod
    def get_or_create_default(cls):
        obj = cls.objects.first()
        if not obj:
            obj = cls.objects.create()
        return obj

    @property
    def interval_in_seconds(self):
        multipliers = {'minutes': 60, 'hours': 3600, 'days': 86400}
        return self.interval_value * multipliers.get(self.interval_unit, 3600)


# ============================================================================
# ADO Bulk-Sync Run Log (last 30 records)
# ============================================================================
SYNC_LOG_STATUS_CHOICES = [
    ('running', 'Running'),
    ('success', 'Success'),
    ('partial', 'Partial Success'),
    ('failed', 'Failed'),
    ('skipped', 'Skipped'),
]


class ADOSyncLog(models.Model):
    """
    Immutable record for each ADO bulk-sync run (manual or scheduled).
    Automatically pruned to the latest 30 entries.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    triggered_by = models.CharField(
        max_length=50,
        default='scheduler',
        help_text="'scheduler' or the username of the admin who triggered it manually"
    )
    started_at = models.DateTimeField(default=timezone.now)
    finished_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=SYNC_LOG_STATUS_CHOICES, default='running')
    reviews_synced = models.IntegerField(default=0)
    errors = models.IntegerField(default=0)
    message = models.TextField(blank=True)

    class Meta:
        verbose_name = 'ADO Sync Log'
        verbose_name_plural = 'ADO Sync Logs'
        ordering = ['-started_at']

    def __str__(self):
        return f"[{self.status.upper()}] {self.started_at:%Y-%m-%d %H:%M:%S} by {self.triggered_by}"

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        # Prune only when the run is finalised (status leaves 'running').
        # This avoids an extra SELECT + DELETE on every intermediate save()
        # call made during a sync run (e.g. the initial status='running' write).
        if self.status != 'running':
            ids_to_keep = (
                ADOSyncLog.objects.order_by('-started_at')
                .values_list('id', flat=True)[:30]
            )
            ADOSyncLog.objects.exclude(id__in=list(ids_to_keep)).delete()

from .models_bolddesk import BoldDeskSyncSchedule, BoldDeskSyncLog


# ============================================================================
# Scan Report Model (Security scan reports for features)
# ============================================================================
SCAN_REPORT_STATUS_CHOICES = [
    ('open', 'Open'),
    ('in_review', 'In Review'),
    ('resolved', 'Resolved'),
    ('archived', 'Archived'),
]


class ScanReport(models.Model):
    """
    Groups multiple findings from a single security scan (SAST/DAST/etc.)
    linked to a Feature.

    A scan report contains many Findings. Each (feature, name) pair must be
    unique to prevent duplicate report names within a feature.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    feature = models.ForeignKey(
        Feature,
        on_delete=models.CASCADE,
        related_name='scan_reports',
    )
    name = models.CharField(max_length=255, help_text="Scan report name (unique per feature)")
    description = models.TextField(blank=True, null=True, help_text="Optional description of the scan")
    scan_date = models.DateTimeField(help_text="Date/time the scan was performed (cannot be in the future)")
    scan_report_url = models.URLField(
        max_length=2000,
        blank=True,
        null=True,
        help_text=(
            "SharePoint (or other) link to the full scan report document. "
            "Enforced as required at the form/UI level."
        ),
    )
    status = models.CharField(
        max_length=20,
        choices=SCAN_REPORT_STATUS_CHOICES,
        default='open',
    )
    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='scan_reports_created',
        help_text="Auto-populated by signal on creation",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    history = HistoricalRecords()

    class Meta:
        verbose_name = 'Scan Report'
        verbose_name_plural = 'Scan Reports'
        ordering = ['-scan_date', '-created_at']
        # Unique constraint: one report name per feature
        constraints = [
            models.UniqueConstraint(
                fields=['feature', 'name'],
                name='unique_scanreport_name_per_feature',
            ),
        ]

    def __str__(self):
        return f"{self.feature.name} - {self.name}"

    def clean(self):
        """Validate that scan_date is not in the future and name length."""
        super().clean()
        # Validate scan_date is not in the future
        if self.scan_date and self.scan_date > timezone.now():
            raise ValidationError({
                'scan_date': 'Scan date cannot be in the future.'
            })
        # Validate name length (max 255) - CharField enforces this but provide explicit message
        if self.name and len(self.name) > 255:
            raise ValidationError({
                'name': 'Scan report name must not exceed 255 characters.'
            })

    @property
    def findings_count(self):
        """Total findings attached to this report."""
        return self.findings.count()

    @property
    def feature_uuid(self):
        """Convenience property for media path resolution."""
        return str(self.feature_id)

    @property
    def scan_report_uuid(self):
        """Convenience property for media path resolution."""
        return str(self.id)


# ============================================================================
# Finding Model (Individual security issue within a ScanReport)
# ============================================================================
FINDING_SEVERITY_CHOICES = [
    ('critical', 'Critical'),
    ('high', 'High'),
    ('medium', 'Medium'),
    ('low', 'Low'),
    ('info', 'Info'),
]

FINDING_STATUS_CHOICES = [
    ('Open', 'Open'),
    ('In-Progress', 'In-Progress'),
    ('Review', 'Review'),
    ('Fixed', 'Fixed'),
    ('False positive', 'False positive'),
    ('Dev team pending', 'Dev team pending'),
    ('Risk Acceptance', 'Risk Acceptance'),
]


# Vulnerability type taxonomy — drives the searchable dropdown in the
# Finding form so users can consistently tag each finding with the
# vulnerability class that best describes it. The list is intentionally
# long (60+ entries) to cover the most common AppSec categories; "Others"
# is provided as a catch-all for anything that does not fit.
VULNERABILITY_TYPE_CHOICES = [
    ('SQL Injection', 'SQL Injection'),
    ('NoSQL Injection', 'NoSQL Injection'),
    ('LDAP Injection', 'LDAP Injection'),
    ('XPath Injection', 'XPath Injection'),
    ('Command Injection', 'Command Injection'),
    ('CRLF Injection', 'CRLF Injection'),
    ('XML Injection', 'XML Injection'),
    ('XML External Entity (XXE)', 'XML External Entity (XXE)'),
    ('Template Injection', 'Template Injection'),
    ('Expression Language Injection', 'Expression Language Injection'),
    ('Server-Side Template Injection (SSTI)', 'Server-Side Template Injection (SSTI)'),
    ('HTTP Header Injection', 'HTTP Header Injection'),
    ('Log Injection', 'Log Injection'),
    ('CSV/Formula Injection', 'CSV/Formula Injection'),
    ('Host Header Injection', 'Host Header Injection'),
    ('Cross-Site Scripting (Stored, Reflected, DOM)', 'Cross-Site Scripting (Stored, Reflected, DOM)'),
    ('Hardcoded Credentials', 'Hardcoded Credentials'),
    ('Weak Password Validation', 'Weak Password Validation'),
    ('Missing Authentication', 'Missing Authentication'),
    ('Authentication Bypass', 'Authentication Bypass'),
    ('Insecure Password Storage', 'Insecure Password Storage'),
    ('Account Enumeration', 'Account Enumeration'),
    ('Session Fixation', 'Session Fixation'),
    ('Weak Session Management', 'Weak Session Management'),
    ('Missing MFA Enforcement', 'Missing MFA Enforcement'),
    ('Missing Authorization Checks', 'Missing Authorization Checks'),
    ('Privilege Escalation', 'Privilege Escalation'),
    ('Insecure Direct Object Reference (IDOR)', 'Insecure Direct Object Reference (IDOR)'),
    ('Forced Browsing', 'Forced Browsing'),
    ('Broken Access Control (BAC)', 'Broken Access Control (BAC)'),
    ('Role Manipulation', 'Role Manipulation'),
    ('Sensitive Data Exposure', 'Sensitive Data Exposure'),
    ('Information Leakage', 'Information Leakage'),
    ('Plaintext Storage of Secrets', 'Plaintext Storage of Secrets'),
    ('Weak Cryptography', 'Weak Cryptography'),
    ('Weak Random Number Generation', 'Weak Random Number Generation'),
    ('Insecure Hashing Algorithms (MD5, SHA1)', 'Insecure Hashing Algorithms (MD5, SHA1)'),
    ('Hardcoded Encryption Keys', 'Hardcoded Encryption Keys'),
    ('Insufficient Key Management', 'Insufficient Key Management'),
    ('Missing Encryption', 'Missing Encryption'),
    ('Path Traversal', 'Path Traversal'),
    ('Directory Traversal', 'Directory Traversal'),
    ('Arbitrary File Upload', 'Arbitrary File Upload'),
    ('Unrestricted File Download', 'Unrestricted File Download'),
    ('Temporary File Vulnerabilities', 'Temporary File Vulnerabilities'),
    ('Insecure Deserialization', 'Insecure Deserialization'),
    ('Mass Assignment', 'Mass Assignment'),
    ('Excessive Data Exposure', 'Excessive Data Exposure'),
    ('Improper Rate Limiting', 'Improper Rate Limiting'),
    ('BOLA (Broken Object Level Authorization)', 'BOLA (Broken Object Level Authorization)'),
    ('BFLA (Broken Function Level Authorization)', 'BFLA (Broken Function Level Authorization)'),
    ('Detailed Error Messages', 'Detailed Error Messages'),
    ('Stack Trace Disclosure', 'Stack Trace Disclosure'),
    ('Debug Information Exposure', 'Debug Information Exposure'),
    ('Race Conditions', 'Race Conditions'),
    ('Remote Code Execution (RCE)', 'Remote Code Execution (RCE)'),
    ('Cross-Site Request Forgery (CSRF)', 'Cross-Site Request Forgery (CSRF)'),
    ('Denial of Service (DoS)', 'Denial of Service (DoS)'),
    ('Server-Side Request Forgery (SSRF)', 'Server-Side Request Forgery (SSRF)'),
    ('Open Redirect', 'Open Redirect'),
    ('DNS Rebinding Vulnerabilities', 'DNS Rebinding Vulnerabilities'),
    ('Others', 'Others'),
]


class Finding(models.Model):
    """
    Individual security issue discovered within a ScanReport.

    Rich text fields (issue_details, dev_team_justification, appsec_validation)
    support markdown/code/images. Media for each finding is stored under:
        media/findings/{feature_uuid}/{scan_report_uuid}/{finding_uuid}/
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    scan_report = models.ForeignKey(
        ScanReport,
        on_delete=models.CASCADE,
        related_name='findings',
    )
    title = models.CharField(max_length=255, help_text="Short title of the finding")
    vulnerability_type = models.CharField(
        max_length=255,
        choices=VULNERABILITY_TYPE_CHOICES,
        help_text="Type of vulnerability (required, searchable dropdown)",
        null=True,
        blank=True,
    )
    severity = models.CharField(
        max_length=20,
        choices=FINDING_SEVERITY_CHOICES,
        default='medium',
    )
    pr_link = models.URLField(blank=True, null=True, help_text="Link to the PR where the issue was found")
    fix_pr = models.URLField(blank=True, null=True, help_text="Link to the PR that fixes the issue")
    risk_acceptance_url = models.URLField(
        blank=True,
        null=True,
        help_text="Link to the approved risk acceptance record",
    )
    issue_details = models.TextField(blank=True, help_text="Rich text: description, code snippets, images")
    status = models.CharField(
        max_length=20,
        choices=FINDING_STATUS_CHOICES,
        default='Open',
    )
    assigned_to = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='findings_assigned',
        help_text="Engineer assigned to remediate the finding (null = bulk/unassigned)",
    )
    dev_team_justification = models.TextField(
        blank=True,
        help_text="Dev team explanation/justification for the finding (rich text)",
    )
    appsec_validation = models.TextField(
        blank=True,
        help_text="AppSec validation/review notes for the finding (rich text)",
    )
    # ------------------------------------------------------------------
    # JSON import metadata
    # ------------------------------------------------------------------
    # These four fields are populated when a Finding is created from the
    # automated JSON upload flow (see core.utils.finding_importer and
    # FindingBulkJsonImportView). They are intentionally separate from
    # ``issue_details``/``dev_team_justification`` so the auto-imported
    # machine-generated content is preserved in its own slots and the
    # engineer can append a human justification without overwriting the
    # original SAST scanner output.
    #
    # exploit_scenario:
    #     Rich text describing how the finding could be exploited.
    #     Free-form; rendered through the standard rich-text pipeline
    #     so the engineer can use code blocks, images, etc. on the
    #     finding detail page.
    #
    # suggestion:
    #     Rich text remediation guidance. Same rendering rules as
    #     ``exploit_scenario`` so the same toolbar is available.
    #
    # confidence:
    #     Float in [0, 1] coming straight from the SAST scanner's
    #     confidence score. 0 = "definitely not a real bug",
    #     1 = "definitely a real bug". Stored as a FloatField with
    #     two decimal places; null/blank for findings created
    #     manually (the slider defaults to 1.0 in the form).
    #
    # source_file / source_class:
    #     Provenance fields populated from the JSON upload so the
    #     engineer can jump straight to the file the scanner reported
    #     on. ``source_file`` is the path the scanner emitted (e.g.
    #     ``boldsales-core/src/.../HtmlSanitizationService.cs``),
    #     ``source_class`` is the CWE / OWASP class the scanner
    #     associated with the finding (e.g. ``CWE-79: XSS via
    #     Sanitization Bypass``). They are indexed individually so
    #     filtering by source file is fast on the detail page.
    exploit_scenario = models.TextField(
        blank=True,
        default='',
        help_text=(
            "Exploit scenario (rich text) — populated from automated "
            "JSON imports. May be edited by the engineer."
        ),
    )
    suggestion = models.TextField(
        blank=True,
        default='',
        help_text=(
            "Remediation suggestion (rich text) — populated from "
            "automated JSON imports. May be edited by the engineer."
        ),
    )
    confidence = models.FloatField(
        null=True,
        blank=True,
        help_text=(
            "Confidence score (0-1) reported by the SAST scanner. "
            "Null when the finding is created manually."
        ),
    )
    source_file = models.CharField(
        max_length=1024,
        blank=True,
        default='',
        help_text=(
            "Source file path as reported by the scanner, e.g. "
            "'src/.../HtmlSanitizationService.cs'. Empty when the "
            "finding is created manually."
        ),
    )
    source_class = models.CharField(
        max_length=512,
        blank=True,
        default='',
        help_text=(
            "Vulnerability class reported by the scanner, e.g. "
            "'CWE-79: XSS via Sanitization Bypass'."
        ),
    )
    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='findings_created',
        help_text="Auto-populated by signal on creation",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    history = HistoricalRecords()

    class Meta:
        verbose_name = 'Finding'
        verbose_name_plural = 'Findings'
        ordering = ['-created_at']
        # DB indexes for filtering performance (Task 5 will add more as needed)
        indexes = [
            models.Index(fields=['scan_report', 'status'], name='finding_report_status_idx'),
            models.Index(fields=['severity'], name='finding_severity_idx'),
            models.Index(fields=['assigned_to'], name='finding_assigned_to_idx'),
            models.Index(fields=['created_at'], name='finding_created_at_idx'),
            # New indexes for JSON-imported fields — used by the
            # finding detail page to filter by source file and by the
            # reports layer to bucket by vulnerability class.
            models.Index(fields=['source_file'], name='finding_source_file_idx'),
            models.Index(fields=['source_class'], name='finding_source_class_idx'),
        ]

    def __str__(self):
        return f"{self.title} ({self.get_severity_display()})"

    def clean(self):
        """Validate title length and URL fields when provided."""
        super().clean()
        # Validate title length
        if self.title and len(self.title) > 255:
            raise ValidationError({
                'title': 'Finding title must not exceed 255 characters.'
            })

        # Validate vulnerability_type is set and is one of the allowed choices.
        # The CharField choices= validation only runs on full_clean() when
        # this attribute is not blank, so we explicitly enforce a non-empty
        # value here to keep "always required" behaviour consistent across
        # admin, REST, and web UI paths.
        vuln_type = (self.vulnerability_type or '').strip()
        if not vuln_type:
            raise ValidationError({
                'vulnerability_type': 'Vulnerability type is required. Please pick a value from the list.'
            })
        valid_codes = {code for code, _ in VULNERABILITY_TYPE_CHOICES}
        if vuln_type not in valid_codes:
            raise ValidationError({
                'vulnerability_type': f"'{vuln_type}' is not a recognised vulnerability type."
            })

        # Validate PR Link URL format if provided
        if self.pr_link:
            try:
                URLValidator()(self.pr_link)
            except ValidationError:
                raise ValidationError({
                    'pr_link': f"'{self.pr_link}' is not a valid URL."
                })

        # Validate Fix PR Link URL format if provided
        if self.fix_pr:
            try:
                URLValidator()(self.fix_pr)
            except ValidationError:
                raise ValidationError({
                    'fix_pr': f"'{self.fix_pr}' is not a valid URL."
                })

        if self.risk_acceptance_url:
            try:
                URLValidator()(self.risk_acceptance_url)
            except ValidationError:
                raise ValidationError({
                    'risk_acceptance_url': (
                        f"'{self.risk_acceptance_url}' is not a valid URL."
                    )
                })
        if self.status == 'Risk Acceptance' and not self.risk_acceptance_url:
            raise ValidationError({
                'risk_acceptance_url': (
                    'A risk acceptance URL is required for this status.'
                )
            })

        # Validate the confidence score is within the closed interval
        # [0.0, 1.0]. Empty / None is allowed (the field is optional —
        # manually-created findings will leave it blank). We reject
        # values outside the range with a clear, field-scoped error so
        # the form layer can render the error inline.
        if self.confidence is not None:
            try:
                confidence_value = float(self.confidence)
            except (TypeError, ValueError):
                raise ValidationError({
                    'confidence': f"'{self.confidence}' is not a valid number."
                })
            if confidence_value < 0.0 or confidence_value > 1.0:
                raise ValidationError({
                    'confidence': (
                        f"Confidence must be between 0 and 1 (got "
                        f"{confidence_value})."
                    )
                })
            # Persist the canonicalised float so the DB always stores
            # ``0.95`` rather than ``"0.95"`` (which is what JSON
            # imports arrive as).
            self.confidence = confidence_value

    @property
    def feature_uuid(self):
        """Convenience property for media path resolution."""
        return str(self.scan_report.feature_id) if self.scan_report_id else None

    @property
    def scan_report_uuid(self):
        """Convenience property for media path resolution."""
        return str(self.scan_report_id) if self.scan_report_id else None

    @property
    def finding_uuid(self):
        """Convenience property for media path resolution."""
        return str(self.id)


class DefectDojoFindingImport(models.Model):
    """Local idempotency and audit record for a DefectDojo import."""
    STATUS_CHOICES = [
        ('imported', 'Imported'),
        ('failed', 'Failed'),
    ]

    finding = models.OneToOneField(
        Finding, on_delete=models.CASCADE, related_name='defectdojo_import'
    )
    defectdojo_id = models.PositiveIntegerField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='failed')
    last_error = models.TextField(blank=True, default='')
    payload = models.JSONField(default=dict, blank=True)
    attempts = models.PositiveIntegerField(default=0)
    imported_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'DefectDojo finding import'
        verbose_name_plural = 'DefectDojo finding imports'

    def __str__(self):
        return f'{self.finding.title} ({self.status})'



# ============================================================================
# FindingComment Model (Discussion thread on individual Findings)
# ============================================================================
class FindingComment(models.Model):
    """
    User comments attached to a Finding.

    Each comment is stamped with the author (auto-populated by view) and a
    server-side timestamp, providing an audit-quality discussion thread for
    collaboration between Dev, AppSec, and Network teams.

    Comments support plain text only (no rich text/markdown) so the thread
    remains focused on conversation rather than documentation.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    finding = models.ForeignKey(
        Finding,
        on_delete=models.CASCADE,
        related_name='comments',
        help_text='Finding this comment belongs to',
    )
    author = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='finding_comments',
        help_text='User who posted the comment',
    )
    body = models.TextField(
        help_text='Comment text (plain text, supports newlines)',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    history = HistoricalRecords()

    class Meta:
        verbose_name = 'Finding Comment'
        verbose_name_plural = 'Finding Comments'
        ordering = ['created_at']
        indexes = [
            models.Index(fields=['finding', 'created_at'], name='finding_comment_finding_idx'),
            models.Index(fields=['author'], name='finding_comment_author_idx'),
        ]

    def __str__(self):
        author_name = (
            self.author.get_full_name() or self.author.username
        ) if self.author else 'System'
        snippet = (self.body[:50] + '...') if len(self.body) > 50 else self.body
        return f"Comment by {author_name}: {snippet}"

    def clean(self):
        """Validate the body has meaningful content."""
        super().clean()
        body = (self.body or '').strip()
        if not body:
            raise ValidationError({'body': 'Comment body cannot be empty.'})
        if len(body) > 5000:
            raise ValidationError({'body': 'Comment must not exceed 5000 characters.'})

    @property
    def author_display(self):
        """Return a human-friendly display name for the author."""
        if not self.author:
            return 'System'
        full_name = self.author.get_full_name()
        return full_name if full_name else self.author.username

    def can_be_deleted_by(self, user):
        """
        Decide whether ``user`` is allowed to delete this comment.

        Authorization rule:
          * Only the comment's author can delete their own comment.
            No admin/staff override is applied here so that the Delete
            button is only ever visible to the user who posted the
            comment — matching the product requirement that users must
            not be able to remove other users' comments from the thread.

        All other users (including admins) are denied. The view layer
        and the template both call this method so the policy lives in
        one place.

        Designed to be safe to call with ``None`` (anonymous) and with
        user-like objects (e.g. ``SimpleLazyObject``) so the template
        doesn't need extra guards.
        """
        if not user or not getattr(user, 'is_authenticated', False):
            return False
        # Strict author-only check: no admin/staff override, no Django
        # object-level permission fallback. A user can only ever delete
        # a comment they themselves authored.
        return bool(self.author_id) and self.author_id == user.id
