"""
Web views for SSDLC Portal UI
"""

import csv
from collections import defaultdict
from typing import Any, Dict
from django import forms as django_forms
from django.shortcuts import render, get_object_or_404, redirect
from django.views.generic import ListView, DetailView, CreateView, UpdateView, DeleteView, View, TemplateView
from django.views.decorators.http import require_http_methods
from django.core.paginator import Paginator
from django.contrib.auth.models import User
from django.contrib.auth.decorators import login_required, permission_required
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.contrib.auth.views import LoginView, LogoutView
from django.contrib.auth.forms import AuthenticationForm
from django.db.models import Q, Count, Sum, Prefetch
from django.db import transaction
from django.urls import reverse, reverse_lazy
from django.http import JsonResponse, HttpResponseForbidden, HttpResponse
from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.contrib import messages
import datetime
from django.utils import timezone
from core.models import (
    Project, Release, Feature, Review, FindingReport, Team, Document, UserProfile,
    SDLCPhase, ScanReport, Finding, FindingComment, ProjectAlias,
    DefectDojoFindingImport,
    VULNERABILITY_TYPE_CHOICES,
)
from core.services.defectdojo import import_finding
from core.forms import (
    ProjectForm, FeatureForm, ReviewForm, ReviewStatusForm,
    DocumentForm, FindingReportForm, ReleaseForm, FilterForm,
    ScanReportForm, FindingForm, FindingCommentForm,
    ProjectAliasForm
)

from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404
from django.utils.text import get_valid_filename
from django.utils.http import url_has_allowed_host_and_scheme
from django.contrib.auth.decorators import login_required
from datetime import timedelta

from .models import REVIEW_STATUS_CHOICES, Document  # adjust import if needed
from .utils.ado_client import get_ado_client
from .utils.media_handler import (
    create_finding_media_folder,
    list_finding_images,
)
import logging
from django.conf import settings

logger = logging.getLogger(__name__)

# ============================================================================
# Azure DevOps Dynamic Data View
# ============================================================================

@login_required
def get_review_ado_data(request, review_id=None):
    """
    Fetch dynamic data from ADO for a review (or for a new review via URL param)
    """
    ado_url = request.GET.get('ado_url')
    logger.debug(f"[ADO Sync] review_id={review_id} ado_url={ado_url}")

    # Ensure review object is always available when review_id is passed.
    # This fixes an unbound local variable crash when the endpoint is called with both
    # review_id and ado_url (common in production sync flows).
    review = None
    if review_id:
        try:
            review = Review.objects.get(id=review_id)
        except Review.DoesNotExist:
            review = None

    if not ado_url and review:
        ado_url = review.ado_url
    
    if not ado_url:
        return JsonResponse({"ok": False, "message": "No ADO URL provided"}, status=400)

    client = get_ado_client()
    work_item_id = client.extract_work_item_id(ado_url)
    if not work_item_id:
        return JsonResponse({"ok": False, "message": "Invalid ADO URL"}, status=400)

    try:
        # Requesting "all" to get links or worklog if possible. 
        # A standard task usually has 'Microsoft.VSTS.Scheduling.CompletedWork' or similar
        work_item = client.get_work_item(work_item_id, expand='all')
        fields = work_item.get('fields', {})
        
        # Mapping based on ADO state to SSDLC status
        # Explicit mapping for known states to ensure 100% match
        state_mapping = {
            'open': 'open',
            'to do': 'open',
            'new': 'open',
            'active': 'started',
            'doing': 'started',
            'in progress': 'started',
            'in_progress': 'started',
            'in review': 'review',
            'review': 'review',
            'resolved': 'approved',
            'done': 'approved',
            'approved': 'approved',
            'validated': 'approved',
            'removed': 'declined',
            'closed': 'closed',
            'blocked': 'declined'
        }

        ado_state = fields.get("System.State")
        mapped_status = None
        search_state = ""

        if ado_state:
            search_state = ado_state.strip().lower()
            
            # Use explicit map for 100% reliability
            mapped_status = state_mapping.get(search_state)

            # Heuristics if explicit match fails
            if not mapped_status:
                logger.warning(f"Using heuristic for unmapped ADO state: '{ado_state}'")
                if 'review' in search_state:
                    mapped_status = 'review'
                elif 'approved' in search_state or 'validated' in search_state or 'done' in search_state:
                    mapped_status = 'approved'
                elif 'progress' in search_state:
                    mapped_status = 'started'
                else:
                    # Default for unknown states
                    mapped_status = 'open'

        # Force map "open" to "open" for explicit certainty
        if 'open' in search_state:
            mapped_status = 'open'

        # If still unmapped, log and fallback behavior
        if not mapped_status:
            logger.warning(f"Unmapped ADO state '{ado_state}' for work item {work_item_id}. Falling back to existing review value.")
            # Keep existing DB status (no override) to avoid incorrect mapping
            try:
                if review_id:
                    existing = Review.objects.filter(id=review_id).values_list('status', flat=True).first()
                    mapped_status = existing
            except Exception:
                mapped_status = None

        # Fetch comments from updates
        
        # Fetch comments from updates
        updates = client.get_work_item_updates(work_item_id)
        latest_comments = []
        for update in reversed(updates.get('value', [])):
            comment = update.get('fields', {}).get('System.History', {}).get('newValue')
            if comment:
                latest_comments.append(comment)
            if len(latest_comments) >= 5: # Limit to 5 latest
                break

        # Try to find matching user for assigned_to
        # Special logic: if ADO task state is 'Review' and ADO is linked, use Reporter instead of Assignee
        assigned_to_email = None
        reporter_email = fields.get("Custom.Reporter", {}).get("uniqueName")  # Use Custom.Reporter field
        assignee_email = fields.get("System.AssignedTo", {}).get("uniqueName")
        
        # Determine which email to use based on ADO task status
        use_reporter = False
        if mapped_status == 'review':
            # When ADO task is in 'review' state, use Reporter (from Custom.Reporter field)
            assigned_to_email = reporter_email
            use_reporter = True
            logger.info(f"ADO task {work_item_id} is in 'Review' state. Using Reporter (Custom.Reporter): {reporter_email}")
        else:
            # For all other states, use Assignee
            assigned_to_email = assignee_email
            logger.info(f"ADO task {work_item_id} is in '{ado_state}' state. Using Assignee: {assignee_email}")
        
        assigned_to_id = None
        user_found = False
        if assigned_to_email:
            # Try to find user by EMAIL ONLY (not username) - ADO email must match SSDLC user email
            user = User.objects.filter(email__iexact=assigned_to_email).first()
            
            if user:
                assigned_to_id = user.id  # Keep as integer (not string) to avoid FK type mismatch
                user_found = True
                logger.info(f"[OK] Found user {user.username} (ID: {user.id}, email: {user.email}) for ADO email: {assigned_to_email}")
            else:
                assigned_to_id = None
                logger.warning(f"[WARN] User not found for ADO email: {assigned_to_email}. Assignment will not be synced.")
                # List available users for debugging
                all_users = User.objects.filter(is_active=True).values_list('username', 'email')
                logger.warning(f"[WARN] Available users in DB (first 10): {list(all_users)[:10]}")

        # Use the stored display name from the local review record for consistency
        display_name = None
        if review and review.assigned_to:
            display_name = review.assigned_to.get_full_name() or review.assigned_to.username
        
        # Fallback to ADO display name only if local assignment is not found
        if not display_name:
            if use_reporter:
                display_name = fields.get("System.CreatedBy", {}).get("displayName")
            else:
                display_name = fields.get("System.AssignedTo", {}).get("displayName")
        
        # Get total work time spent.
        # Use "Custom.TimeTrackingInHours" as per work item data
        def _parse_hours(val):
            try:
                return float(val or 0)
            except (ValueError, TypeError):
                return 0.0

        total_time_spent = _parse_hours(fields.get("Custom.TimeTrackingInHours", 0.0))

        # Add total work time from direct child tasks (hierarchy links)
        # to ensure the parent task total reflects all work logged under it.
        child_time = 0.0
        for rel in (work_item.get("relations") or []):
            # ADO uses System.LinkTypes.Hierarchy-Forward for parent->child links.
            if rel.get("rel", "").strip().lower() == "system.linktypes.hierarchy-forward":
                child_id = client.extract_work_item_id(rel.get("url", ""))
                if not child_id:
                    continue
                try:
                    child_item = client.get_work_item(child_id, expand='all')
                    child_fields = child_item.get('fields', {})
                    child_time += _parse_hours(child_fields.get("Custom.TimeTrackingInHours", 0.0))
                except Exception:
                    # Ignore failures on child fetches; keep parent time at minimum.
                    continue

        total_time_spent += child_time

        ado_data = {
            "status": mapped_status,
            "status_name": ado_state,
            "display_assignee": display_name,
            # Send as string for JS <select> value matching; DB update uses the integer directly
            "assigned_to_id": str(assigned_to_id) if assigned_to_id is not None else None,
            "reporter": fields.get("Custom.Reporter", {}).get("displayName"),  # Use Custom.Reporter
            "priority": fields.get("Microsoft.VSTS.Common.Priority"),
            "description": fields.get("System.Description", ""),
            "comments": "\n---\n".join(latest_comments),
            "total_time_spent": total_time_spent
        }
        
        # Update local database if review already exists
        if review_id:
            review_update_data = {}
            if mapped_status:
                review_update_data['status'] = mapped_status

                # Track approval/closure metadata when syncing from ADO
                if mapped_status in ['approved', 'closed']:
                    review_update_data['approved_at'] = timezone.now()
                    review_update_data['approved_by_id'] = request.user.id
                elif review and review.status in ['approved', 'closed'] and mapped_status not in ['approved', 'closed']:
                    # Clear approval metadata if ADO moved it out of approved/closed
                    review_update_data['approved_at'] = None
                    review_update_data['approved_by_id'] = None
            
            # Update time if valid
            if total_time_spent is not None:
                review_update_data['total_time_spent'] = total_time_spent
            
            # Only update assignee if we matched a user from our portal
            if assigned_to_id:
                review_update_data['assigned_to_id'] = assigned_to_id
                review_update_data['assigned_by_id'] = request.user.id  # Track who triggered the sync
                review_update_data['assigned_by_at'] = timezone.now()   # Track when it was synced
                assignment_source = "Reporter (System.CreatedBy)" if use_reporter else "Assignee (System.AssignedTo)"
                logger.info(f"[OK] Review {review_id} will be assigned to user ID {assigned_to_id} from ADO {assignment_source}")
            else:
                logger.warning(f"[WARN] Review {review_id} assignment NOT updated - no valid assigned_to_id")
                
            if review_update_data:
                # Force save to DB directly
                rows_updated = Review.objects.filter(id=review_id).update(**review_update_data)
                
                # Log the update
                assignment_note = f" | Assignment from: {'Reporter' if use_reporter else 'Assignee'}" if 'assigned_to_id' in review_update_data else ""
                logger.info(f"[OK] SYNC COMPLETE: Review {review_id} updated ({rows_updated} rows). Fields: {list(review_update_data.keys())}{assignment_note}")
                
                if rows_updated == 0:
                    logger.warning(
                        f"[WARN] Review {review_id} not found in DB during update — "
                        "review may not be fully saved yet (race condition on new review creation)."
                    )
                elif 'assigned_to_id' in review_update_data:
                    # Verify the assignment was saved (safe — only runs when update succeeded)
                    updated_review = Review.objects.filter(id=review_id).first()
                    if updated_review and updated_review.assigned_to_id == assigned_to_id:
                        logger.info(f"[OK] VERIFIED: Review {review_id} assigned_to is now {updated_review.assigned_to.username if updated_review.assigned_to else 'None'}")
                    elif updated_review:
                        logger.warning(f"[WARN] VERIFICATION MISMATCH: Review {review_id} assigned_to_id is {updated_review.assigned_to_id}, expected {assigned_to_id}")
        
        return JsonResponse({"ok": True, "ado": ado_data})
    except Exception as e:
        import requests as _requests
        # Distinguish ADO HTTP errors from unexpected server errors
        if isinstance(e, _requests.HTTPError):
            status_code = e.response.status_code if e.response is not None else 502
            logger.error(
                f"[ERROR] ADO HTTP error for review {review_id}, url={ado_url}: "
                f"{status_code} — {e}"
            )
            # Return a 200 OK with ok=False so the browser doesn't treat it as a
            # hard server error; the JS error handler shows the message to the user.
            return JsonResponse(
                {"ok": False, "message": f"ADO returned HTTP {status_code}: {e}"},
                status=200
            )
        logger.exception(f"[ERROR] Unexpected error in get_review_ado_data for review {review_id}, url={ado_url}")
        return JsonResponse({"ok": False, "message": str(e)}, status=200)


# ============================================================================
# Authentication Views
# ============================================================================

class CustomLoginView(LoginView):
    """Custom login view"""
    template_name = 'auth/login.html'
    form_class = AuthenticationForm
    success_url = reverse_lazy('web:home')
    
    def get_success_url(self):
        next_url = self.request.GET.get('next')
        if next_url:
            return next_url
        return self.success_url


class CustomLogoutView(LogoutView):
    """Custom logout view"""
    next_page = reverse_lazy('web:login')


# Home / Dashboard Views
@login_required
def home(request):
    """Dashboard showing overview statistics and quick actions"""
    context = {
        'projects_count': Project.objects.filter(is_active=True).count(),
        'features_count': Feature.objects.filter(is_active=True).count(),
        'reviews_count': Review.objects.filter(status__in=['pending', 'review']).count(),
        'teams_count': Team.objects.count(),
    }

    current_user = UserProfile.objects.get(user=request.user)

    
    # Recent projects
    context['recent_projects'] = Project.objects.filter(
        is_active=True
    ).annotate(
        total_features=Count('features'),
        active_features=Count('features', filter=~Q(features__status__in=['approved', 'released', 'on hold'])),
        closed_features=Count('features', filter=Q(features__status__in=['approved', 'released']))
    ).order_by('-created_at')

    # Recently modified reviews
    context['recent_modified_reviews'] = Review.objects.select_related(
        'feature__project', 'team', 'sdlc_phase', 'assigned_to'
    ).order_by('-updated_at')[:20]

    # Recent reviews
    context['Review_tasks_count'] = Review.objects.filter(status__in=['pending', 'review'], assigned_to=request.user).count()
    context['Review_tasks'] = Review.objects.select_related(
        'feature__project', 'team', 'sdlc_phase'
    ).filter(status__in=['pending', 'review'], assigned_to=request.user).order_by('-created_at')[:20]

    context['Assigned_tasks_count'] = Review.objects.filter(status__in=['open', 'started', 'in_progress'], assigned_to=request.user).count()
    context['Assigned_tasks'] = Review.objects.select_related(
        'feature__project', 'team', 'sdlc_phase'
    ).filter(status__in=['open', 'started', 'in_progress'], assigned_to=request.user).order_by('-created_at')[:20]

    context['Completed_tasks_count'] = Review.objects.filter(status__in=['approved', 'closed'], assigned_to=request.user).count()
    context['Completed_tasks'] = Review.objects.select_related(
        'feature__project', 'team', 'sdlc_phase'
    ).filter(status__in=['approved', 'closed'], assigned_to=request.user).order_by('-created_at')[:20]

    context['Declined_tasks_count'] = Review.objects.filter(status='declined', assigned_to=request.user).count()
    context['Declined_tasks'] = Review.objects.select_related(
        'feature__project', 'team', 'sdlc_phase'
    ).filter(status='declined', assigned_to=request.user).order_by('-created_at')[:20]

    # Not Started Features: Features that have unassigned reviews
    not_started_qs = Feature.objects.filter(
        reviews__assigned_to__isnull=True,
        reviews__status='open'
    ).exclude(
        status='on hold'
    ).distinct().select_related('project', 'release').order_by(
        '-is_noc_feature',      # NOC first
        'planned_release_date',  # Earliest planned first
        'created_at'           # Oldest created first if others equal
    )

    # Attach pending teams for UI display
    not_started_list = []
    for feature in not_started_qs[:20]:
        # Get teams that have an unassigned "open" review
        # The user wants to show teams where the *first* review (matching criteria) is not assigned
        pending_teams = Team.objects.filter(
            reviews__feature=feature,
            reviews__assigned_to__isnull=True,
            reviews__status='open'
        ).values_list('name', flat=True).distinct()
        
        feature.pending_requirement_teams = list(pending_teams)
        not_started_list.append(feature)

    context['Not_Started_Features_count'] = not_started_qs.count()
    context['Not_Started_Features'] = not_started_list

    # Potential Closures
    # Features that have Testing or Deployment reviews in 'approved' or 'closed' state
    # AND the feature itself is not yet 'approved' or 'released'
    potential_closures_qs = Feature.objects.filter(
        reviews__sdlc_phase__name__in=['Testing phase', 'Deployment phase'],
        reviews__status__in=['approved', 'closed']
    ).exclude(
        status__in=['approved', 'released']
    ).distinct()
    
    context['Potential_Closures_count'] = potential_closures_qs.count()
    context['Potential_Closures'] = potential_closures_qs.prefetch_related(
        Prefetch(
            'reviews',
            queryset=Review.objects.filter(
                sdlc_phase__name__in=['Testing phase', 'Deployment phase'],
                status__in=['approved', 'closed']
            ).select_related('team', 'sdlc_phase'),
            to_attr='closure_reviews'
        )
    ).order_by('-updated_at')[:20]

    # Process to unique teams for the UI
    for feature in context['Potential_Closures']:
        feature.completed_teams = list(set(r.team.name for r in feature.closure_reviews))

    # SDLC phases for overview
    context['sdlc_phases'] = SDLCPhase.objects.all().order_by('order_index')

    context['Teams'] = Team.objects.all()
    
    today = timezone.localdate()
    ### Due date crossed feature
    context['Today_Due_Count'] = Feature.objects.filter(
        planned_release_date__date=today).count()
    
    

    context['Total_Features'] = Feature.objects.all().count()
    context['Completed_Features'] = Feature.objects.filter(
        status__in=['approved', 'released']).count()
    
    # New Metrics
    context['NOC_Pending_Count'] = Feature.objects.filter(
        is_noc_feature=True,
        is_released=True
    ).exclude(status__in=['approved', 'released', 'on hold', 'backlog']).count()
    
    context['Other_Pending_Count'] = Feature.objects.filter(
        is_noc_feature=False
    ).exclude(status__in=['approved', 'released', 'on hold', 'backlog']).count()
    
    context['VAPT_Pending_Count'] = Feature.objects.filter(status='vapt_pending').count()

    context['Release_Priority_Count'] = Feature.objects.filter(
        is_noc_feature=True,
        is_released=False
    ).exclude(status__in=['approved', 'released', 'on hold', 'backlog']).count()

    context['Pending_tickets'] = Feature.objects.exclude(
        status__in=['approved', 'released', 'on hold', 'backlog']).count()
    context['OnHold_Features_Count'] = Feature.objects.filter(
        status='on hold').count()
    context['Backlog_Features_Count'] = Feature.objects.filter(
        status='backlog').count()
    ### Due date crossed feature
    context['Today_Due'] = Feature.objects.filter(
        planned_release_date__lt=datetime.date.today(),).all()

    ### Already overdue features
    

    context['Overdue_Features_Count'] = Feature.objects.filter(
        status__in=['draft', 'in_progress', 'in_review'],
        planned_release_date__lt=today
    ).count()



    return render(request, 'home.html', context)


# Project Views

class ProjectListView(LoginRequiredMixin, PermissionRequiredMixin, ListView):
    """List all projects with filtering and pagination"""
    model = Project
    template_name = 'projects/project_list.html'
    context_object_name = 'projects'
    paginate_by = 20
    permission_required = 'core.view_project'
    raise_exception = True 
    
    
    def get_queryset(self):
        queryset = Project.objects.all()
        
        # Search by name or description
        search = self.request.GET.get('search', '')
        if search:
            queryset = queryset.filter(
                Q(name__icontains=search) |
                Q(description__icontains=search)
            )
        
        # Filter by product type
        product_type = self.request.GET.get('product_type', '')
        if product_type:
            queryset = queryset.filter(product_type=product_type)
        
        # Filter by status
        is_active = self.request.GET.get('is_active', '')
        if is_active == 'true':
            queryset = queryset.filter(is_active=True)
        elif is_active == 'false':
            queryset = queryset.filter(is_active=False)
        
        # Annotate with feature and review counts
        queryset = queryset.annotate(
            feature_count=Count('features'),
            review_count=Count('features__reviews')
        )
        
        # Sort
        sort_by = self.request.GET.get('sort', '-created_at')
        queryset = queryset.order_by(sort_by)
        
        return queryset
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['search'] = self.request.GET.get('search', '')
        context['product_type'] = self.request.GET.get('product_type', '')
        context['is_active'] = self.request.GET.get('is_active', '')
        context['sort'] = self.request.GET.get('sort', '-created_at')
        context['product_types'] = Project._meta.get_field('product_type').choices
        return context


class ProjectDetailView(LoginRequiredMixin, PermissionRequiredMixin, DetailView):
    """Show project details with associated features and reviews"""
    model = Project
    template_name = 'projects/project_detail.html'
    context_object_name = 'project'
    permission_required = 'core.view_project'
    raise_exception = True

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        project = self.get_object()

        context['features'] = project.features.all().annotate(
            review_count=Count('reviews')
        )
        context['reviews'] = Review.objects.filter(
            feature__project=project
        ).select_related('feature', 'team', 'sdlc_phase').order_by('-created_at')

        # ------------------------------------------------------------------
        # BoldDesk-style project aliases. Surfaced on the project detail
        # page so the admin / project owner can add or remove the
        # external product/platform names that should resolve to this
        # project during a BoldDesk sync. The list is ordered by value
        # (case-insensitive) for stable display.
        # ------------------------------------------------------------------
        context['aliases'] = project.aliases.all().order_by('value')
        # An empty alias form is provided so the template can render the
        # "add alias" input without a separate GET round-trip.
        context['alias_form'] = ProjectAliasForm(
            initial={'project': project}
        )

        return context


class ProjectAliasCreateView(LoginRequiredMixin, PermissionRequiredMixin, View):
    """
    Create a new ``ProjectAlias`` for a specific Project.

    Implemented as a plain ``View`` (not a ``CreateView``) because the
    project is supplied via the URL, not via the form, and we want to
    keep the form partial-friendly: a single two-field widget on the
    project detail page that POSTs back to the same URL.
    """
    permission_required = 'core.change_project'
    raise_exception = True

    def post(self, request, pk):
        project = get_object_or_404(Project, pk=pk)
        form = ProjectAliasForm(request.POST)
        if form.is_valid():
            alias = form.save(commit=False)
            alias.project = project
            if request.user.is_authenticated:
                alias.created_by = request.user
            alias.save()
            messages.success(
                request,
                f"Alias '{alias.value}' added. BoldDesk sync will now map "
                f"this name to '{project.name}'.",
            )
        else:
            # Bubble the first non-field error to the messages framework
            # so the form re-renders inline with a clear explanation.
            for field, errors in form.errors.items():
                for err in errors:
                    messages.error(request, f"{field}: {err}" if field != '__all__' else err)
        return redirect('web:project-detail', pk=project.pk)


class ProjectAliasDeleteView(LoginRequiredMixin, PermissionRequiredMixin, View):
    """
    Delete a ``ProjectAlias`` row. Accepts POST only — GET would be
    CSRF-prone and is not part of the documented workflow.

    The project ID is in the URL so the view can scope the redirect
    back to the project detail page after the deletion.
    """
    permission_required = 'core.change_project'
    raise_exception = True

    def post(self, request, pk, alias_id):
        project = get_object_or_404(Project, pk=pk)
        alias = get_object_or_404(ProjectAlias, pk=alias_id, project=project)
        value = alias.value
        alias.delete()
        messages.success(
            request,
            f"Alias '{value}' removed. The sync will no longer map it to "
            f"'{project.name}'.",
        )
        return redirect('web:project-detail', pk=project.pk)


class ProjectCreateView(LoginRequiredMixin, PermissionRequiredMixin, CreateView):
    """Create new project"""
    model = Project
    form_class = ProjectForm
    template_name = 'projects/project_form.html'
    success_url = reverse_lazy('web:project-list')
    permission_required = 'core.add_project'
    raise_exception = True 
    
    def form_valid(self, form):
        messages.success(self.request, f'Project "{form.instance.name}" created successfully.')
        return super().form_valid(form)


class ProjectUpdateView(LoginRequiredMixin, PermissionRequiredMixin, UpdateView):
    """Update existing project"""
    model = Project
    form_class = ProjectForm
    template_name = 'projects/project_form.html'
    success_url = reverse_lazy('web:project-list')
    permission_required = 'core.change_project'
    raise_exception = True 
    
    def form_valid(self, form):
        messages.success(self.request, f'Project "{form.instance.name}" updated successfully.')
        return super().form_valid(form)


class ProjectDeleteView(LoginRequiredMixin, PermissionRequiredMixin, DeleteView):
    """Delete project"""
    model = Project
    template_name = 'projects/project_confirm_delete.html'
    success_url = reverse_lazy('web:project-list')
    permission_required = 'core.delete_project'
    raise_exception = True 
    
    def delete(self, request, *args, **kwargs):
        project = self.get_object()
        messages.success(request, f'Project "{project.name}" deleted successfully.')
        return super().delete(request, *args, **kwargs)


# Feature Views

class FeatureListView(LoginRequiredMixin, PermissionRequiredMixin, ListView):
    """List all features with filtering"""
    model = Feature
    template_name = 'features/feature_list.html'
    context_object_name = 'features'
    permission_required = 'core.view_feature'
    raise_exception = True 
    
    paginate_by = 20
    
    def get_queryset(self):
        queryset = Feature.objects.select_related('project').all()
        
        # Search
        search = self.request.GET.get('search', '')
        if search:
            queryset = queryset.filter(
                Q(name__icontains=search) |
                Q(description__icontains=search) |
                Q(urls__icontains=search)  # if urls is a text field; adjust if it's JSON or something else
            )

        today = timezone.localdate()
        end_date = today + timedelta(days=7)


        
        # Filter by type
        f_type = self.request.GET.get('type', '')
        if f_type:
            if f_type == "completed":
                queryset = queryset.filter(status__in=['approved', 'released'])
            elif f_type == "noc_pending":
                queryset = queryset.filter(is_noc_feature=True, is_released=True).exclude(status__in=['approved', 'released', 'on hold', 'backlog'])
            elif f_type == "other_pending":
                queryset = queryset.filter(is_noc_feature=False).exclude(status__in=['approved', 'released', 'on hold', 'backlog'])
            elif f_type == "release_priority":
                queryset = queryset.filter(is_noc_feature=True, is_released=False).exclude(status__in=['approved', 'released', 'on hold', 'backlog'])
            elif f_type == "pending":
                queryset = queryset.filter(status__in=['draft', 'in_progress', 'in_review'])
            elif f_type == "slow":
                queryset = queryset.filter(
                    status__in=['draft', 'in_progress', 'in_review'],
                    planned_release_date__range=(today, end_date),
                )
            elif f_type == "overdue":
                queryset = queryset.filter(
                    status__in=['draft', 'in_progress', 'in_review'],
                    planned_release_date__lt=today
                )
            elif f_type == "not_started":
                queryset = queryset.filter(
                    reviews__assigned_to__isnull=True,
                    reviews__status='open'
                ).exclude(status='on hold').distinct()
            elif f_type == "potential_closures":
                queryset = queryset.filter(
                    reviews__sdlc_phase__name__in=['Testing phase', 'Deployment phase'],
                    reviews__status__in=['approved', 'closed']
                ).exclude(status__in=['approved', 'released']).distinct()

        # Filter by project
        project_id = self.request.GET.get('project', '')
        if project_id:
            queryset = queryset.filter(project_id=project_id)
        
        # Filter by team
        team_id = self.request.GET.get('team', '')
        if team_id and team_id != 'all':
            # Same definition as the release planner: review is for the team
            # or assigned to a member of the team.
            queryset = queryset.filter(
                Q(reviews__team__id=team_id) |
                Q(reviews__assigned_to__profile__team_id=team_id)
            ).distinct()

        # Filter by status
        status = self.request.GET.get('status', '')
        if status:
            # Handle comma-separated statuses for multi-select redirects (e.g. approved,released)
            status_list = [s.strip() for s in status.split(',') if s.strip()]
            if len(status_list) > 1:
                queryset = queryset.filter(status__in=status_list)
            else:
                queryset = queryset.filter(status=status)
        
        # Filter by severity
        severity = self.request.GET.get('severity', '')
        if severity:
            queryset = queryset.filter(severity=severity)
        
        # Filter by complexity
        complexity = self.request.GET.get('complexity', '')
        if complexity:
            queryset = queryset.filter(complexity=complexity)

        # Filter by status_exclude
        status_exclude = self.request.GET.get('status_exclude', '')
        if status_exclude:
            exclude_list = [s.strip() for s in status_exclude.split(',') if s.strip()]
            if exclude_list:
                queryset = queryset.exclude(status__in=exclude_list)

        # Filter by release version
        release_id = self.request.GET.get('release', '')
        if release_id:
            queryset = queryset.filter(release_id=release_id)
        
        # Filter by active
        is_active = self.request.GET.get('is_active', '')
        if is_active == 'true':
            queryset = queryset.filter(is_active=True)
        elif is_active == 'false':
            queryset = queryset.filter(is_active=False)

        # Filter by released
        is_released = self.request.GET.get('is_released', '')
        if is_released == 'true':
            queryset = queryset.filter(is_released=True)
        elif is_released == 'false':
            queryset = queryset.filter(is_released=False)

        # Filter by NOC feature
        is_noc_feature = self.request.GET.get('is_noc_feature', '')
        if is_noc_feature == 'true':
            queryset = queryset.filter(is_noc_feature=True)
        elif is_noc_feature == 'false':
            queryset = queryset.filter(is_noc_feature=False)
        
        # Annotate with review count
        queryset = queryset.annotate(review_count=Count('reviews'))
        
        # Sort
        sort_by = self.request.GET.get('sort', '-created_at')
        queryset = queryset.order_by(sort_by)
        
        return queryset
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['search'] = self.request.GET.get('search', '')
        context['project'] = self.request.GET.get('project', '')
        context['status'] = self.request.GET.get('status', '')
        context['severity'] = self.request.GET.get('severity', '')
        context['complexity'] = self.request.GET.get('complexity', '')
        context['release_filter'] = self.request.GET.get('release', '')
        context['is_active'] = self.request.GET.get('is_active', '')
        context['is_released'] = self.request.GET.get('is_released', '')
        context['is_noc_feature'] = self.request.GET.get('is_noc_feature', '')
        context['sort'] = self.request.GET.get('sort', '-created_at')
        context['projects'] = Project.objects.filter(is_active=True)
        
        # If project is selected, show only its releases
        project_id = self.request.GET.get('project', '')
        if project_id:
            context['releases'] = Release.objects.filter(project_id=project_id, is_active=True)
        else:
            context['releases'] = Release.objects.filter(is_active=True).order_by('version').distinct('version')

        context['statuses'] = Feature._meta.get_field('status').choices
        context['severities'] = Feature._meta.get_field('severity').choices
        context['complexities'] = Feature._meta.get_field('complexity').choices
        return context


def _sync_reviews_with_ado(reviews, triggered_by_user):
    """
    Thin wrapper — delegates to the shared service so there is a single
    implementation used by both the web UI and the scheduler.
    """
    from core.services.ado_sync import _sync_reviews_with_ado as _service_sync
    return _service_sync(reviews, triggered_by_user)


class FeatureDetailView(LoginRequiredMixin, PermissionRequiredMixin, DetailView):
    """Show feature details with reviews"""
    model = Feature
    template_name = 'features/feature_detail.html'
    context_object_name = 'feature'
    permission_required = 'core.view_feature'
    raise_exception = True 
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        feature = self.get_object()

        # Auto-sync all ADO-linked reviews for this feature on page load
        try:
            ado_reviews = Review.objects.filter(
                feature=feature, ado_url__isnull=False
            ).exclude(ado_url='')
            if ado_reviews.exists():
                updated, errors = _sync_reviews_with_ado(ado_reviews, self.request.user)
                if updated:
                    logger.info(f"[FeatureDetail] Auto-synced {updated} review(s) for feature {feature.id}")
        except Exception as exc:
            logger.error(f"[FeatureDetail] Auto-sync failed for feature {feature.id}: {exc}")
        
        
        reviews_qs = (
                    Review.objects.filter(feature=feature)
                    .select_related('team', 'sdlc_phase')
                    .order_by('team__name', 'sdlc_phase__order_index', 'created_at')
                )

        context['Tickets'] = feature.urls if isinstance(feature.urls, list) else []
        # Total time spent across all reviews for this feature
        context['grand_total_time_spent'] = sum((r.total_time_spent or 0) for r in reviews_qs)

        # Group: team -> list of reviews
        team_reviews = defaultdict(list)
        for review in reviews_qs:
            team_reviews[review.team].append(review)

        # Determine if a team has completed required phases for a feature
        # Rule: Teams may skip phases, but if a review exists for a phase it must be approved/closed.
        #       The only mandatory phase for completion is Testing phase. Deployment phase is also checked if present.
        #       Phases configured with ``allow_multiple_reviews_per_team`` may
        #       have more than one review for the same team — in that case
        #       *all* of them must be approved/closed before the team is
        #       considered done for that phase.
        testing_phase = SDLCPhase.objects.filter(name='Testing phase').first()
        deployment_phase = SDLCPhase.objects.filter(name='Deployment phase').first()
        completed_statuses = ['approved', 'closed']

        def team_completed(reviews):
            if not testing_phase:
                return False

            # Group reviews by phase. A phase may contribute multiple rows
            # when ``SDLCPhase.allow_multiple_reviews_per_team`` is True
            # (e.g. several Testing phase reviews for the same team).
            reviews_by_phase = {}
            for r in reviews:
                reviews_by_phase.setdefault(r.sdlc_phase_id, []).append(r)

            # Mandatory: at least one testing review must exist and ALL
            # testing reviews (if more than one) must be approved/closed.
            testing_reviews = reviews_by_phase.get(testing_phase.id, [])
            if not testing_reviews:
                return False
            if any(r.status not in completed_statuses for r in testing_reviews):
                return False

            # If deployment review exists, it must be approved/closed
            if deployment_phase:
                deployment_reviews = reviews_by_phase.get(deployment_phase.id, [])
                if deployment_reviews and any(
                    r.status not in completed_statuses for r in deployment_reviews
                ):
                    return False

            # If any other review exists, it must also be approved/closed
            for review in reviews:
                if review.status not in completed_statuses:
                    return False

            return True

        # Convert to a normal list of dicts (template-friendly, stable order)
        # Compute total time spent per team (sum of review.total_time_spent)
        context['team_reviews'] = []
        for team, reviews in team_reviews.items():
            total_time = sum((r.total_time_spent or 0) for r in reviews)
            context['team_reviews'].append({
                "team": team,
                "reviews": reviews,
                "completed": team_completed(reviews),
                "total_time_spent": total_time,
            })

        context['reviews'] = Review.objects.filter(
            feature=feature
        ).select_related('team', 'sdlc_phase').order_by('sdlc_phase__order_index')
        
        context['sdlc_phases'] = SDLCPhase.objects.all().order_by('order_index')

        # Scan Reports integration (Task 4): expose scan reports linked to
        # this feature so the feature detail page can render a "Scan Reports"
        # link with the count and a "+ Create Scan Report" button.
        scan_reports_qs = ScanReport.objects.filter(feature=feature).order_by('-scan_date')
        context['scan_reports'] = scan_reports_qs
        context['scan_reports_count'] = scan_reports_qs.count()

        # ------------------------------------------------------------------
        # Feature-level threat & findings aggregation
        # ------------------------------------------------------------------
        # Each (feature, team, phase) review now records its own manual
        # threats/findings (Design → Suspected, all non-Deployment/non-
        # Maintenance phases → Tested/Findings/Severity). The feature
        # detail page should expose the totals across all the feature's
        # reviews so the "findings are associated with the feature"
        # requirement is satisfied without duplicating per-review data on
        # the Feature model itself.
        #
        # We sum across ALL reviews for the feature; any Deployment phase
        # or Maintenance reviews naturally contribute 0 because their
        # metric inputs are not exposed in the UI.
        agg = reviews_qs.aggregate(
            total_suspected=Sum('suspected_threats'),
            total_tested=Sum('tested_threats'),
            total_findings=Sum('findings_count'),
            total_critical=Sum('finding_critical'),
            total_high=Sum('finding_high'),
            total_medium=Sum('finding_medium'),
            total_low=Sum('finding_low'),
            total_info=Sum('finding_info'),
        )
        # Coalesce None → 0 so the template can render numbers directly.
        context['feature_findings_aggregate'] = {
            'suspected': int(agg['total_suspected'] or 0),
            'tested':    int(agg['total_tested'] or 0),
            'findings':  int(agg['total_findings'] or 0),
            'critical':  int(agg['total_critical'] or 0),
            'high':      int(agg['total_high'] or 0),
            'medium':    int(agg['total_medium'] or 0),
            'low':       int(agg['total_low'] or 0),
            'info':      int(agg['total_info'] or 0),
        }
        # Simple ratio used as a KPI in the card. 0% when nothing has
        # been tested yet.
        tf = context['feature_findings_aggregate']
        tf['findings_to_tested_ratio'] = (
            round(tf['findings'] / tf['tested'] * 100, 1)
            if tf['tested'] > 0 else 0
        )

        return context


class FeatureCreateView(LoginRequiredMixin, PermissionRequiredMixin, CreateView):
    """Create new feature"""
    model = Feature
    form_class = FeatureForm
    template_name = 'features/feature_form.html'
    permission_required = 'core.add_feature'
    raise_exception = True 
    
    def get_success_url(self):
        return reverse_lazy('web:feature-detail', kwargs={'pk': self.object.pk})
    
    def form_valid(self, form):
        messages.success(self.request, f'Feature "{form.instance.name}" created successfully.')
        return super().form_valid(form)
    


class FeatureUpdateView(LoginRequiredMixin, PermissionRequiredMixin, UpdateView):
    """Update existing feature"""
    model = Feature
    form_class = FeatureForm
    template_name = 'features/feature_form.html'
    permission_required = 'core.change_feature'
    raise_exception = True 
    
    def get_success_url(self):
        return reverse_lazy('web:feature-detail', kwargs={'pk': self.object.pk})
    
    def form_valid(self, form):
        messages.success(self.request, f'Feature "{form.instance.name}" updated successfully.')
        return super().form_valid(form)


class FeatureDeleteView(LoginRequiredMixin, PermissionRequiredMixin, DeleteView):
    """Delete feature"""
    model = Feature
    template_name = 'features/feature_confirm_delete.html'
    success_url = reverse_lazy('web:feature-list')
    permission_required = 'core.delete_feature'
    raise_exception = True 
    
    def delete(self, request, *args, **kwargs):
        feature = self.get_object()
        messages.success(request, f'Feature "{feature.name}" deleted successfully.')
        return super().delete(request, *args, **kwargs)


# Review Views

class ReviewListView(LoginRequiredMixin, PermissionRequiredMixin, ListView):
    """List all reviews with filtering"""
    model = Review
    template_name = 'reviews/review_list.html'
    context_object_name = 'reviews'
    paginate_by = 20
    permission_required = 'core.view_review'
    raise_exception = True 
    
    def get_queryset(self):
        queryset = Review.objects.select_related(
            'feature__project', 'team', 'sdlc_phase'
        )
        
        # Search
        search = self.request.GET.get('search', '')
        if search:
            queryset = queryset.filter(
                Q(feature__name__icontains=search) |
                Q(comments__icontains=search)
            )
        
        # Filter by status
        status = self.request.GET.get('status', '')
        if status:
            if ',' in status:
                status_list = [s.strip() for s in status.split(',')]
                queryset = queryset.filter(status__in=status_list)
            else:
                queryset = queryset.filter(status=status)
        
        # Filter by team
        team_id = self.request.GET.get('team', '')
        if team_id:
            queryset = queryset.filter(team_id=team_id)
        
        # Filter by SDLC phase
        phase_id = self.request.GET.get('phase', '')
        if phase_id:
            queryset = queryset.filter(sdlc_phase_id=phase_id)
        
        # Filter by project
        project_id = self.request.GET.get('project', '')
        if project_id:
            queryset = queryset.filter(feature__project_id=project_id)
            
        # Filter by assigned_to
        assigned_to_id = self.request.GET.get('assigned_to', '')
        if assigned_to_id:
            queryset = queryset.filter(assigned_to_id=assigned_to_id)
        
        # Sort
        sort_by = self.request.GET.get('sort', '-created_at')
        queryset = queryset.order_by(sort_by)
        
        return queryset
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['search'] = self.request.GET.get('search', '')
        context['status'] = self.request.GET.get('status', '')
        context['team'] = self.request.GET.get('team', '')
        context['phase'] = self.request.GET.get('phase', '')
        context['project'] = self.request.GET.get('project', '')
        context['assigned_to'] = self.request.GET.get('assigned_to', '')
        context['sort'] = self.request.GET.get('sort', '-created_at')
        context['teams'] = Team.objects.all()
        context['phases'] = SDLCPhase.objects.all().order_by('order_index')
        context['projects'] = Project.objects.filter(is_active=True)
        context['users'] = User.objects.filter(is_active=True).order_by('first_name', 'last_name', 'username')
        context['statuses'] = Review._meta.get_field('status').choices
        return context


class ReviewDetailView(LoginRequiredMixin, PermissionRequiredMixin, DetailView):
    """Show review details with documents"""
    model = Review
    template_name = 'reviews/review_detail.html'
    context_object_name = 'review'
    permission_required = 'core.view_review'
    raise_exception = True 
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        review = self.get_object()
        
        context['documents'] = Document.objects.filter(review=review)
        context['finding_report_count'] = review.finding_reports.count()
        context['historical_reviews'] = review.history.all().order_by('-history_date')
        context['status_choices'] = Review._meta.get_field('status').choices
        context['all_users'] = User.objects.filter(is_active=True).order_by('first_name', 'last_name', 'username')
        
        return context


@login_required
@permission_required('core.view_review', raise_exception=True)
def finding_report_overview(request, review_id):
    review = get_object_or_404(Review, id=review_id)
    reports = review.finding_reports.all()
    return render(request, 'reviews/finding_report_overview.html', {
        'review': review,
        'finding_reports': reports,
        'finding_report_count': reports.count(),
    })


from django.views.decorators.http import require_POST

@login_required
@require_POST
def review_content_update(request, review_id):
    """
    AJAX endpoint: updates review fields and returns JSON status message.
    Expected POST fields:
      - status
      - input_details
      - result_summary
      - comments
      - assigned_to (optional)  [if you support it]
    """

    review = get_object_or_404(Review, id=review_id)

    # --- 1) Extract fields (treat missing as "do not change" OR change to empty)
    # If you want blank to overwrite, use request.POST.get('field', '') instead.
    new_status = request.POST.get("status", "").strip()
    new_input_details = request.POST.get("input_details", None)
    new_result_summary = request.POST.get("result_summary", None)
    new_comments = request.POST.get("comments", None)
    new_sync_to_ado = request.POST.get("sync_to_ado", None)
    updated_user = request.user.username
    # --- 2) Validate status (only if provided)
    if new_status:
        valid_statuses = {choice[0] for choice in REVIEW_STATUS_CHOICES}
        if new_status not in valid_statuses:
            return JsonResponse(
                {"ok": False, "message": "Invalid status selected."},
                status=400
            )

    # --- 3) Apply changes and track if anything changed
    changed_fields = []

    # New metric fields
    new_suspected_threats = request.POST.get("suspected_threats")
    new_tested_threats = request.POST.get("tested_threats")
    new_findings_count = request.POST.get("findings_count")
    new_finding_critical = request.POST.get("finding_critical")
    new_finding_high = request.POST.get("finding_high")
    new_finding_medium = request.POST.get("finding_medium")
    new_finding_low = request.POST.get("finding_low")
    new_finding_info = request.POST.get("finding_info")

    if new_suspected_threats is not None:
        review.suspected_threats = int(new_suspected_threats or 0)
        changed_fields.append("suspected_threats")
    if new_tested_threats is not None:
        review.tested_threats = int(new_tested_threats or 0)
        changed_fields.append("tested_threats")
    if new_findings_count is not None:
        review.findings_count = int(new_findings_count or 0)
        review.finding_critical = int(new_finding_critical or 0)
        review.finding_high = int(new_finding_high or 0)
        review.finding_medium = int(new_finding_medium or 0)
        review.finding_low = int(new_finding_low or 0)
        review.finding_info = int(new_finding_info or 0)
        changed_fields.extend([
            "findings_count", "finding_critical", "finding_high", 
            "finding_medium", "finding_low", "finding_info"
        ])

    # Only update status if NOT linked to ADO
    if new_status and review.status != new_status:
        if review.ado_url:
            # Silently skip or add a note that ADO status takes precedence
            pass
        else:
            prev_status = review.status
            review.status = new_status
            changed_fields.append("status")

            # Track approval/closure metadata
            if new_status in ['approved', 'closed']:
                review.approved_at = timezone.now()
                review.approved_by = request.user
                changed_fields.extend(["approved_at", "approved_by"])
            elif prev_status in ['approved', 'closed'] and new_status not in ['approved', 'closed']:
                # Clear approval info if review is reverted
                review.approved_at = None
                review.approved_by = None
                changed_fields.extend(["approved_at", "approved_by"])

    if new_input_details is not None and review.input_details != new_input_details:
        review.input_details = new_input_details
        changed_fields.append("input_details")

    if new_result_summary is not None and review.result_summary != new_result_summary:
        review.result_summary = new_result_summary
        changed_fields.append("result_summary")

    # New comment logic: append new comment with username
    if new_comments:
        user_display = request.user.get_full_name() or request.user.username
        timestamp = timezone.now().strftime("%Y-%m-%d %H:%M")
        formatted_comment = f"\n--- Added by {user_display} at {timestamp} ---\n{new_comments}"
        review.comments = (review.comments or "") + formatted_comment
        changed_fields.append("comments")
    
    # Handle assignment update
    # Note: When ADO is linked, the assignment field is disabled in the UI
    # so this should not normally be triggered. However, keep validation just in case.
    new_assigned_to_id = request.POST.get("assigned_to", "").strip()
    if new_assigned_to_id:
        if str(review.assigned_to_id) != new_assigned_to_id:
            # Only allow manual assignment changes when ADO is NOT linked
            if not review.ado_url:
                try:
                    user = User.objects.get(id=new_assigned_to_id)
                    review.assigned_to = user
                    review.assigned_by = request.user
                    review.assigned_by_at = timezone.now()
                    changed_fields.extend(["assigned_to", "assigned_by", "assigned_by_at"])
                except User.DoesNotExist:
                    pass
            else:
                logger.info(f"[SKIP] Manual assignment change ignored for review {review_id} - ADO controls assignment")
    elif review.assigned_to is not None and not review.ado_url:
        # Clear assignment only if NOT ADO-linked
        review.assigned_to = None
        review.assigned_by = None
        review.assigned_by_at = None
        changed_fields.extend(["assigned_to", "assigned_by", "assigned_by_at"])
    
    if new_sync_to_ado is not None:
        sync_val = new_sync_to_ado.lower() == 'true'
        if review.sync_to_ado != sync_val:
            review.sync_to_ado = sync_val
            changed_fields.append("sync_to_ado")

    review.username = updated_user
    if "username" not in changed_fields:
        changed_fields.append("username")

    # --- 4) Save if changed
    if changed_fields:
        review.save(update_fields=changed_fields + ["updated_at"] if hasattr(review, "updated_at") else changed_fields)
        return JsonResponse({
            "ok": True,
            "message": "Review updated successfully.",
            "changed": True,
            "changed_fields": changed_fields,
            "review": {
                "id": str(review.id),
                "status": review.status,
                "status_display": review.get_status_display(),
                "username": request.user.get_full_name() or request.user.username,
            }
        }, status=200)

    return JsonResponse({
        "ok": True,
        "message": "No changes to save.",
        "changed": False,
        "changed_fields": []
    }, status=200)


@login_required
@permission_required('core.change_review', raise_exception=True)
@require_POST
def finding_report_add(request, review_id):
    review = get_object_or_404(Review, id=review_id)
    titles = request.POST.getlist('title')
    urls = request.POST.getlist('url')

    if not titles or len(titles) != len(urls):
        messages.error(request, 'Add a title and valid URL for each finding report.')
        return redirect('web:finding-report-overview', review_id=review.pk)

    report_forms = [
        FindingReportForm({'title': title, 'url': url})
        for title, url in zip(titles, urls)
    ]
    if not all(form.is_valid() for form in report_forms):
        messages.error(request, 'Add a title and valid URL for each finding report.')
        return redirect('web:finding-report-overview', review_id=review.pk)

    with transaction.atomic():
        FindingReport.objects.bulk_create([
            FindingReport(
                review=review,
                title=form.cleaned_data['title'],
                url=form.cleaned_data['url'],
                created_by=request.user,
            )
            for form in report_forms
        ])

    messages.success(request, 'Finding reports added successfully.')
    return redirect('web:finding-report-overview', review_id=review.pk)


@login_required
@permission_required('core.change_review', raise_exception=True)
@require_POST
def finding_report_toggle_reviewed(request, report_id):
    report = get_object_or_404(FindingReport, id=report_id)
    report.is_reviewed = request.POST.get('reviewed') == 'true'
    report.save(update_fields=['is_reviewed'])
    return redirect('web:finding-report-overview', review_id=report.review_id)


@login_required
@permission_required('core.change_review', raise_exception=True)
@require_POST
def finding_report_update(request, report_id):
    report = get_object_or_404(FindingReport, id=report_id)
    form = FindingReportForm(request.POST)
    if not form.is_valid():
        messages.error(request, 'Enter a report title and a valid URL.')
        return redirect('web:finding-report-overview', review_id=report.review_id)

    report.title = form.cleaned_data['title']
    report.url = form.cleaned_data['url']
    report.save(update_fields=['title', 'url'])
    messages.success(request, 'Finding report updated successfully.')
    return redirect('web:finding-report-overview', review_id=report.review_id)


@login_required
@permission_required('core.change_review', raise_exception=True)
@require_POST
def finding_report_delete(request, report_id):
    report = get_object_or_404(FindingReport, id=report_id)
    review_id = report.review_id
    report.delete()
    messages.success(request, 'Finding report deleted successfully.')
    return redirect('web:finding-report-overview', review_id=review_id)



# @login_required
# def review_content_update(request, review_id):
#     review = get_object_or_404(Review, id=review_id)

#     new_status = (request.POST.get("status") or "").strip()

#     valid_statuses = {choice[0] for choice in Review.STATUS_CHOICES}  # adjust name if different

#     if new_status not in valid_statuses:
#         messages.error(request, "Invalid status selected.")
#         return redirect("web:review-detail", review.id)

#     if review.status != new_status:
#         review.status = new_status
#         # If updated_at is auto_now=True and you want it to update reliably:
#         review.save()  # simplest
#         messages.success(request, "Review status updated successfully.")
#     else:
#         messages.info(request, "No changes to save.")

#     return redirect("web:review-detail", review.id)


class ReviewCreateView(LoginRequiredMixin, PermissionRequiredMixin, CreateView):
    """Create new review"""
    model = Review
    form_class = ReviewForm
    template_name = 'reviews/review_form.html'
    permission_required = 'core.add_review'
    raise_exception = True 
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        feature_id = self.request.GET.get('feature_id')
        if feature_id:
            context['feature'] = get_object_or_404(Feature, id=feature_id)
        return context

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        feature_id = self.request.GET.get('feature_id')
        if feature_id:
            kwargs['feature_obj'] = get_object_or_404(Feature, id=feature_id)
        return kwargs

    def get_success_url(self):
        # Redirect to the feature detail page if feature ID is in query params
        feature_id = self.request.GET.get('feature_id')
        if feature_id:
            return reverse_lazy('web:feature-detail', kwargs={'pk': feature_id})
        
        # Fallback to the review detail if created (though object isn't saved yet in successful lazy binding)
        if hasattr(self, 'object') and self.object and self.object.pk:
            return reverse_lazy('web:review-detail', kwargs={'pk': self.object.pk})
            
        return reverse_lazy('web:review-list')
        
    def form_valid(self, form):
        feature_id = self.request.GET.get('feature_id')
        if feature_id:
            form.instance.feature = get_object_or_404(Feature, id=feature_id)
        messages.success(self.request, 'Review created successfully.')
        return super().form_valid(form)
    


class ReviewUpdateView(LoginRequiredMixin, PermissionRequiredMixin, UpdateView):
    """Update existing review"""
    model = Review
    form_class = ReviewForm
    template_name = 'reviews/review_form.html'
    permission_required = 'core.change_review'
    raise_exception = True 
    
    def get_success_url(self):
        return reverse_lazy('web:review-detail', kwargs={'pk': self.object.pk})
    
    def form_valid(self, form):
        # Capture existing comment history so we only sync the delta to ADO.
        old_comments = ""
        try:
            old_comments = (self.get_object().comments or "")
        except Exception:
            pass

        review = form.save()

        # Figure out what was newly appended to the comment history (if anything)
        new_comments = review.comments or ""
        new_comment_portion = ""
        if new_comments and new_comments != old_comments:
            if new_comments.startswith(old_comments):
                new_comment_portion = new_comments[len(old_comments):].strip()
            else:
                # Comments were edited outside of a simple append; sync everything but trim whitespace
                new_comment_portion = new_comments.strip()

            # Remove leading delimiter markers if present
            new_comment_portion = new_comment_portion.lstrip("\n ").lstrip("-")

        # If sync is enabled and we have an ADO URL, update ADO
        if review.sync_to_ado and review.ado_url:
            client = get_ado_client()
            work_item_id = client.extract_work_item_id(review.ado_url)
            if work_item_id:
                try:
                    # Map portal status back to ADO state
                    status_to_ado = {
                        'open': 'To Do',
                        'started': 'Active',
                        'in_progress': 'Active',
                        'review': 'In Review',
                        'approved': 'Resolved',
                        'declined': 'Removed',
                        'closed': 'Closed'
                    }
                    new_ado_state = status_to_ado.get(review.status)

                    if new_ado_state:
                        patch_operations = [
                            {
                                "op": "add",
                                "path": "/fields/System.State",
                                "value": new_ado_state
                            }
                        ]

                        # Add only the delta comment portion to avoid repeated/appended duplicates
                        if new_comment_portion:
                            comment_text = f"Updated from SSDLC Portal. Status: {review.get_status_display()}"
                            comment_text += f". Comments: {new_comment_portion}"
                            patch_operations.append({
                                "op": "add",
                                "path": "/fields/System.History",
                                "value": comment_text
                            })

                        client.update_work_item(work_item_id, patch_operations)
                except Exception as e:
                    messages.warning(self.request, f"Review saved but failed to update Azure DevOps: {str(e)}")

        messages.success(self.request, 'Review updated successfully.')
        return redirect(self.get_success_url())


class ReviewDeleteView(LoginRequiredMixin, PermissionRequiredMixin, DeleteView):
    """Delete review"""
    model = Review
    template_name = 'reviews/review_confirm_delete.html'
    success_url = reverse_lazy('web:review-list')
    permission_required = 'core.delete_review'
    raise_exception = True 
    
    def delete(self, request, *args, **kwargs):
        messages.success(request, 'Review deleted successfully.')
        return super().delete(request, *args, **kwargs)



# Document Views
@login_required
def upload_document(request, review_id):
    """Handle document upload for a review"""
    review = get_object_or_404(Review, id=review_id)
    
    if request.method == 'POST':
        form = DocumentForm(request.POST, request.FILES)
        if form.is_valid():
            document = form.save(commit=False)
            document.review = review
            document.save()
            messages.success(request, 'Document uploaded successfully.')
            return redirect('web:review-detail', pk=review_id)
    else:
        form = DocumentForm()
    
    return render(request, 'documents/document_form.html', {
        'form': form,
        'review': review
    })


import os
@login_required
def download_document(request, document_id):
    """
    Download a document file.
    - Uses FileResponse (streaming, efficient for large files)
    - Forces browser download via as_attachment=True
    """
    doc = get_object_or_404(Document, id=document_id)

    # Optional: authorization check (very important)
    # Example: ensure user can access the review this document belongs to
    # if not request.user.has_perm("web.view_review", doc.review):
    #     raise Http404()

    if not doc.file_path:  # change 'file' to your actual FileField name
        raise Http404("File not found.")

    try:
        filename = get_valid_filename(os.path.basename(doc.file_path.name))
        return FileResponse(
            doc.file_path.open("rb"),
            as_attachment=True,
            filename=filename
        )
    except FileNotFoundError:
        raise Http404("File not found on disk.")




@login_required
def delete_document(request, document_id):
    """Delete a document"""
    document = get_object_or_404(Document, id=document_id)
    review_id = document.review.id
    
    if request.method == 'POST':
        document.delete()
        messages.success(request, 'Document deleted successfully.')
        return redirect('web:review-detail', pk=review_id)
    
    return render(request, 'documents/document_confirm_delete.html', {
        'document': document
    })


# Matrix and Reporting Views
@login_required
def review_matrix(request, project_id):
    """Show review matrix for a project (features vs phases)"""
    project = get_object_or_404(Project, id=project_id)
    features = project.features.all()
    phases = SDLCPhase.objects.all().order_by('order_index')
    
    # Build matrix data
    matrix_data = []
    for feature in features:
        row = {'feature': feature, 'reviews': {}}
        for phase in phases:
            review = Review.objects.filter(
                feature=feature,
                sdlc_phase=phase
            ).first()
            row['reviews'][phase.id] = review
        matrix_data.append(row)
    
    return render(request, 'reports/review_matrix.html', {
        'project': project,
        'features': features,
        'phases': phases,
        'matrix_data': matrix_data
    })

from django.http import JsonResponse
from .utils.ado_client import get_ado_client
from django.views.decorators.http import require_POST
import json


@login_required
@require_POST
def bulk_sync_ado(request, team_id):
    """Bulk sync reviews with ADO for a specific team (team dashboard 'Sync ADO' button).

    By default only syncs active (non-closed/non-approved) reviews.
    Pass JSON body ``{"sync_all": true}`` to sync every review regardless of status.
    """
    team = get_object_or_404(Team, id=team_id)

    try:
        body = json.loads(request.body or '{}')
    except (ValueError, TypeError):
        body = {}

    sync_all = bool(body.get('sync_all', False))

    CLOSED_STATUSES = ('approved', 'closed')

    base_qs = Review.objects.filter(team=team, ado_url__isnull=False).exclude(ado_url='')

    if sync_all:
        reviews = base_qs
        skipped_count = 0
    else:
        reviews = base_qs.exclude(status__in=CLOSED_STATUSES)
        skipped_count = base_qs.filter(status__in=CLOSED_STATUSES).count()

    if not reviews.exists():
        msg = 'No active reviews with ADO links found for this team.'
        if skipped_count:
            msg += f' ({skipped_count} closed/approved review(s) were skipped).'
        return JsonResponse({'status': 'info', 'message': msg})

    # Delegate to shared helper that has full reporter/assignee logic and correct state mapping
    updated_count, error_count = _sync_reviews_with_ado(reviews, request.user)

    skip_note = f' ({skipped_count} closed/approved skipped)' if skipped_count else ''

    if error_count:
        return JsonResponse({
            'status': 'partial_success',
            'message': f'Synced {updated_count} reviews. Errors encountered in {error_count} reviews.{skip_note}',
        })

    return JsonResponse({'status': 'success', 'message': f'Successfully synced {updated_count} reviews with ADO.{skip_note}'})

def team_dashboard( request, team_id):
    """Show team-specific dashboard"""
    team = get_object_or_404(Team, id=team_id)
    
    # Date Filtering
    date_filter = request.GET.get('filter', 'total')
    today = timezone.now()
    start_date = None
    if date_filter == 'last_week':
        start_date = today - timedelta(days=7)
    elif date_filter == 'monthly':
        start_date = today - timedelta(days=30)
    elif date_filter == 'weekly':
        start_date = today - timedelta(days=7)
    elif date_filter == 'total':
        start_date = None

    # Engineers metrics for this team
    query_params = {
        'reviews_assigned__team': team
    }
    
    # Apply date filters to relevant reviews
    review_filters = Q(reviews_assigned__team=team)
    if start_date:
        review_filters &= Q(reviews_assigned__created_at__gte=start_date)

    # General review query parameters for context
    review_query = Review.objects.filter(team=team)
    if start_date:
        review_query = review_query.filter(created_at__gte=start_date)

    engineers = User.objects.filter(is_active=True).distinct().annotate(
        total_reviews=Count('reviews_assigned', filter=review_filters),
        assigned_not_closed=Count('reviews_assigned', filter=review_filters & ~Q(reviews_assigned__status__in=['approved', 'declined', 'closed'])),
        total_closed=Count('reviews_assigned', filter=review_filters & Q(reviews_assigned__status__in=['approved', 'declined', 'closed'])),
        total_time=Sum('reviews_assigned__total_time_spent', filter=review_filters)
    ).filter(
        # Only include engineers who have at least one assigned review for this team
        Q(assigned_not_closed__gt=0) | Q(total_closed__gt=0)
    ).order_by('-assigned_not_closed')
    
    # Calculate team-wide totals without filtering for specific engineers
    # Total reviews for the team (all phases/features)
    team_review_qs = Review.objects.filter(team=team)
    if start_date:
        team_review_qs = team_review_qs.filter(created_at__gte=start_date)
    
    # Calculate unassigned reviews (assigned_to is NULL)
    unassigned_qs = team_review_qs.filter(assigned_to__isnull=True)
    unassigned_total_reviews = unassigned_qs.count()
    unassigned_not_closed = unassigned_qs.exclude(status__in=['approved', 'declined', 'closed']).count()
    unassigned_closed = unassigned_qs.filter(status__in=['approved', 'declined', 'closed']).count()
    unassigned_time = unassigned_qs.aggregate(
        total=Sum('total_time_spent')
    )['total'] or 0
    
    # Build engineers list with unassigned row
    engineers_with_data = list(engineers)
    
    context = {
        'team': team,
        'engineers': engineers_with_data,
        'unassigned_total_reviews': unassigned_total_reviews,
        'unassigned_not_closed': unassigned_not_closed,
        'unassigned_closed': unassigned_closed,
        'unassigned_time': float(unassigned_time or 0),
        'total_reviews': team_review_qs.count(),
        'pending_reviews': team_review_qs.filter(status='review').count(),
        'approved_reviews': team_review_qs.filter(status='approved').count(),
        'declined_reviews': team_review_qs.filter(status='declined').count(),
        'recent_reviews': review_query.select_related(
            'feature__project', 'sdlc_phase'
        ).order_by('-created_at')[:10],
        'Features': Feature.objects.filter(reviews__team=team).all().distinct()
    }
    
    return render(request, 'reports/team_dashboard.html', context)

@login_required
def unified_dashboard(request):
    """
    Central dashboard page with tabs for Team, Engineers, and Personal metrics
    """
    user = request.user
    
    # Get user profile to find their team
    try:
        profile = UserProfile.objects.get(user=user)
        team_id = profile.team.id if profile.team else None
    except UserProfile.DoesNotExist:
        team_id = None
        
    # If no team assigned, pick first team as default or handle gracefully
    if not team_id:
        first_team = Team.objects.first()
        if first_team:
            team_id = first_team.id

    context = {
        'active_tab': request.GET.get('tab', 'team'),
        'team_id': team_id,
        'engineer_id': request.GET.get('engineer_id', user.id),
        'engineers_list': User.objects.filter(is_active=True).order_by('username'),
    }
    return render(request, 'reports/unified_dashboard.html', context)


class NocOverviewFilterForm(django_forms.Form):
    PERIOD_CHOICES = (
        ('15', 'Last 15 days'),
        ('30', 'Last 30 days'),
        ('custom', 'Custom range'),
    )

    product = django_forms.ModelChoiceField(
        queryset=Project.objects.filter(is_active=True).order_by('name'),
        required=False,
        label='Product',
        widget=django_forms.Select(attrs={'class': 'form-select'}),
    )
    period = django_forms.ChoiceField(
        choices=PERIOD_CHOICES,
        initial='30',
        label='Date range',
        widget=django_forms.Select(attrs={'class': 'form-select'}),
    )
    date_from = django_forms.DateField(
        required=False,
        label='From',
        widget=django_forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
    )
    date_to = django_forms.DateField(
        required=False,
        label='To',
        widget=django_forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
    )
    engineer = django_forms.ModelChoiceField(
        queryset=User.objects.filter(is_active=True).order_by('username'),
        required=False,
        label='Engineer',
        widget=django_forms.Select(attrs={'class': 'form-select'}),
    )

    def clean(self):
        cleaned_data = super().clean()
        if cleaned_data.get('period') == 'custom':
            date_from = cleaned_data.get('date_from')
            date_to = cleaned_data.get('date_to')
            if not date_from:
                self.add_error('date_from', 'Enter a start date for the custom range.')
            if not date_to:
                self.add_error('date_to', 'Enter an end date for the custom range.')
            if date_from and date_to and date_from > date_to:
                self.add_error('date_to', 'End date must be on or after the start date.')
        return cleaned_data


@login_required
def noc_overview(request):
    form_data = request.GET.copy()
    if 'period' not in form_data:
        form_data['period'] = '30'
    filter_form = NocOverviewFilterForm(
        data=form_data if request.GET else None,
    )
    features = Feature.objects.filter(is_noc_feature=True, is_active=True)
    today = timezone.localdate()
    date_from = today - timedelta(days=29)
    date_to = today
    selected_product = None
    selected_engineer = None

    if filter_form.is_valid():
        filters = filter_form.cleaned_data
        selected_product = filters['product']
        selected_engineer = filters['engineer']
        if filters['product']:
            features = features.filter(project=filters['product'])
        if filters['engineer']:
            features = features.filter(reviews__assigned_to=filters['engineer'])

        if filters['period'] == 'custom':
            date_from = filters['date_from']
            date_to = filters['date_to']
        elif filters['period'] == '15':
            date_from = today - timedelta(days=14)
        features = features.filter(created_at__date__range=(date_from, date_to))
    else:
        features = Feature.objects.none()

    features = features.select_related('project').distinct().order_by('-created_at')
    summary = {
        'total': features.count(),
        'in_progress': features.filter(status='in_progress').count(),
        'complete': features.filter(status__in=['approved', 'released', 'vapt_pending']).count(),
        'review': features.filter(status='in_review').count(),
        'hold': features.filter(status='on hold').count(),
    }

    return render(request, 'reports/noc_overview.html', {
        'filter_form': filter_form,
        'features': features,
        'summary': summary,
        'date_from': date_from,
        'date_to': date_to,
        'selected_product': selected_product,
        'selected_engineer': selected_engineer,
    })

# ============================================================================
# Engineers Metrics Views
# ============================================================================
@login_required
def engineers_list(request):
    """Display engineers performance dashboard"""
    from django.db.models import Count, Sum, Avg, Max, Min, Q
    
    # Get filter parameters
    engineer_id = request.GET.get('engineer')
    team_id = request.GET.get('team')
    status_filter = request.GET.getlist('status')
    date_filter = request.GET.get('date_filter', 'total')
    
    # Date range logic
    today = timezone.now()
    date_from = None
    date_to = today
    
    if date_filter == '7days':
        date_from = today - timedelta(days=7)
    elif date_filter == 'monthly':
        date_from = today - timedelta(days=30)
    elif date_filter == '3months':
        date_from = today - timedelta(days=90)
    elif date_filter == 'yearly':
        date_from = today - timedelta(days=365)
    elif date_filter == 'custom':
        custom_from = request.GET.get('date_from')
        custom_to = request.GET.get('date_to')
        if custom_from and custom_to:
            from datetime import datetime
            date_from = datetime.strptime(custom_from, '%Y-%m-%d')
            date_to = datetime.strptime(custom_to, '%Y-%m-%d')
    
    # Get all active engineers (users with assigned reviews)
    engineers_data = []
    
    # Start with all active users
    users = User.objects.filter(is_active=True).distinct()
    
    # Filter by specific engineer if selected
    if engineer_id:
        users = users.filter(id=engineer_id)
    
    # Filter by team if selected (show users who have reviews FROM that team)
    if team_id:
        # Filter to users who have reviews assigned FROM that specific team
        users = users.filter(reviews_assigned__team_id=team_id).distinct()
    
    for user in users:
        # Build review queryset for this engineer
        reviews_qs = Review.objects.filter(assigned_to=user)
        
        # Apply team filter to reviews (if team was filtered)
        if team_id:
            reviews_qs = reviews_qs.filter(team_id=team_id)
        
        # Apply date filters (use created_at for consistency)
        if date_from:
            reviews_qs = reviews_qs.filter(created_at__gte=date_from)
        if date_to:
            reviews_qs = reviews_qs.filter(created_at__lte=date_to)
        
        # Apply status filters
        if status_filter:
            reviews_qs = reviews_qs.filter(status__in=status_filter)
        
        # Calculate metrics
        # Total reviews = all reviews across any status (respects all filters)
        total_reviews = reviews_qs.count()
        # Total assigned = same as total_reviews (for this use case)
        total_assigned = total_reviews
        # Closed = terminal states: approved, declined, closed
        total_closed = reviews_qs.filter(status__in=['approved', 'declined', 'closed']).count()
        
        # New Performance Metrics aggregation
        perf_metrics = reviews_qs.aggregate(
            total_suspected=Sum('suspected_threats'),
            total_tested=Sum('tested_threats'),
            total_findings=Sum('findings_count'),
            crit=Sum('finding_critical'),
            high=Sum('finding_high'),
            med=Sum('finding_medium'),
            low=Sum('finding_low'),
            info=Sum('finding_info'),
        )

        total_tested = perf_metrics['total_tested'] or 0
        total_findings = perf_metrics['total_findings'] or 0
        total_suspected = perf_metrics['total_suspected'] or 0
        
        # Ratio Calculation
        findings_to_threats_ratio = round((total_findings / total_tested * 100), 1) if total_tested > 0 else 0
        
        # Pending = active states: open, started, in_progress, review
        pending = reviews_qs.filter(status__in=['open', 'started', 'in_progress', 'review']).count()
        
        # Status breakdown - provides count for each individual status
        status_counts = reviews_qs.values('status').annotate(count=Count('id'))
        status_dict = {item['status']: item['count'] for item in status_counts}
        
        # Time metrics (total time regardless of status)
        # Using Coalesce or simple handling for null/empty values
        # IMPORTANT: Average time is calculated based on ADO tasks only (where total_time_spent is not null)
        ado_reviews_qs = reviews_qs.filter(total_time_spent__isnull=False)
        time_metrics = reviews_qs.aggregate(
            max_time=Max('total_time_spent'),
            min_time=Min('total_time_spent'),
            total_time=Sum('total_time_spent')
        )
        ado_metrics = ado_reviews_qs.aggregate(
            avg_time=Avg('total_time_spent'),
            ado_count=Count('id')
        )
        
        profile = getattr(user, 'profile', None)
        
        # Always include engineers, regardless of filter results
        # This ensures consistent display of all engineers
        completion_rate = (total_closed / total_assigned * 100) if total_assigned > 0 else 0
        
        engineer = {
            'user': user,
            'total_reviews': total_reviews,
            'total_assigned': total_assigned,
            'total_closed': total_closed,
            'pending': pending,
            'open_count': status_dict.get('open', 0),
            'started_count': status_dict.get('started', 0),
            'in_progress_count': status_dict.get('in_progress', 0),
            'review_count': status_dict.get('review', 0),
            'approved_count': status_dict.get('approved', 0),
            'declined_count': status_dict.get('declined', 0),
            'closed_count': status_dict.get('closed', 0),
            'max_time': float(time_metrics['max_time'] or 0),
            'min_time': float(time_metrics['min_time'] or 0),
            'avg_time': float(ado_metrics['avg_time'] or 0),
            'total_time': float(time_metrics['total_time'] or 0),
            'ado_task_count': ado_metrics['ado_count'] or 0,
            'completion_rate': round(completion_rate, 2),
            # New metrics
            'total_suspected': total_suspected,
            'total_tested': total_tested,
            'total_findings': total_findings,
            'finding_critical': perf_metrics['crit'] or 0,
            'finding_high': perf_metrics['high'] or 0,
            'finding_medium': perf_metrics['med'] or 0,
            'finding_low': perf_metrics['low'] or 0,
            'finding_info': perf_metrics['info'] or 0,
            'avg_findings': round(total_findings / total_reviews, 1) if total_reviews > 0 else 0,
            'findings_to_threats_ratio': findings_to_threats_ratio,
            'team_name': profile.team.name if profile and profile.team else 'Unassigned',
            'team_id': profile.team.id if profile and profile.team else None,
            'role': profile.get_role_display() if profile else 'Viewer'
        }
        engineers_data.append(engineer)
    
    # Sort by total assigned (descending) to show engineers with most reviews first
    engineers_data.sort(key=lambda x: (-x['total_assigned'], x['user'].get_full_name() or x['user'].username))
    
    # Get all teams and statuses for filter dropdowns
    teams = Team.objects.filter(is_active=True).order_by('name')
    all_statuses = dict(REVIEW_STATUS_CHOICES)
    
    # Get all available engineers for dropdown
    all_engineers = User.objects.filter(
        is_active=True,
        reviews_assigned__isnull=False
    ).distinct().order_by('first_name', 'last_name')
    
    # Calculate summary metrics (apply all filters)
    # NOTE: We MUST include unassigned reviews in the total count
    all_reviews = Review.objects.all()
    
    # Apply team filter if selected
    if team_id:
        all_reviews = all_reviews.filter(team_id=team_id)
    
    # Apply engineer filter if selected
    if engineer_id:
        all_reviews = all_reviews.filter(assigned_to_id=engineer_id)
    
    # Apply date filters (use created_at since not all reviews have assigned_by_at)
    if date_from:
        all_reviews = all_reviews.filter(created_at__gte=date_from)
    if date_to:
        all_reviews = all_reviews.filter(created_at__lte=date_to)
    
    # Apply status filter
    if status_filter:
        all_reviews = all_reviews.filter(status__in=status_filter)
    
    total_assigned_all = all_reviews.count()
    # Closed includes: approved, declined, closed (terminal states)
    total_closed_all = all_reviews.filter(status__in=['approved', 'declined', 'closed']).count()
    # Pending includes: open, started, in_progress, review (active states)
    pending_all = all_reviews.filter(status__in=['open', 'started', 'in_progress', 'review']).count()
    
    # Status breakdown - respects all filters including status_filter
    # IMPORTANT: Include all possible statuses, even those with 0 count
    status_breakdown_raw = all_reviews.values('status').annotate(count=Count('id'))
    status_counts_dict = {item['status']: item['count'] for item in status_breakdown_raw}
    
    # Build complete status breakdown with all possible statuses
    from django.db.models import Value
    from django.db.models.functions import Coalesce
    all_possible_statuses = [
        'open', 'started', 'in_progress', 'review', 'approved', 'declined', 'closed'
    ]
    status_breakdown = []
    for status in all_possible_statuses:
        status_breakdown.append({
            'status': status,
            'count': status_counts_dict.get(status, 0)
        })
    # Sort by count descending
    status_breakdown = sorted(status_breakdown, key=lambda x: -x['count'])
    
    # Get pending reviews for the pending table (apply same filters)
    pending_reviews_qs = Review.objects.filter(
        status__in=['open', 'started', 'in_progress', 'review']
    )
    
    # Apply all filters
    if team_id:
        pending_reviews_qs = pending_reviews_qs.filter(team_id=team_id)
    if engineer_id:
        pending_reviews_qs = pending_reviews_qs.filter(assigned_to_id=engineer_id)
    if date_from:
        pending_reviews_qs = pending_reviews_qs.filter(assigned_by_at__gte=date_from)
    if date_to:
        pending_reviews_qs = pending_reviews_qs.filter(assigned_by_at__lte=date_to)
    if status_filter:
        pending_reviews_qs = pending_reviews_qs.filter(status__in=status_filter)
    
    pending_reviews = pending_reviews_qs.select_related(
        'assigned_to', 'feature', 'team', 'sdlc_phase'
    ).order_by('-assigned_by_at')[:50]
    
    # Prepare chart data for frontend
    import json
    engineers_chart_data = []
    for engineer in engineers_data:
        engineers_chart_data.append({
            'name': engineer['user'].get_full_name() or engineer['user'].username,
            'total': engineer['total_assigned'],
            'statuses': {
                'open': engineer['open_count'],
                'started': engineer['started_count'],
                'in_progress': engineer['in_progress_count'],
                'review': engineer['review_count'],
                'approved': engineer['approved_count'],
                'declined': engineer['declined_count'],
                'closed': engineer['closed_count']
            }
        })
    
    context = {
        'engineers': engineers_data,
        'engineers_chart_data': json.dumps(engineers_chart_data),
        'teams': teams,
        'engineers_list': all_engineers,
        'statuses': all_statuses,
        'total_assigned': total_assigned_all,
        'total_closed': total_closed_all,
        'pending': pending_all,
        'status_breakdown': status_breakdown,
        'selected_engineer': engineer_id,
        'selected_team': team_id,
        'selected_statuses': status_filter,
        'date_filter': date_filter,
        'pending_reviews': pending_reviews
    }
    
    return render(request, 'engineers/engineers_list.html', context)


@login_required
def engineer_detail(request, user_id):
    """Display individual engineer performance dashboard"""
    from django.db.models import Count, Sum, Avg, Max, Min
    
    engineer_user = get_object_or_404(User, id=user_id, is_active=True)
    
    # Get filter parameters
    date_filter = request.GET.get('date_filter', 'total')
    
    # Date range logic
    today = timezone.now()
    date_from = None
    date_to = today
    
    if date_filter == '7days':
        date_from = today - timedelta(days=7)
    elif date_filter == 'monthly':
        date_from = today - timedelta(days=30)
    elif date_filter == '3months':
        date_from = today - timedelta(days=90)
    elif date_filter == '6months':
        date_from = today - timedelta(days=180)
    elif date_filter == 'yearly':
        date_from = today - timedelta(days=365)
    elif date_filter == 'current_year':
        date_from = timezone.datetime(today.year, 1, 1, tzinfo=today.tzinfo)
    elif date_filter == 'custom':
        custom_from = request.GET.get('date_from')
        custom_to = request.GET.get('date_to')
        if custom_from and custom_to:
            from datetime import datetime
            try:
                date_from = timezone.make_aware(datetime.strptime(custom_from, '%Y-%m-%d'))
                date_to = timezone.make_aware(datetime.strptime(custom_to, '%Y-%m-%d'))
                # Set to end of day for date_to
                date_to = date_to.replace(hour=23, minute=59, second=59)
            except ValueError:
                # If date parsing fails, fall back to total
                date_from = None
                date_to = today
    
    # Get all reviews for this engineer (don't filter by is_active for consistency with team dashboard)
    reviews = Review.objects.filter(assigned_to=engineer_user)
    
    # Apply date filters (use created_at for consistency)
    if date_from:
        reviews = reviews.filter(created_at__gte=date_from)
    reviews = reviews.filter(created_at__lte=date_to)
    
    # Calculate all metrics
    total_assigned = reviews.count()
    # Closed = terminal states: approved, declined, closed
    total_closed = reviews.filter(status__in=['approved', 'declined', 'closed']).count()
    
    # New Performance Metrics aggregation
    perf_metrics = reviews.aggregate(
        total_suspected=Sum('suspected_threats'),
        total_tested=Sum('tested_threats'),
        total_findings=Sum('findings_count'),
        crit=Sum('finding_critical'),
        high=Sum('finding_high'),
        med=Sum('finding_medium'),
        low=Sum('finding_low'),
        info=Sum('finding_info'),
    )

    total_tested = perf_metrics['total_tested'] or 0
    total_findings = perf_metrics['total_findings'] or 0
    total_suspected = perf_metrics['total_suspected'] or 0
    
    # Ratio Calculation
    findings_to_threats_ratio = round((total_findings / total_tested * 100), 1) if total_tested > 0 else 0
    
    # Pending = active states: open, started, in_progress, review
    pending = reviews.filter(status__in=['open', 'started', 'in_progress', 'review']).count()
    
    # Status breakdown - IMPORTANT: Include all possible statuses, even those with 0 count
    status_breakdown_raw = reviews.values('status').annotate(count=Count('id'))
    status_dict = {item['status']: item['count'] for item in status_breakdown_raw}
    
    # Build complete status breakdown with all possible statuses
    all_possible_statuses = [
        'open', 'started', 'in_progress', 'review', 'approved', 'declined', 'closed'
    ]
    status_breakdown = []
    for status in all_possible_statuses:
        status_breakdown.append({
            'status': status,
            'count': status_dict.get(status, 0)
        })
    # Sort by count descending
    status_breakdown = sorted(status_breakdown, key=lambda x: -x['count'])
    
    # Time metrics (total time regardless of status)
    # IMPORTANT: Average time is calculated based on ADO tasks only (where total_time_spent is not null)
    ado_reviews = reviews.filter(total_time_spent__isnull=False)
    time_metrics = reviews.aggregate(
        max_time=Max('total_time_spent'),
        min_time=Min('total_time_spent'),
        total_time=Sum('total_time_spent')
    )
    ado_metrics = ado_reviews.aggregate(
        avg_time=Avg('total_time_spent'),
        ado_count=Count('id')
    )
    
    # Get profile
    profile = getattr(engineer_user, 'profile', None)
    
    # Calculated metrics
    completion_rate = (total_closed / total_assigned * 100) if total_assigned > 0 else 0
    
    # Get pending reviews with details - includes all active statuses
    pending_reviews = reviews.filter(
        status__in=['open', 'started', 'in_progress', 'review']
    ).select_related('feature', 'team', 'sdlc_phase').order_by('assigned_by_at')
    
    # Calculate days pending for each review
    pending_review_details = []
    for review in pending_reviews:
        days_pending = (today - review.assigned_by_at).days if review.assigned_by_at else 0
        pending_review_details.append({
            'review': review,
            'days_pending': days_pending
        })
    
    # Get review history (completed reviews)
    completed_reviews = reviews.filter(
        status__in=['approved', 'declined', 'closed']
    ).select_related('feature', 'team', 'sdlc_phase').order_by('-completed_at')[:20]
    
    context = {
        'engineer': engineer_user,
        'profile': profile,
        'total_assigned': total_assigned,
        'total_closed': total_closed,
        'pending': pending,
        'open_count': status_dict.get('open', 0),
        'started_count': status_dict.get('started', 0),
        'in_progress_count': status_dict.get('in_progress', 0),
        'review_count': status_dict.get('review', 0),
        'approved_count': status_dict.get('approved', 0),
        'declined_count': status_dict.get('declined', 0),
        'closed_count': status_dict.get('closed', 0),
        'max_time': float(time_metrics['max_time'] or 0),
        'min_time': float(time_metrics['min_time'] or 0),
        'avg_time': float(ado_metrics['avg_time'] or 0),
        'total_time': float(time_metrics['total_time'] or 0),
        'ado_task_count': ado_metrics['ado_count'] or 0,
        'completion_rate': round(completion_rate, 2),
        'status_breakdown': status_breakdown,
        # New metrics
        'total_suspected': total_suspected,
        'total_tested': total_tested,
        'total_findings': total_findings,
        'finding_critical': perf_metrics['total_findings'] or 0, # wait fix labels
        'finding_critical': perf_metrics['crit'] or 0,
        'finding_high': perf_metrics['high'] or 0,
        'finding_medium': perf_metrics['med'] or 0,
        'finding_low': perf_metrics['low'] or 0,
        'finding_info': perf_metrics['info'] or 0,
        'avg_findings': round(total_findings / total_assigned, 1) if total_assigned > 0 else 0,
        'findings_to_threats_ratio': findings_to_threats_ratio,
        'pending_reviews': pending_review_details,
        'completed_reviews': completed_reviews,
        'date_filter': date_filter,
    }
    
    return render(request, 'engineers/engineer_detail.html', context)


@login_required
def vulnerability_dashboard(request):
    """
    Dashboard for tracking vulnerabilities, false positives, and threat metrics.
    """
    # 1. Get filter parameters
    product_id = request.GET.get('product')
    release_id = request.GET.get('release')
    engineer_ids = request.GET.getlist('engineers')
    date_from = request.GET.get('date_from')
    date_to = request.GET.get('date_to')

    # 2. Base Queryset for Reviews (where finding metrics live)
    reviews_qs = Review.objects.select_related('feature__project', 'feature__release', 'assigned_to')

    # 3. Apply Filters
    if product_id:
        reviews_qs = reviews_qs.filter(feature__project_id=product_id)
    if release_id:
        reviews_qs = reviews_qs.filter(feature__release_id=release_id)
    if engineer_ids:
        reviews_qs = reviews_qs.filter(assigned_to_id__in=engineer_ids)
    
    if date_from:
        reviews_qs = reviews_qs.filter(created_at__date__gte=date_from)
    if date_to:
        reviews_qs = reviews_qs.filter(created_at__date__lte=date_to)

    # 4. Global Metrics (Cards)
    metrics = reviews_qs.aggregate(
        total_vulnerabilities=Sum('findings_count'),
        total_tested=Sum('tested_threats'),
        crit=Sum('finding_critical'),
        high=Sum('finding_high'),
        med=Sum('finding_medium'),
        low=Sum('finding_low'),
        info=Sum('finding_info'),
    )

    # Calculate False Positives: sum(tested_threats - findings_count) for each review
    # Explicitly calculate per record to avoid negative if findings > tested
    fp_calc = reviews_qs.values('tested_threats', 'findings_count')
    total_fp = sum(max(0, (r['tested_threats'] or 0) - (r['findings_count'] or 0)) for r in fp_calc)

    # 5. Chart Data: Categorized by Product
    product_data = reviews_qs.values('feature__project__name').annotate(
        vulnerabilities=Sum('findings_count'),
        tested=Sum('tested_threats')
    ).order_by('-vulnerabilities')
    
    product_list = []
    for p in product_data:
        p_name = p['feature__project__name']
        p_reviews = reviews_qs.filter(feature__project__name=p_name).values('tested_threats', 'findings_count')
        p_fp = sum(max(0, (r['tested_threats'] or 0) - (r['findings_count'] or 0)) for r in p_reviews)
        product_list.append({
            'name': p_name,
            'vulnerabilities': p['vulnerabilities'] or 0,
            'fp': p_fp
        })

    # 6. Chart Data: Categorized by Users (Engineers)
    user_data = reviews_qs.values('assigned_to__username').annotate(
        vulnerabilities=Sum('findings_count'),
        tested=Sum('tested_threats')
    ).exclude(assigned_to__isnull=True).order_by('-vulnerabilities')

    user_list = []
    for u in user_data:
        u_name = u['assigned_to__username']
        u_reviews = reviews_qs.filter(assigned_to__username=u_name).values('tested_threats', 'findings_count')
        u_fp = sum(max(0, (r['tested_threats'] or 0) - (r['findings_count'] or 0)) for r in u_reviews)
        user_list.append({
            'name': u_name,
            'vulnerabilities': u['vulnerabilities'] or 0,
            'fp': u_fp
        })

    # 7. Time Series Data
    time_series_raw = reviews_qs.extra(select={'day': "date(core_review.created_at)"}).values('day').annotate(
        vulnerabilities=Sum('findings_count'),
        tested=Sum('tested_threats')
    ).order_by('day')

    time_series = []
    for t in time_series_raw:
        t_day = t['day']
        t_reviews = reviews_qs.filter(created_at__date=t_day).values('tested_threats', 'findings_count')
        t_fp = sum(max(0, (r['tested_threats'] or 0) - (r['findings_count'] or 0)) for r in t_reviews)
        time_series.append({
            'date': str(t_day),
            'vulnerabilities': t['vulnerabilities'] or 0,
            'fp': t_fp
        })

    context = {
        'metrics': metrics,
        'total_fp': total_fp,
        'product_list': product_list,
        'user_list': user_list,
        'time_series': time_series,
        'products': Project.objects.filter(is_active=True),
        'releases': Release.objects.filter(is_active=True),
        'engineers': User.objects.filter(is_active=True),
        'filters': {
            'product': product_id,
            'release': release_id,
            'engineers': engineer_ids,
            'date_from': date_from,
            'date_to': date_to,
        }
    }
    return render(request, 'reports/vulnerability_dashboard.html', context)


# ============================================================================
# Release Planner View
# ============================================================================
@login_required
def release_planner(request):
    """
    Display release planning dashboard with:
    - Upcoming releases sorted by planned date
    - Remaining features for each release
    - Engineer workload and suggestions
    - Interactive drag-drop assignment
    """
    from django.db.models import Count, Q, F, Case, When, IntegerField
    
    # Get filter parameters
    product_id = request.GET.get('product', None)
    status_filter = request.GET.get('status', None)
    team_id = request.GET.get('team', None)
    category_filter = request.GET.get('category', None)
    lifecycle_filter = request.GET.get('lifecycle', None)

    # Check if team is "all" explicitly selected
    if team_id == 'all':
        team_id = None

    # 4. When this page is opened, always apply the team filter based on the current user team if no team_id is provided.
    if team_id is None and 'team' not in request.GET and hasattr(request.user, 'profile') and request.user.profile.team:
        team_id = str(request.user.profile.team.id)

    from django.utils.timezone import localtime
    today_date = localtime(timezone.now()).date()

    COMPLETED_FEATURE_STATUSES = ['approved', 'released']
    # Reviews in these states are finished work and must not count as load.
    DONE_REVIEW_STATUSES = ['approved', 'closed']
    RELEASE_LIMIT = 100

    releases_qs = Release.objects.filter(
        is_active=True,
        planned_release_date__isnull=False,
    ).select_related('project')

    # Default "upcoming" view has no date cut-off on purpose: overdue releases
    # that still have open work stay visible (fully done ones are skipped below).
    if status_filter == 'overdue':
        releases_qs = releases_qs.filter(planned_release_date__date__lt=today_date)

    if product_id:
        releases_qs = releases_qs.filter(project_id=product_id)

    if status_filter == 'completed':
        releases_qs = releases_qs.order_by('-planned_release_date')
    else:
        releases_qs = releases_qs.order_by('planned_release_date')

    # "Team involvement" is one definition used everywhere on this page and
    # in the feature-list links: the review belongs to the team OR is
    # assigned to a member of the team.
    team_review_q = Q()
    if team_id:
        team_users_ids = list(User.objects.filter(profile__team_id=team_id).values_list('id', flat=True))
        team_review_q = Q(team_id=team_id) | Q(assigned_to_id__in=team_users_ids)

    # Workload across all releases (same for every card, compute once).
    all_reviews_qs = Review.objects.filter(assigned_to__isnull=False).exclude(status__in=DONE_REVIEW_STATUSES)
    if team_id:
        all_reviews_qs = all_reviews_qs.filter(team_review_q)
    total_workload = {
        item['assigned_to']: item['total_count']
        for item in all_reviews_qs.values('assigned_to').annotate(total_count=Count('id'))
    }

    user_filter = Q(is_active=True)
    if team_id:
        user_filter &= Q(profile__team_id=team_id)
    all_users = list(User.objects.filter(user_filter).exclude(
        username__in=['AnonymousUser']
    ).order_by('first_name', 'username'))

    release_data = []

    for release in releases_qs:
        features = Feature.objects.filter(release=release)
        if team_id:
            team_feature_ids = Review.objects.filter(
                team_review_q, feature__release=release
            ).values('feature_id')
            features = features.filter(id__in=team_feature_ids)

        total_features = features.count()
        if total_features == 0:
            continue

        incomplete = features.exclude(status__in=COMPLETED_FEATURE_STATUSES)
        remaining_count = incomplete.count()
        completed_count = total_features - remaining_count

        if status_filter == 'completed':
            if remaining_count != 0:
                continue
            status_breakdown = []
            complexity_breakdown = []
        else:
            if status_filter != 'all' and remaining_count == 0:
                continue

            status_breakdown = incomplete.values('status').annotate(
                count=Count('id', distinct=True)
            ).order_by('status')

            complexity_breakdown = []
            complexities = incomplete.values('complexity').annotate(
                count=Count('id', distinct=True)
            ).order_by('complexity')
            for comp in complexities:
                comp_status = incomplete.filter(
                    complexity=comp['complexity']
                ).values('status').annotate(count=Count('id', distinct=True)).order_by('status')
                complexity_breakdown.append({
                    'complexity': comp['complexity'],
                    'count': comp['count'],
                    'statuses': list(comp_status),
                })

        engineers_query = Review.objects.filter(
            feature__release=release,
            assigned_to__isnull=False,
        ).exclude(status__in=DONE_REVIEW_STATUSES)
        if team_id:
            engineers_query = engineers_query.filter(team_review_q)

        engineers_on_release = engineers_query.values(
            'assigned_to', 'assigned_to__first_name', 'assigned_to__last_name', 'assigned_to__username'
        ).annotate(count=Count('id')).order_by('-count')

        engineer_workload_on_release = {eng['assigned_to']: eng['count'] for eng in engineers_on_release}

        suggested_engineers = []
        for user in all_users:
            total_load = total_workload.get(user.id, 0)
            suggested_engineers.append({
                'id': user.id,
                'name': user.get_full_name() or user.username,
                'username': user.username,
                'current_load': total_load,
                'load_on_this_release': engineer_workload_on_release.get(user.id, 0),
                'is_suggestion': total_load < 3,
            })
        suggested_engineers.sort(key=lambda x: x['current_load'])

        days_to_release = (localtime(release.planned_release_date).date() - today_date).days
        day_word = lambda n: 'day' if n == 1 else 'days'
        if days_to_release < 0:
            status_badge = 'danger'
            status_text = f'Overdue by {abs(days_to_release)} {day_word(abs(days_to_release))}'
        elif days_to_release == 0:
            status_badge = 'warning'
            status_text = 'Today!'
        elif days_to_release <= 7:
            status_badge = 'warning'
            status_text = f'{days_to_release} {day_word(days_to_release)}'
        else:
            status_badge = 'info'
            status_text = f'{days_to_release} {day_word(days_to_release)}'

        release_data.append({
            'release': release,
            'project': release.project,
            'total_features': total_features,
            'completed_features': completed_count,
            'remaining_features': remaining_count,
            'status_breakdown': list(status_breakdown),
            'complexity_breakdown': complexity_breakdown,
            'engineers_on_release': list(engineers_on_release),
            'suggested_engineers': suggested_engineers,
            'days_to_release': days_to_release,
            'status_badge': status_badge,
            'status_text': status_text,
            'formatted_date': localtime(release.planned_release_date).strftime('%b %d, %Y %I:%M %p'),
            'category': release.category,
            'category_display': release.get_category_display(),
            'lifecycle': release.lifecycle,
            'lifecycle_display': release.get_lifecycle_display(),
            'lifecycle_confirmed_closed': release.lifecycle_confirmed_closed,
        })

    # Each chip group is counted with every filter except its own, so picking
    # one lifecycle (or category) does not zero out the other chips.
    in_category = [r for r in release_data if not category_filter or r['category'] == category_filter]
    in_lifecycle = [r for r in release_data if not lifecycle_filter or r['lifecycle'] == lifecycle_filter]
    lifecycle_counts = {
        key: sum(1 for r in in_category if r['lifecycle'] == key)
        for key in ('open', 'in_progress', 'closed')
    }
    category_counts = {
        key: sum(1 for r in in_lifecycle if r['category'] == key)
        for key in ('major', 'minor', 'hotfix', 'internal')
    }
    release_data = [
        r for r in in_category if not lifecycle_filter or r['lifecycle'] == lifecycle_filter
    ][:RELEASE_LIMIT]

    # Get all projects for filter dropdown
    products = Project.objects.filter(is_active=True).order_by('name')

    # Get all teams for filter dropdown
    teams = Team.objects.filter(is_active=True).order_by('name')

    from core.models import RELEASE_CATEGORY_CHOICES, RELEASE_LIFECYCLE_CHOICES

    context = {
        'release_data': release_data,
        'products': products,
        'teams': teams,
        'filter_product': product_id,
        'filter_status': status_filter,
        'filter_team': team_id,
        'filter_category': category_filter,
        'filter_lifecycle': lifecycle_filter,
        'category_choices': RELEASE_CATEGORY_CHOICES,
        'lifecycle_choices': RELEASE_LIFECYCLE_CHOICES,
        'total_releases': len(release_data),
        'total_completed_features': sum(r['completed_features'] for r in release_data),
        'total_remaining_features': sum(r['remaining_features'] for r in release_data),
        # Lifecycle breakdown across the currently filtered release set.
        # Reflects whatever the user has filtered (product / category /
        # team / status / lifecycle) so the chips stay in sync with
        # the cards shown below.
        'lifecycle_counts': lifecycle_counts,
        # Category breakdown across the currently filtered release set.
        'category_counts': category_counts,
    }
    
    return render(request, 'releases/release_planner.html', context)


# ============================================================================
# Release Management Views
# ============================================================================

class ReleaseListView(LoginRequiredMixin, ListView):
    """View for managing all releases with filtering"""
    model = Release
    template_name = 'releases/release_manager.html'
    context_object_name = 'releases'
    
    def dispatch(self, request, *args, **kwargs):
        # Access restricted to team leads, admins, or superusers
        if not (request.user.is_superuser or 
                (hasattr(request.user, 'profile') and request.user.profile.role in ['admin', 'team_lead'])):
            return HttpResponseForbidden("You do not have permission to access the Release Manager.")
        return super().dispatch(request, *args, **kwargs)

    def get_queryset(self):
        queryset = Release.objects.all().select_related('project').order_by('-planned_release_date', 'project__name')
        product_id = self.request.GET.get('product')
        if product_id:
            queryset = queryset.filter(project_id=product_id)
        # Filter by release category (major / minor / hotfix / internal)
        category = self.request.GET.get('category')
        if category:
            queryset = queryset.filter(category=category)
        # Filter by lifecycle (open / in_progress / closed)
        lifecycle = self.request.GET.get('lifecycle')
        if lifecycle:
            queryset = queryset.filter(lifecycle=lifecycle)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['products'] = Project.objects.filter(is_active=True).order_by('name')
        context['filter_product'] = self.request.GET.get('product', '')
        context['filter_category'] = self.request.GET.get('category', '')
        context['filter_lifecycle'] = self.request.GET.get('lifecycle', '')
        from core.models import RELEASE_CATEGORY_CHOICES, RELEASE_LIFECYCLE_CHOICES
        context['category_choices'] = RELEASE_CATEGORY_CHOICES
        context['lifecycle_choices'] = RELEASE_LIFECYCLE_CHOICES
        return context


class ReleaseCreateView(LoginRequiredMixin, CreateView):
    """View to create a new release"""
    model = Release
    form_class = ReleaseForm
    template_name = 'releases/release_form.html'
    success_url = reverse_lazy('web:release-list')

    def dispatch(self, request, *args, **kwargs):
        # Access restricted to team leads, admins, or superusers
        if not (request.user.is_superuser or 
                (hasattr(request.user, 'profile') and request.user.profile.role in ['admin', 'team_lead'])):
            return HttpResponseForbidden("You do not have permission to create releases.")
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        messages.success(self.request, f"Release {form.cleaned_data['version']} created successfully.")
        return super().form_valid(form)


class ReleaseUpdateView(LoginRequiredMixin, UpdateView):
    """View to update an existing release"""
    model = Release
    form_class = ReleaseForm
    template_name = 'releases/release_form.html'
    success_url = reverse_lazy('web:release-list')

    def dispatch(self, request, *args, **kwargs):
        # Access restricted to team leads, admins, or superusers
        if not (request.user.is_superuser or 
                (hasattr(request.user, 'profile') and request.user.profile.role in ['admin', 'team_lead'])):
            return HttpResponseForbidden("You do not have permission to edit releases.")
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        messages.success(self.request, f"Release {form.instance.version} updated successfully.")
        return super().form_valid(form)


class ReleaseDeleteView(LoginRequiredMixin, DeleteView):
    """View to delete a release"""
    model = Release
    template_name = 'releases/release_confirm_delete.html'
    success_url = reverse_lazy('web:release-list')

    def dispatch(self, request, *args, **kwargs):
        # Access restricted to team leads, admins, or superusers
        if not (request.user.is_superuser or
                (hasattr(request.user, 'profile') and request.user.profile.role in ['admin', 'team_lead'])):
            return HttpResponseForbidden("You do not have permission to delete releases.")
        return super().dispatch(request, *args, **kwargs)

    def delete(self, request, *args, **kwargs):
        release = self.get_object()
        messages.success(self.request, f"Release {release.version} for {release.project.name} deleted.")
        return super().delete(request, *args, **kwargs)


@login_required
def release_reopen(request, pk):
    """
    Manually re-open a confirmed-closed release so the auto-derivation
    signal can take over again (e.g. when a new feature is added later).
    """
    if not (request.user.is_superuser or
            (hasattr(request.user, 'profile') and request.user.profile.role in ['admin', 'team_lead'])):
        return HttpResponseForbidden("You do not have permission to reopen releases.")

    release = get_object_or_404(Release, pk=pk)
    if request.method == 'POST':
        release.reopen(user=request.user)
        messages.success(
            request,
            f"Release v{release.version} reopened. The auto-lifecycle "
            "signal will manage it again from now on.",
        )
        return redirect('web:release-update', pk=release.pk)
    return redirect('web:release-update', pk=release.pk)


@login_required
def release_confirm_close(request, pk):
    """
    Lock a release as confirmed-closed. Once confirmed, the release
    will not auto-reopen when a new feature is added later.
    """
    if not (request.user.is_superuser or
            (hasattr(request.user, 'profile') and request.user.profile.role in ['admin', 'team_lead'])):
        return HttpResponseForbidden("You do not have permission to confirm-close releases.")

    release = get_object_or_404(Release, pk=pk)
    if request.method == 'POST':
        Release.objects.filter(pk=release.pk).update(
            lifecycle='closed',
            lifecycle_confirmed_closed=True,
        )
        messages.success(
            request,
            f"Release v{release.version} confirmed-closed. It will "
            "not auto-reopen if a new feature is added later.",
        )
        return redirect('web:release-update', pk=release.pk)
    return redirect('web:release-update', pk=release.pk)


# ============================================================================
# Scan Reports & Findings Views (Task 4 - Web UI)
# ============================================================================
#
# Permission policy decision: reuse the existing `core.view_feature` /
# `core.add_feature` / `core.change_feature` / `core.delete_feature`
# permission codes for scan-reports & findings views. This mirrors the way
# other portal modules (reviews, documents) gate access on their parent
# feature. Per-model ScanReport/Finding permissions will be added in
# Task 5 polish phase along with bulk operations.


class ScanReportListView(LoginRequiredMixin, PermissionRequiredMixin, ListView):
    """List ScanReports for a single Feature with filters and pagination.

    Route: `/features/<uuid:feature_uuid>/scan-reports/`
    Filters by status (open/in_review/resolved/archived), scan_date range,
    and created_by user. Paginated by 10 reports per page.
    """

    model = ScanReport
    template_name = 'scan_reports/scanreport_list.html'
    context_object_name = 'scan_reports'
    paginate_by = 10
    permission_required = 'core.view_feature'
    raise_exception = True

    def get_feature(self):
        if not getattr(self, '_feature', None):
            self._feature = get_object_or_404(Feature, id=self.kwargs['feature_uuid'])
        return self._feature

    def get_queryset(self):
        feature = self.get_feature()
        qs = ScanReport.objects.filter(feature=feature).select_related(
            'created_by', 'feature'
        ).annotate(finding_count=Count('findings'))

        status = self.request.GET.get('status', '').strip()
        if status:
            qs = qs.filter(status=status)

        date_from = self.request.GET.get('scan_date_from', '').strip()
        if date_from:
            qs = qs.filter(scan_date__date__gte=date_from)

        date_to = self.request.GET.get('scan_date_to', '').strip()
        if date_to:
            qs = qs.filter(scan_date__date__lte=date_to)

        created_by = self.request.GET.get('created_by', '').strip()
        if created_by:
            qs = qs.filter(created_by_id=created_by)

        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['feature'] = self.get_feature()
        context['status_filter'] = self.request.GET.get('status', '')
        context['scan_date_from'] = self.request.GET.get('scan_date_from', '')
        context['scan_date_to'] = self.request.GET.get('scan_date_to', '')
        context['created_by_filter'] = self.request.GET.get('created_by', '')
        context['status_choices'] = ScanReport._meta.get_field('status').choices
        context['users'] = User.objects.filter(is_active=True).order_by(
            'first_name', 'last_name', 'username'
        )
        return context


class ScanReportDetailView(LoginRequiredMixin, PermissionRequiredMixin, DetailView):
    """Show a single ScanReport with its Findings list, status distribution,
    and filters.

    Route: `/scan-reports/<uuid:pk>/`

    Calculates a per-status percentage distribution of findings so the
    template can render a status bar. Findings can be filtered by severity,
    status, and assigned_to.
    """

    model = ScanReport
    template_name = 'scan_reports/scanreport_detail.html'
    context_object_name = 'scan_report'
    permission_required = 'core.view_feature'
    raise_exception = True

    # Default findings-per-page; overridable via ?per_page= GET param.
    DEFAULT_FINDINGS_PER_PAGE = 10
    ALLOWED_PER_PAGE = [10, 25, 50, 100]

    def get_queryset(self):
        return ScanReport.objects.select_related('feature', 'created_by')

    def get_filtered_findings(self, scan_report):
        """Return the (filtered) findings queryset for ``scan_report``.

        Honours severity/status/assigned_to GET filters. Each filter
        supports multiple values (the form sends the same parameter
        multiple times when several options are selected); we use
        ``__in`` to AND-OR within a single filter and AND across filters.

        The special value ``__unassigned__`` for ``assigned_to`` is
        translated to ``assigned_to__isnull=True``; all other values
        are treated as user IDs.
        """
        findings_qs = Finding.objects.filter(scan_report=scan_report).select_related(
            'assigned_to', 'created_by'
        ).order_by('-created_at')

        severity_values = [v for v in self.request.GET.getlist('severity') if v]
        if severity_values:
            findings_qs = findings_qs.filter(severity__in=severity_values)

        status_values = [v for v in self.request.GET.getlist('status') if v]
        if status_values:
            findings_qs = findings_qs.filter(status__in=status_values)

        assigned_to_values = [v for v in self.request.GET.getlist('assigned_to') if v]
        if assigned_to_values:
            include_unassigned = '__unassigned__' in assigned_to_values
            user_ids = [v for v in assigned_to_values if v != '__unassigned__']
            if include_unassigned and user_ids:
                findings_qs = findings_qs.filter(
                    Q(assigned_to_id__in=user_ids) | Q(assigned_to__isnull=True)
                )
            elif include_unassigned:
                findings_qs = findings_qs.filter(assigned_to__isnull=True)
            elif user_ids:
                findings_qs = findings_qs.filter(assigned_to_id__in=user_ids)

        return findings_qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        scan_report = self.get_object()

        findings_qs = self.get_filtered_findings(scan_report)

        # ---- Pagination (with user-selectable per_page, including "All") ----
        per_page_raw = self.request.GET.get('per_page', str(self.DEFAULT_FINDINGS_PER_PAGE)).strip()
        show_all = per_page_raw.lower() == 'all'
        try:
            per_page = int(per_page_raw) if not show_all else self.DEFAULT_FINDINGS_PER_PAGE
        except ValueError:
            per_page = self.DEFAULT_FINDINGS_PER_PAGE
        if per_page not in self.ALLOWED_PER_PAGE:
            per_page = self.DEFAULT_FINDINGS_PER_PAGE

        paginator = Paginator(findings_qs, per_page if not show_all else findings_qs.count() or 1)
        page_number = self.request.GET.get('page', '1')
        page_obj = paginator.get_page(page_number)
        findings_list = page_obj.object_list if not show_all else list(findings_qs)
        # Annotate each finding with whether it has already been sent to
        # DefectDojo. The bulk-action UI uses this flag so it can:
        #   * hide / disable the button when every selected row is already
        #     imported;
        #   * show a clear "some findings are already sent" warning so the
        #     user is prompted before a re-import.
        finding_ids = [f.id for f in findings_list]
        existing_imports = set(
            DefectDojoFindingImport.objects.filter(
                finding_id__in=finding_ids, status='imported'
            ).values_list('finding_id', flat=True)
        )
        for finding in findings_list:
            finding.is_defectdojo_imported = finding.id in existing_imports
        context['findings'] = findings_list
        context['findings_count'] = findings_qs.count()
        context['defectdojo_imported_count'] = len(existing_imports)
        context['page_obj'] = page_obj
        context['paginator'] = paginator
        context['is_paginated'] = (not show_all) and paginator.num_pages > 1
        context['per_page'] = 'all' if show_all else per_page
        context['allowed_per_page'] = self.ALLOWED_PER_PAGE

        context['feature'] = scan_report.feature
        context['severity_choices'] = Finding._meta.get_field('severity').choices
        context['status_choices'] = Finding._meta.get_field('status').choices
        context['users'] = User.objects.filter(is_active=True).order_by(
            'first_name', 'last_name', 'username'
        )
        # Multi-value filters — each is a list of selected option values.
        # The template iterates over them to mark <option> as selected and
        # to build pagination URLs that preserve all selected values.
        context['severity_filter'] = [
            v for v in self.request.GET.getlist('severity') if v
        ]
        context['status_filter'] = [
            v for v in self.request.GET.getlist('status') if v
        ]
        context['assigned_to_filter'] = [
            v for v in self.request.GET.getlist('assigned_to') if v
        ]

        # Status percentage distribution for the status bar — reflects ALL
        # findings in the report, NOT the filtered/page subset, so the bar
        # always shows the true status distribution.
        #
        # The DB status code is normalized into a CSS-safe slug (lowercase,
        # hyphens → underscores, spaces → underscores) so it can be used as
        # a `status-segment-{slug}` CSS class. e.g.
        #   "In-Progress"     -> "in_progress"
        #   "False positive"  -> "false_positive"
        #   "Dev team pending"-> "dev_team_pending"
        #
        # We also embed a `color` (background) and `text_color` so the bar is
        # colored even if the static CSS file fails to load.
        total = Finding.objects.filter(scan_report=scan_report).count()

        def _css_slug(code: str) -> str:
            return code.strip().lower().replace('-', '_').replace(' ', '_')

        # Maps CSS slug -> (background color, text color)
        _STATUS_COLORS = {
            'open':              ('#dc3545', '#ffffff'),  # red
            'in_progress':       ('#fd7e14', '#ffffff'),  # orange
            'review':            ('#6f42c1', '#ffffff'),  # purple
            'fixed':             ('#198754', '#ffffff'),  # green
            'false_positive':    ('#ffc107', '#212529'),  # yellow
            'dev_team_pending':  ('#0d6efd', '#ffffff'),  # blue
        }

        distribution = {}
        for code, label in Finding._meta.get_field('status').choices:
            count = Finding.objects.filter(
                scan_report=scan_report, status=code
            ).count()
            pct = round((count / total * 100), 1) if total > 0 else 0
            slug = _css_slug(code)
            bg, fg = _STATUS_COLORS.get(slug, ('#6c757d', '#ffffff'))
            distribution[code] = {
                'label': label,
                'code': code,
                'slug': slug,
                'count': count,
                'percentage': pct,
                'color': bg,
                'text_color': fg,
            }
        context['status_distribution'] = distribution
        context['findings_total'] = total
        context['findings_filtered_count'] = findings_qs.count()

        # ------------------------------------------------------------------
        # JSON import results + errors
        # ------------------------------------------------------------------
        # The bulk-JSON-import view (``ScanReportImportJsonView``) stashes
        # its outcome in ``self.request.session`` because the payloads can
        # be large (a 100-row import with schema errors would produce a
        # 20KB+ URL if passed via query string). The view clears the
        # session key on read so the panel only renders on the request
        # that follows the import.
        #
        # We intentionally do NOT pop the keys in middleware — only
        # here, when the ScanReportDetailView has decided to render
        # them, so a different view in the same request doesn't drop
        # the import results on the floor.
        import_errors = self.request.session.pop('last_import_errors', None)
        if (
            import_errors
            and import_errors.get('scan_report_id') == str(scan_report.id)
        ):
            errors_list = import_errors.get('errors') or []
            # Group by row_index so the template can render a single
            # collapse block per row.
            grouped: Dict[Any, List[Any]] = {}
            for err in errors_list:
                grouped.setdefault(err.get('row_index'), []).append(err)
            context['import_errors'] = grouped
            context['import_errors_count'] = len(errors_list)
        else:
            context['import_errors'] = None
            context['import_errors_count'] = 0

        import_results = self.request.session.pop('last_import_results', None)
        if (
            import_results
            and import_results.get('scan_report_id') == str(scan_report.id)
        ):
            context['import_results'] = import_results
        else:
            context['import_results'] = None

        return context


class ScanReportCreateView(LoginRequiredMixin, PermissionRequiredMixin, CreateView):
    """Create a ScanReport for a Feature.

    Route: `/features/<uuid:feature_uuid>/scan-reports/create/`
    The feature FK and created_by are auto-set from the URL kwarg and the
    logged-in user respectively.
    """

    model = ScanReport
    form_class = ScanReportForm
    template_name = 'scan_reports/scanreport_form.html'
    permission_required = 'core.add_feature'
    raise_exception = True

    def get_feature(self):
        if not getattr(self, '_feature', None):
            self._feature = get_object_or_404(Feature, id=self.kwargs['feature_uuid'])
        return self._feature

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['feature'] = self.get_feature()
        return context

    def form_valid(self, form):
        form.instance.feature = self.get_feature()
        form.instance.created_by = self.request.user
        messages.success(self.request, f"Scan report \"{form.instance.name}\" created successfully.")
        return super().form_valid(form)

    def get_success_url(self):
        return reverse_lazy('web:scanreport-detail', kwargs={'pk': self.object.pk})


class ScanReportUpdateView(LoginRequiredMixin, PermissionRequiredMixin, UpdateView):
    """Edit an existing ScanReport's metadata.

    Route: `/scan-reports/<uuid:pk>/edit/`
    """

    model = ScanReport
    form_class = ScanReportForm
    template_name = 'scan_reports/scanreport_form.html'
    permission_required = 'core.change_feature'
    raise_exception = True

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['feature'] = self.get_object().feature
        return context

    def form_valid(self, form):
        messages.success(self.request, f"Scan report \"{form.instance.name}\" updated successfully.")
        return super().form_valid(form)

    def get_success_url(self):
        return reverse_lazy('web:scanreport-detail', kwargs={'pk': self.object.pk})


class ScanReportDeleteView(LoginRequiredMixin, PermissionRequiredMixin, DeleteView):
    """Delete a ScanReport and cascade its findings + media folder.

    Route: `/scan-reports/<uuid:pk>/delete/`
    """

    model = ScanReport
    template_name = 'scan_reports/scanreport_confirm_delete.html'
    permission_required = 'core.delete_feature'
    raise_exception = True

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['feature'] = self.get_object().feature
        return context

    def get_success_url(self):
        return reverse_lazy(
            'web:scanreport-list',
            kwargs={'feature_uuid': self.get_object().feature_id}
        )

    def delete(self, request, *args, **kwargs):
        obj = self.get_object()
        msg = f"Scan report \"{obj.name}\" deleted (findings + media removed)."
        messages.success(request, msg)
        return super().delete(request, *args, **kwargs)


class FindingDetailView(LoginRequiredMixin, PermissionRequiredMixin, DetailView):
    """Show a single Finding with audit history and image gallery.

    Route: `/findings/<uuid:pk>/`
    Lists all images stored under
    `media/findings/{feature}/{report}/{finding}/images/`.
    """

    model = Finding
    template_name = 'scan_reports/finding_detail.html'
    context_object_name = 'finding'
    permission_required = 'core.view_feature'
    raise_exception = True

    def get_queryset(self):
        return Finding.objects.select_related(
            'scan_report__feature', 'scan_report', 'assigned_to', 'created_by'
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        finding = self.get_object()
        sr = finding.scan_report

        context['scan_report'] = sr
        context['feature'] = sr.feature
        history_qs = finding.history.all().order_by('-history_date')
        context['history'] = history_qs

        # ------------------------------------------------------------------
        # Find the most recent historical record where the ``status`` field
        # was changed so the detail page can show "Updated by {user}" next
        # to the current status. We walk the history (newest first) and
        # compare each record against its predecessor. The first record
        # that differs in the ``status`` column is the one that produced
        # the value currently displayed. When ``status`` was never changed
        # after creation the creation event is treated as the first set.
        # ------------------------------------------------------------------
        status_update_record = None
        try:
            records = list(history_qs)
            for record in records:
                prev = record.prev_record
                if prev is None:
                    # Creation record — ``status`` was set when the row
                    # was first inserted, so this is the earliest change.
                    if getattr(record, 'status', None):
                        status_update_record = record
                    break
                if prev.status != record.status:
                    status_update_record = record
                    break
        except Exception as exc:
            logger.warning(
                f"FindingDetailView: failed to compute status history for "
                f"{finding.id}: {exc}"
            )

        context['status_last_updated_by'] = (
            status_update_record.history_user if status_update_record else None
        )
        context['status_last_updated_at'] = (
            status_update_record.history_date if status_update_record else None
        )

        # Image gallery from media folder (graceful when folder absent)
        try:
            context['images'] = list_finding_images(
                sr.feature_id, sr.id, finding.id
            )
        except Exception as exc:
            logger.warning(f"FindingDetailView: failed to list images for {finding.id}: {exc}")
            context['images'] = []

        # DefectDojo import state — used by the manual "Send to DefectDojo"
        # button and the consent prompt on the page.
        defectdojo_import = DefectDojoFindingImport.objects.filter(
            finding=finding, status='imported'
        ).first()
        context['defectdojo_import'] = defectdojo_import
        context['is_defectdojo_imported'] = bool(defectdojo_import)
        context['can_trigger_defectdojo'] = finding.status in (
            'Open', 'In-Progress', 'Review', 'Dev team pending',
            'Fixed', 'Risk Acceptance', 'False positive',
        )

        # Inline update form context
        context['status_choices'] = Finding._meta.get_field('status').choices
        context['vulnerability_type_choices'] = VULNERABILITY_TYPE_CHOICES
        context['users'] = User.objects.filter(is_active=True).order_by(
            'first_name', 'last_name', 'username'
        )

        # ------------------------------------------------------------------
        # Comments thread
        # ------------------------------------------------------------------
        # Order ascending so the conversation reads top-to-bottom; the
        # newest comment is at the bottom (most forums/discussion tools use
        # this pattern).
        context['comments'] = (
            finding.comments.select_related('author')
            .order_by('created_at')
        )
        context['comments_count'] = finding.comments.count()
        # Pre-compute the delete flag per comment so the template can
        # hide the Delete button for users who aren't allowed to delete
        # the comment. The model method is the single source of truth
        # for the authorization policy.
        current_user = self.request.user
        for c in context['comments']:
            c.user_can_delete = c.can_be_deleted_by(current_user)
        # Provide a fresh form instance for the inline "add comment" widget.
        # Using a separate context key (instead of the form's default `form`)
        # keeps the name explicit and avoids clashing with other forms.
        context['comment_form'] = FindingCommentForm()

        return context


# ============================================================================
# Finding Comments — collaboration thread
# ============================================================================
@login_required
@require_http_methods(["POST"])
def finding_add_comment(request, pk):
    """
    Post a new comment on a Finding.

    Route: POST /findings/<uuid:pk>/comments/add/

    The author is always stamped from ``request.user`` (never trusted from
    the form payload) to prevent comment spoofing. After a successful post
    the user is redirected back to the finding detail page (with an
    anchor pointing at the new comment for visibility).
    """
    finding = get_object_or_404(Finding, pk=pk)

    # Lightweight authorization — anyone with view permission on the parent
    # feature can comment (consistent with the rest of the web UI).
    if not request.user.has_perm('core.view_feature'):
        return HttpResponseForbidden(
            'You do not have permission to comment on this finding.'
        )

    form = FindingCommentForm(request.POST)
    if not form.is_valid():
        # Re-render the parent detail page with the inline form errors
        # so the user can correct and resubmit without losing context.
        messages.error(
            request,
            'Could not post comment: ' +
            '; '.join(form.errors.get('body', ['Invalid input.']))
        )
        return redirect('web:finding-detail', pk=str(finding.id))

    comment = form.save(commit=False)
    comment.finding = finding
    comment.author = request.user
    comment.save()

    messages.success(request, 'Comment posted.')
    logger.info(
        f"Finding comment added: finding={finding.id} "
        f"author={request.user.username}"
    )
    # Redirect with an anchor so the user's eye is drawn to the new comment.
    return redirect(
        reverse('web:finding-detail', kwargs={'pk': str(finding.id)}) +
        f'#finding-comment-{comment.id}'
    )


@login_required
@require_http_methods(["POST"])
def finding_delete_comment(request, finding_pk, comment_pk):
    """
    Delete a comment from a Finding.

    Route: POST /findings/<uuid:finding_pk>/comments/<uuid:comment_pk>/delete/

    Authorization rules are centralized on the model via
    ``FindingComment.can_be_deleted_by`` so the template and view never
    drift apart:
      * Only the comment's author can delete their own comment. There
        is intentionally no admin/staff override — every user (no
        matter their role) can only ever delete a comment they posted
        themselves, so the Delete button is hidden on other users'
        comments.
    No edit endpoint is exposed: comments are immutable once posted,
    which matches the product requirement that other users must not be
    able to edit a comment they did not author.
    """
    finding = get_object_or_404(Finding, pk=finding_pk)
    comment = get_object_or_404(
        FindingComment, pk=comment_pk, finding=finding
    )

    if not comment.can_be_deleted_by(request.user):
        return HttpResponseForbidden(
            'You can only delete your own comments.'
        )

    comment.delete()
    messages.success(request, 'Comment deleted.')
    logger.info(
        f"Finding comment deleted: finding={finding.id} "
        f"comment={comment_pk} by={request.user.username}"
    )
    return redirect('web:finding-detail', pk=str(finding.id))


# ============================================================================
# Bulk JSON Import — automated findings creation
# ============================================================================
#
# A SAST scanner produces a JSON file (validated against
# ``Docs/findings/schema.json``) describing every finding it discovered
# for a given scan. The user uploads that file to the scan report
# detail page; we validate the JSON, skip any findings whose
# ``(title, description)`` pair already exists in the report, and
# create one Finding row per remaining record.
#
# Two views are provided:
#
#   * ``ScanReportImportJsonView``   GET   -> renders the upload form
#                                    POST  -> validates and imports
#   * ``ScanReportImportJsonErrorsView`` GET -> renders the inline error
#                                              panel for a previous
#                                              failed import. The
#                                              errors are passed via
#                                              the URL (JSON-encoded)
#                                              so the back-button
#                                              flow still works
#                                              without server-side
#                                              state.
#
# The view intentionally does NOT use the model ``clean()`` machinery
# for the rows it creates — the SAST tool's output is a valid starting
# point and ``vulnerability_type`` (a required model field) is
# deliberately left empty so the engineer can fill it in on edit.

import json as _json
from django.http import HttpResponseRedirect
from django.urls import reverse
from .utils.finding_importer import (
    FindingSchemaValidator,
    create_findings_from_parsed,
    find_duplicate_titles,
    parse_and_validate_json,
)


# Maximum size for an uploaded JSON file (10 MB). Larger files almost
# always indicate a misconfigured scanner — the per-finding file size
# is bounded by the description / exploit scenario length, so 10 MB is
# already very generous (a typical scan has < 200 findings and each
# is < 50 KB).
IMPORT_MAX_BYTES = 10 * 1024 * 1024


class ScanReportImportJsonView(LoginRequiredMixin, PermissionRequiredMixin, View):
    """
    Upload + import a findings JSON file for a single ScanReport.

    Routes:
      - GET  ``/scan-reports/<uuid:pk>/import-json/``
        Renders the upload form on the scan report detail page
        (it is rendered inline, but this URL exists for direct
        linking and bookmarking).
      - POST ``/scan-reports/<uuid:pk>/import-json/``
        Validates the uploaded file and creates one Finding per
        record. On a validation error the view re-renders the
        scan report detail page with an ``import_errors`` block at
        the top showing every row + field that failed.

    Permission: ``core.add_feature`` (consistent with the manual
    FindingCreateView).
    """
    permission_required = 'core.add_feature'
    raise_exception = True

    def get(self, request, pk):
        scan_report = get_object_or_404(ScanReport, pk=pk)
        return render(
            request,
            'scan_reports/scanreport_import_json.html',
            {
                'scan_report': scan_report,
                'feature': scan_report.feature,
            },
        )

    def post(self, request, pk):
        scan_report = get_object_or_404(ScanReport, pk=pk)

        uploaded = request.FILES.get('findings_file')
        if not uploaded:
            messages.error(
                request,
                'No file was uploaded. Please choose a JSON file '
                'produced by your SAST scanner.'
            )
            return self._redirect_with_errors(
                request, scan_report,
                import_errors=[{
                    'path': '/$',
                    'message': 'No file uploaded.',
                    'row_index': None,
                }],
            )

        # Reject obviously empty / oversized files before trying to
        # parse them — the file size limit also keeps us safe from
        # zip-bomb style JSON payloads.
        if uploaded.size == 0:
            messages.error(request, 'The uploaded file is empty.')
            return self._redirect_with_errors(
                request, scan_report,
                import_errors=[{
                    'path': '/$',
                    'message': 'The uploaded file is empty.',
                    'row_index': None,
                }],
            )
        if uploaded.size > IMPORT_MAX_BYTES:
            messages.error(
                request,
                f'The uploaded file is too large '
                f'({uploaded.size} bytes; maximum is {IMPORT_MAX_BYTES}).'
            )
            return self._redirect_with_errors(
                request, scan_report,
                import_errors=[{
                    'path': '/$',
                    'message': (
                        f'File too large ({uploaded.size} bytes; '
                        f'maximum is {IMPORT_MAX_BYTES}).'
                    ),
                    'row_index': None,
                }],
            )

        # Read and decode the file. ``utf-8-sig`` strips a BOM if the
        # scanner emitted one (common for tools running on Windows).
        try:
            raw_bytes = uploaded.read()
        except OSError as exc:
            messages.error(request, f'Could not read the uploaded file: {exc}')
            return self._redirect_with_errors(
                request, scan_report,
                import_errors=[{
                    'path': '/$',
                    'message': f'Could not read the uploaded file: {exc}',
                    'row_index': None,
                }],
            )

        try:
            text = raw_bytes.decode('utf-8-sig')
        except UnicodeDecodeError as exc:
            messages.error(
                request,
                'The uploaded file is not valid UTF-8. '
                'Please export the JSON as UTF-8 and try again.'
            )
            return self._redirect_with_errors(
                request, scan_report,
                import_errors=[{
                    'path': '/$',
                    'message': f'File is not valid UTF-8: {exc}',
                    'row_index': None,
                }],
            )

        try:
            payload = _json.loads(text)
        except _json.JSONDecodeError as exc:
            messages.error(
                request,
                f'The uploaded file is not valid JSON: {exc}'
            )
            return self._redirect_with_errors(
                request, scan_report,
                import_errors=[{
                    'path': '/$',
                    'message': f'JSON parse error: {exc}',
                    'row_index': None,
                }],
            )

        # ---- Schema validation ----------------------------------
        schema_errors, parsed = parse_and_validate_json(payload)
        if schema_errors:
            # Group errors by row for a friendlier summary.
            error_dicts = [err.to_dict() for err in schema_errors]
            count = len(schema_errors)
            messages.error(
                request,
                f'JSON validation failed: {count} error(s) found. '
                'See the panel below for details.'
            )
            return self._redirect_with_errors(
                request, scan_report,
                import_errors=error_dicts,
            )

        if not parsed:
            messages.warning(
                request,
                'The JSON file is valid but contains no findings.'
            )
            return redirect(
                'web:scanreport-detail', pk=str(scan_report.id)
            )

        # ---- Duplicate detection -------------------------------
        # A finding is a duplicate when its ``(title, description)``
        # pair already exists in the scan report. We capture the
        # duplicate list BEFORE we delete the duplicates from
        # ``parsed`` so the summary can show the skipped rows.
        dup_map = find_duplicate_titles(scan_report.id, parsed)
        duplicates = [
            (parsed[idx], existing_id)
            for idx, existing_id in dup_map.items()
        ]
        to_create = [pf for pf in parsed if pf.index not in dup_map]

        # ---- Persist --------------------------------------------
        with transaction.atomic():
            results = create_findings_from_parsed(
                scan_report_id=scan_report.id,
                parsed=to_create,
                user=request.user,
            )

        created_count = sum(1 for r in results if r.status == 'created')
        error_count = sum(1 for r in results if r.status == 'error')

        if created_count:
            messages.success(
                request,
                f'Successfully imported {created_count} finding(s).'
            )
        if duplicates:
            dup_titles = ', '.join(
                f'"{pf.title}"' for pf, _ in duplicates[:3]
            )
            if len(duplicates) > 3:
                dup_titles += f' (+{len(duplicates) - 3} more)'
            messages.info(
                request,
                f'Skipped {len(duplicates)} duplicate finding(s) that '
                f'already exist in this report: {dup_titles}.'
            )
        if error_count:
            messages.warning(
                request,
                f'{error_count} finding(s) could not be created. '
                'Check the server logs for details.'
            )

        logger.info(
            "Findings JSON import: scan_report=%s user=%s "
            "uploaded=%d created=%d duplicates=%d errors=%d",
            scan_report.id, request.user.username,
            len(parsed), created_count, len(duplicates), error_count,
        )

        # Attach the per-row result table to the session for the
        # detail page to render on the next request.
        request.session['last_import_results'] = {
            'scan_report_id': str(scan_report.id),
            'created': [r._asdict() for r in results if r.status == 'created'],
            'duplicates': [
                {'index': pf.index, 'title': pf.title, 'existing_id': str(eid)}
                for pf, eid in duplicates
            ],
        }

        return redirect('web:scanreport-detail', pk=str(scan_report.id))

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _redirect_with_errors(self, request, scan_report, import_errors):
        """
        Re-render the scan report detail page with the validation
        error panel.

        We pass the errors through the session (rather than as a
        query string) because the JSON can be large — a 100-finding
        payload with a missing ``description`` field on every row
        would otherwise produce a 20 KB URL that browsers may
        truncate. The session is cleared after the detail page reads
        it so subsequent navigations don't re-show stale errors.
        """
        request.session['last_import_errors'] = {
            'scan_report_id': str(scan_report.id),
            'errors': import_errors,
        }
        return redirect('web:scanreport-detail', pk=str(scan_report.id))


class FindingCreateView(LoginRequiredMixin, PermissionRequiredMixin, CreateView):
    """Create a Finding under an existing ScanReport.

    Route: `/scan-reports/<uuid:scan_report_uuid>/findings/create/`
    The scan_report FK is set from the URL kwarg; created_by is set to
    request.user. The media folder hierarchy is created (idempotent) so
    images can be uploaded immediately after creation.
    """

    model = Finding
    form_class = FindingForm
    template_name = 'scan_reports/finding_form.html'
    permission_required = 'core.add_feature'
    raise_exception = True

    def get_scan_report(self):
        if not getattr(self, '_scan_report', None):
            self._scan_report = get_object_or_404(
                ScanReport, id=self.kwargs['scan_report_uuid']
            )
        return self._scan_report

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        sr = self.get_scan_report()
        context['scan_report'] = sr
        context['feature'] = sr.feature
        context['images'] = []
        # Until the Finding row is saved there's no UUID, so the staged
        # image upload hook is used. The JS reads `scan_report_uuid` to
        # route uploads to the staging endpoint and will later be
        # rewritten to permanent URLs on save.
        context['finding_uuid'] = None
        context['scan_report_uuid'] = str(sr.id)
        return context

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        # Pass the current user so FindingForm.save() can move any
        # staged images from the user's staging area into the new
        # finding's permanent media folder.
        kwargs['current_user'] = self.request.user
        return kwargs

    def form_valid(self, form):
        sr = self.get_scan_report()
        form.instance.scan_report = sr
        form.instance.created_by = self.request.user
        response = super().form_valid(form)

        # Pre-create the media folder hierarchy so uploads work immediately
        # after acknowledgement.
        try:
            create_finding_media_folder(sr.feature_id, sr.id, self.object.id)
        except Exception as exc:
            logger.warning(
                f"FindingCreateView: failed to create media folder for "
                f"{self.object.id}: {exc}"
            )

        messages.success(self.request, f"Finding \"{form.instance.title}\" created successfully.")
        return response

    def get_success_url(self):
        return reverse_lazy('web:finding-detail', kwargs={'pk': self.object.pk})


class FindingUpdateView(LoginRequiredMixin, PermissionRequiredMixin, UpdateView):
    """Edit a Finding. Used by the rich text fields (issue details, dev team
    justification, appsec validation) as well as metadata fields.

    Route: `/findings/<uuid:pk>/edit/`
    """

    model = Finding
    form_class = FindingForm
    template_name = 'scan_reports/finding_form.html'
    permission_required = 'core.change_feature'
    raise_exception = True

    def get_queryset(self):
        return Finding.objects.select_related('scan_report__feature', 'scan_report')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        finding = self.get_object()
        sr = finding.scan_report
        context['scan_report'] = sr
        context['feature'] = sr.feature
        context['finding_uuid'] = str(finding.id)
        context['scan_report_uuid'] = str(sr.id)
        try:
            context['images'] = list_finding_images(sr.feature_id, sr.id, finding.id)
        except Exception as exc:
            logger.warning(f"FindingUpdateView: failed to list images for {finding.id}: {exc}")
            context['images'] = []
        return context

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['current_user'] = self.request.user
        return kwargs

    def form_valid(self, form):
        previous_status = self.get_object().status
        messages.success(self.request, f"Finding \"{form.instance.title}\" updated successfully.")
        response = super().form_valid(form)
        if previous_status != self.object.status and self.object.status in ('Fixed', 'Risk Acceptance'):
            return redirect(f'{reverse("web:finding-detail", kwargs={"pk": self.object.pk})}?defectdojo=trigger')
        return response

    def get_success_url(self):
        return reverse_lazy('web:finding-detail', kwargs={'pk': self.object.pk})


class FindingDeleteView(LoginRequiredMixin, PermissionRequiredMixin, DeleteView):
    """Delete a Finding (its media folder is cleaned by the pre_delete signal).

    Route: `/findings/<uuid:pk>/delete/`
    """

    model = Finding
    template_name = 'scan_reports/finding_confirm_delete.html'
    permission_required = 'core.delete_feature'
    raise_exception = True

    def get_queryset(self):
        return Finding.objects.select_related('scan_report__feature', 'scan_report')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        finding = self.get_object()
        context['scan_report'] = finding.scan_report
        context['feature'] = finding.scan_report.feature
        return context

    def get_success_url(self):
        return reverse_lazy(
            'web:scanreport-detail', kwargs={'pk': self.object.scan_report_id}
        )

    def delete(self, request, *args, **kwargs):
        obj = self.get_object()
        messages.success(request, f"Finding \"{obj.title}\" deleted.")
        return super().delete(request, *args, **kwargs)


@login_required
@require_POST
def finding_inline_update(request, pk):
    """Lightweight endpoint for inline status / assigned_to / vulnerability_type
    updates from the Finding detail view. All fields POST here and the page is
    re-rendered (POST + redirect pattern, no AJAX).

        POST parameters:
            - status             (optional) — new Finding status
            - risk_acceptance_url (optional) — URL required for Risk Acceptance
      - assigned_to        (optional) — new assigned_to user UUID, or 'clear' to unset
      - vulnerability_type (optional) — new vulnerability_type, must be one of
                                        ``VULNERABILITY_TYPE_CHOICES``

    The change is persisted with `update_fields` so the
    `HistoricalRecords` audit trail captures the editing user + timestamp.
    """
    finding = get_object_or_404(Finding, id=pk)

    changed = False
    previous_status = finding.status
    status = request.POST.get('status', '').strip()
    risk_acceptance_url = request.POST.get('risk_acceptance_url', '').strip()
    risk_acceptance_valid = True
    if status == 'Risk Acceptance' and not risk_acceptance_url:
        messages.error(request, 'A risk acceptance URL is required for this status.')
        risk_acceptance_valid = False
    elif risk_acceptance_url:
        try:
            URLValidator()(risk_acceptance_url)
        except ValidationError:
            messages.error(request, 'Enter a valid risk acceptance URL.')
            risk_acceptance_valid = False

    if status and status in {code for code, _ in Finding._meta.get_field('status').choices}:
        if risk_acceptance_valid and finding.status != status:
            finding.status = status
            changed = True

    if risk_acceptance_valid and risk_acceptance_url:
        if finding.risk_acceptance_url != risk_acceptance_url:
            finding.risk_acceptance_url = risk_acceptance_url
            changed = True
    elif risk_acceptance_valid and finding.risk_acceptance_url is not None:
        finding.risk_acceptance_url = None
        changed = True

    assigned_to = request.POST.get('assigned_to', '').strip()
    if assigned_to == 'clear':
        if finding.assigned_to is not None:
            finding.assigned_to = None
            changed = True
    elif assigned_to:
        try:
            user = User.objects.get(id=assigned_to, is_active=True)
            if finding.assigned_to_id != user.id:
                finding.assigned_to = user
                changed = True
        except (User.DoesNotExist, ValueError):
            messages.error(request, "Selected assignee is no longer available.")

    # ------------------------------------------------------------------
    # vulnerability_type — validated against the same allow-list used
    # by the model. The model field is non-nullable in practice (see
    # ``Finding.clean``) so the value is required. An empty string or
    # an unknown code is rejected and surfaced to the user via Django
    # messages so they can correct and resubmit.
    # ------------------------------------------------------------------
    valid_vuln_codes = {code for code, _ in VULNERABILITY_TYPE_CHOICES}
    vuln_type = request.POST.get('vulnerability_type', '').strip()
    if vuln_type:
        if vuln_type not in valid_vuln_codes:
            messages.error(
                request,
                f"'{vuln_type}' is not a recognised vulnerability type.",
            )
        elif (finding.vulnerability_type or '') != vuln_type:
            finding.vulnerability_type = vuln_type
            changed = True

    trigger_defectdojo = False
    if changed:
        finding.save()
        messages.success(request, "Finding updated successfully.")
        trigger_defectdojo = previous_status != finding.status and finding.status in ('Fixed', 'Risk Acceptance')
    else:
        messages.info(request, "No changes to save.")

    target = reverse('web:finding-detail', kwargs={'pk': str(finding.id)})
    if trigger_defectdojo:
        target += '?defectdojo=trigger'
    return redirect(target)


@login_required
@require_POST
def defectdojo_import(request, pk):
    finding = get_object_or_404(
        Finding.objects.select_related('scan_report__feature__project'), pk=pk
    )
    force = request.POST.get('force') == 'true'
    duplicate_ack = (request.POST.get('duplicate_ack') or '').strip().upper()

    existing = DefectDojoFindingImport.objects.filter(
        finding=finding, status='imported'
    ).first()
    if existing and not force:
        return JsonResponse(
            {
                'ok': False,
                'requires_consent': True,
                'status': 'duplicate',
                'message': (
                    'This finding was already imported to DefectDojo. '
                    'Type YES to confirm re-import.'
                ),
                'defectdojo_id': existing.defectdojo_id,
                'imported_at': (
                    existing.imported_at.isoformat() if existing.imported_at else None
                ),
            },
            status=409,
        )

    # Even when force is requested, only accept it if the user explicitly
    # typed the consent token. This guards against silent re-imports caused
    # by an automated "retry" button.
    if existing and force and duplicate_ack != 'YES':
        return JsonResponse(
            {
                'ok': False,
                'requires_consent': True,
                'status': 'duplicate',
                'message': (
                    'Type YES to confirm re-importing this finding to DefectDojo.'
                ),
                'defectdojo_id': existing.defectdojo_id,
            },
            status=409,
        )

    result = import_finding(finding, request, force=force)
    return JsonResponse({'ok': result['status'] == 'imported', **result})


@login_required
@require_POST
def defectdojo_bulk_import(request, pk):
    scan_report = get_object_or_404(ScanReport, pk=pk)
    finding_ids = _parse_finding_ids(request)
    findings = list(
        Finding.objects.filter(
            scan_report=scan_report, id__in=finding_ids
        ).select_related('scan_report__feature__project')
    )
    if not finding_ids:
        return JsonResponse({'ok': False, 'results': [], 'message': 'No findings selected.'}, status=400)
    if not findings:
        return JsonResponse({'ok': False, 'results': [], 'message': 'No matching findings for this scan report.'}, status=404)

    preview = request.POST.get('preview') == '1'
    force = request.POST.get('force') == 'true'

    # Cheaply identify which of the selected findings already have an
    # imported record so the UI can prompt the user for confirmation
    # BEFORE we actually push to DefectDojo.
    existing_import_ids = set(
        DefectDojoFindingImport.objects.filter(
            finding__in=findings, status='imported'
        ).values_list('finding_id', flat=True)
    )

    if preview:
        rows = []
        for finding in findings:
            is_dup = finding.id in existing_import_ids
            rows.append({
                'id': str(finding.id),
                'title': finding.title,
                'status': 'duplicate' if is_dup else 'pending',
                'message': (
                    'Already imported to DefectDojo' if is_dup else
                    'Ready to import'
                ),
            })
        duplicate_count = sum(1 for r in rows if r['status'] == 'duplicate')
        return JsonResponse({
            'ok': True,
            'preview': True,
            'force_required': duplicate_count > 0,
            'duplicate_count': duplicate_count,
            'pending_count': len(rows) - duplicate_count,
            'results': rows,
        })

    duplicate_count_in_selection = len(existing_import_ids)
    if duplicate_count_in_selection > 0 and not force:
        rows = [
            {
                'id': str(f.id),
                'title': f.title,
                'status': 'duplicate',
                'message': 'Already imported to DefectDojo — re-submit with duplicate_ack=YES to re-send.',
            }
            for f in findings
        ]
        return JsonResponse(
            {
                'ok': False,
                'requires_consent': True,
                'duplicate_count': duplicate_count_in_selection,
                'message': (
                    f'{duplicate_count_in_selection} of the selected '
                    'finding(s) were already sent to DefectDojo. Type YES '
                    'to confirm re-import.'
                ),
                'results': rows,
            },
            status=409,
        )

    results = []
    for finding in findings:
        result = import_finding(finding, request, force=force)
        results.append({'id': str(finding.id), 'title': finding.title, **result})

    imported_count = sum(1 for r in results if r['status'] == 'imported')
    duplicate_count_result = sum(1 for r in results if r['status'] == 'duplicate')
    error_count = sum(1 for r in results if r['status'] == 'error')
    return JsonResponse({
        'ok': all(r['status'] == 'imported' for r in results),
        'imported_count': imported_count,
        'duplicate_count': duplicate_count_result,
        'error_count': error_count,
        'results': results,
    })


# ============================================================================
# Scan Reports — Task 5: Integration, Polish & Finalization
# ============================================================================
#
# Endpoints added in this section:
#   1. FindingExportCSVView        GET    /scan-reports/<uuid>/export-csv/
#   2. BulkFindingStatusUpdateView POST   /scan-reports/<uuid>/bulk-update-status/
#   3. BulkFindingAssignView       POST   /scan-reports/<uuid>/bulk-assign/
#   4. BulkFindingDeleteConfirmView GET    /scan-reports/<uuid>/bulk-delete/confirm/
#   5. BulkFindingDeleteView       POST   /scan-reports/<uuid>/bulk-delete/
#   6. FindingImageDeleteView      POST   /findings/<uuid>/images/delete/
#
# Helper: _filter_findings_for_report respects the severity/status/assigned_to
# GET filters used by the detail page so CSV export and bulk operations
# operate on the currently-filtered set when no explicit finding_ids are
# provided to bulk operations (bulk ops always receive explicit finding_ids
# from the checkboxes).


def _filter_findings_for_report(scan_report, request):
    """Return Findings queryset for ``scan_report`` filtered by the same GET
    parameters understood by ScanReportDetailView.

    Used by CSV export (which respects current filters) and by bulk
    operations only as a fallback when no finding IDs are submitted.

    Each filter accepts multiple values (the form sends the same param
    several times when several options are picked); we OR the values
    within a single filter and AND across filters. The literal value
    ``__unassigned__`` for ``assigned_to`` maps to ``assigned_to IS NULL``.
    """
    qs = Finding.objects.filter(scan_report=scan_report).select_related(
        'assigned_to', 'created_by'
    )

    severity_values = [v for v in request.GET.getlist('severity') if v]
    if severity_values:
        qs = qs.filter(severity__in=severity_values)

    status_values = [v for v in request.GET.getlist('status') if v]
    if status_values:
        qs = qs.filter(status__in=status_values)

    assigned_to_values = [v for v in request.GET.getlist('assigned_to') if v]
    if assigned_to_values:
        include_unassigned = '__unassigned__' in assigned_to_values
        user_ids = [v for v in assigned_to_values if v != '__unassigned__']
        if include_unassigned and user_ids:
            qs = qs.filter(
                Q(assigned_to_id__in=user_ids) | Q(assigned_to__isnull=True)
            )
        elif include_unassigned:
            qs = qs.filter(assigned_to__isnull=True)
        elif user_ids:
            qs = qs.filter(assigned_to_id__in=user_ids)

    return qs


class FindingExportCSVView(LoginRequiredMixin, PermissionRequiredMixin, View):
    """Export the (filtered) Findings of a ScanReport as a CSV download.

    Route: ``GET /scan-reports/<uuid:pk>/export-csv/``

    Honours the same severity/status/assigned_to GET filters as the detail
    page so the exported file matches what the user sees.

    File name: ``{feature_name}_{scan_report_name}_{YYYY_MM_DD}.csv``
    """

    permission_required = 'core.view_feature'
    raise_exception = True

    def get(self, request, pk):
        scan_report = get_object_or_404(ScanReport, pk=pk)
        findings = _filter_findings_for_report(scan_report, request).order_by('-created_at')

        # Build a safe file name: strip characters that are invalid in
        # Content-Disposition headers and on Windows file systems.
        today_str = timezone.localdate().strftime('%Y_%m_%d')
        feature_name = ''.join(
            c for c in scan_report.feature.name if c.isalnum() or c in (' ', '_', '-')
        ).strip() or 'feature'
        report_name = ''.join(
            c for c in scan_report.name if c.isalnum() or c in (' ', '_', '-')
        ).strip() or 'scan_report'
        filename = f"{feature_name}_{report_name}_{today_str}.csv"

        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = f'attachment; filename="{filename}"'

        writer = csv.writer(response)
        writer.writerow([
            'Title', 'Severity', 'Status',
            'PR Link', 'Fix PR Link', 'Risk Acceptance URL',
            'Assigned To', 'Created Date', 'Created By',
            'Last Updated Date',
            'Issue Details (first 100 chars)',
        ])

        for f in findings:
            assigned_to = (
                f.assigned_to.get_full_name() or f.assigned_to.username
            ) if f.assigned_to else ''
            created_by = (
                f.created_by.get_full_name() or f.created_by.username
            ) if f.created_by else ''
            issue_preview = (f.issue_details or '')[:100]
            writer.writerow([
                f.title,
                f.get_severity_display(),
                f.get_status_display(),
                f.pr_link or '',
                f.fix_pr or '',
                f.risk_acceptance_url or '',
                assigned_to,
                f.created_at.strftime('%Y-%m-%d %H:%M'),
                created_by,
                f.updated_at.strftime('%Y-%m-%d %H:%M'),
                issue_preview,
            ])

        logger.info(
            "CSV export: report=%s findings=%d user=%s",
            scan_report.id, findings.count(), request.user.username
        )
        return response


def _parse_finding_ids(request):
    """Extract a list of UUID strings from POST ``finding_ids``.

    Accepts either:
      - a single comma-separated string ``finding_ids=a,b,c``
      - repeated form fields ``finding_ids=a&finding_ids=b``

    Returns a list of stripped non-empty strings. Duplicates removed, order
    preserved.
    """
    raw = request.POST.getlist('finding_ids')
    if not raw:
        # Fallback to comma-separated single value
        single = request.POST.get('finding_ids', '')
        raw = [single] if single else []

    ids = []
    seen = set()
    for chunk in raw:
        for piece in chunk.split(','):
            pid = piece.strip()
            if pid and pid not in seen:
                seen.add(pid)
                ids.append(pid)
    return ids


class BulkFindingStatusUpdateView(LoginRequiredMixin, PermissionRequiredMixin, View):
    """Bulk update the ``status`` field of selected Findings.

    Route: ``POST /scan-reports/<uuid:pk>/bulk-update-status/``

    POST parameters:
      - finding_ids: list (or comma-separated) of Finding UUIDs
      - new_status:  one of FINDING_STATUS_CHOICES codes

    All updates are wrapped in ``transaction.atomic()`` so a failure rolls
    back every change. Each save triggers the HistoricalRecords audit trail
    (user + timestamp captured automatically).
    """

    permission_required = 'core.change_feature'
    raise_exception = True

    def post(self, request, pk):
        scan_report = get_object_or_404(ScanReport, pk=pk)
        finding_ids = _parse_finding_ids(request)
        new_status = (request.POST.get('new_status') or '').strip()

        valid_statuses = {code for code, _ in Finding._meta.get_field('status').choices}
        if new_status not in valid_statuses:
            messages.error(request, "Invalid status selected for bulk update.")
            return redirect('web:scanreport-detail', pk=str(scan_report.id))

        if not finding_ids:
            messages.error(request, "No findings selected for bulk status update.")
            return redirect('web:scanreport-detail', pk=str(scan_report.id))

        findings = Finding.objects.filter(scan_report=scan_report, id__in=finding_ids)
        updated = 0
        with transaction.atomic():
            for finding in findings:
                if finding.status != new_status:
                    finding.status = new_status
                    finding.save(update_fields=['status', 'updated_at'])
                    updated += 1

        if updated:
            messages.success(
                request,
                f"Updated status to '{dict(Finding._meta.get_field('status').choices).get(new_status, new_status)}' "
                f"for {updated} finding(s)."
            )
        else:
            messages.info(request, "No findings required a status change.")
        return redirect('web:scanreport-detail', pk=str(scan_report.id))


class BulkFindingAssignView(LoginRequiredMixin, PermissionRequiredMixin, View):
    """Bulk assign selected Findings to a single user.

    Route: ``POST /scan-reports/<uuid:pk>/bulk-assign/``

    POST parameters:
      - finding_ids: list (or comma-separated) of Finding UUIDs
      - assigned_to: user UUID, or the literal string ``clear`` to unset
    """

    permission_required = 'core.change_feature'
    raise_exception = True

    def post(self, request, pk):
        scan_report = get_object_or_404(ScanReport, pk=pk)
        finding_ids = _parse_finding_ids(request)
        assigned_to_raw = (request.POST.get('assigned_to') or '').strip()

        if not finding_ids:
            messages.error(request, "No findings selected for bulk assignment.")
            return redirect('web:scanreport-detail', pk=str(scan_report.id))

        target_user = None
        if assigned_to_raw and assigned_to_raw != 'clear':
            try:
                target_user = User.objects.get(id=assigned_to_raw, is_active=True)
            except (User.DoesNotExist, ValueError):
                messages.error(request, "Selected assignee is no longer available.")
                return redirect('web:scanreport-detail', pk=str(scan_report.id))

        findings = Finding.objects.filter(scan_report=scan_report, id__in=finding_ids)
        updated = 0
        with transaction.atomic():
            for finding in findings:
                if finding.assigned_to_id != (target_user.id if target_user else None):
                    finding.assigned_to = target_user
                    finding.save(update_fields=['assigned_to', 'updated_at'])
                    updated += 1

        if updated:
            name = (target_user.get_full_name() or target_user.username) if target_user else 'Unassigned'
            messages.success(request, f"Assigned {updated} finding(s) to '{name}'.")
        else:
            messages.info(request, "No findings required an assignment change.")
        return redirect('web:scanreport-detail', pk=str(scan_report.id))


class BulkFindingDeleteConfirmView(LoginRequiredMixin, PermissionRequiredMixin, TemplateView):
    """Confirmation page before a destructive bulk delete.

    Route: ``GET/POST /scan-reports/<uuid:pk>/bulk-delete/confirm/``

    Accepts finding_ids via GET (for direct linking) or POST (form submit
    from the detail page). Renders a list of selected findings so the user
    can review what will be deleted (including media folders) before the
    final POST to :class:`BulkFindingDeleteView`.
    """

    template_name = 'scan_reports/finding_bulk_delete_confirm.html'
    permission_required = 'core.delete_feature'
    raise_exception = True

    def _collect_ids(self, request):
        if request.method == 'POST':
            return _parse_finding_ids(request)
        # GET: accept comma-separated or repeated finding_ids
        raw = request.GET.getlist('finding_ids')
        if not raw:
            single = request.GET.get('finding_ids', '')
            raw = [single] if single else []
        ids = []
        seen = set()
        for chunk in raw:
            for piece in chunk.split(','):
                pid = piece.strip()
                if pid and pid not in seen:
                    seen.add(pid)
                    ids.append(pid)
        return ids

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        scan_report = get_object_or_404(ScanReport, pk=self.kwargs['pk'])
        finding_ids = self._collect_ids(self.request)
        findings = Finding.objects.filter(
            scan_report=scan_report, id__in=finding_ids
        ).select_related('assigned_to').order_by('-created_at')
        context['scan_report'] = scan_report
        context['feature'] = scan_report.feature
        context['findings'] = findings
        context['finding_ids_list'] = [str(f.id) for f in findings]
        return context


class BulkFindingDeleteView(LoginRequiredMixin, PermissionRequiredMixin, View):
    """Execute a bulk delete of selected Findings.

    Route: ``POST /scan-reports/<uuid:pk>/bulk-delete/``

    POST parameters:
      - finding_ids: list (or comma-separated) of Finding UUIDs
      - confirm:     must be ``yes`` (sent by the confirmation page)

    Each deletion triggers the existing ``pre_delete`` signal on Finding
    which removes the finding's media folder (cascade media deletion).
    Wrapped in ``transaction.atomic()`` for consistency.
    """

    permission_required = 'core.delete_feature'
    raise_exception = True

    def post(self, request, pk):
        scan_report = get_object_or_404(ScanReport, pk=pk)
        finding_ids = _parse_finding_ids(request)

        if not finding_ids:
            messages.error(request, "No findings selected for bulk delete.")
            return redirect('web:scanreport-detail', pk=str(scan_report.id))

        confirm = (request.POST.get('confirm') or '').strip().lower()
        if confirm != 'yes':
            # Redirect to confirmation page, preserving IDs
            qs = '?' + '&'.join(f'finding_ids={i}' for i in finding_ids)
            return redirect(
                reverse('web:finding-bulk-delete-confirm', kwargs={'pk': str(scan_report.id)}) + qs
            )

        findings = Finding.objects.filter(scan_report=scan_report, id__in=finding_ids)
        count = findings.count()
        with transaction.atomic():
            for finding in findings:
                finding.delete()

        messages.success(request, f"Deleted {count} finding(s) and their media folders.")
        return redirect('web:scanreport-detail', pk=str(scan_report.id))


# ---------------------------------------------------------------------------
# Per-image deletion (spec 3.4 / 4.3)
# ---------------------------------------------------------------------------

class FindingImageDeleteView(LoginRequiredMixin, PermissionRequiredMixin, View):
    """Delete a single image file from a finding's media folder.

    Route: ``POST /findings/<uuid:finding_pk>/images/delete/``

    POST parameters:
      - image_url: the relative URL of the image (as returned by
        :func:`list_finding_images`), e.g.
        ``/media/findings/<feature>/<report>/<finding>/images/foo.png``

    Only the targeted file is removed; the finding folder is preserved as
    long as other images remain.
    """

    permission_required = 'core.delete_feature'
    raise_exception = True

    def post(self, request, finding_pk):
        finding = get_object_or_404(Finding, pk=finding_pk)
        image_url = (request.POST.get('image_url') or '').strip()
        next_url = (request.POST.get('next') or '').strip()

        def _redirect_target():
            if next_url and url_has_allowed_host_and_scheme(
                url=next_url,
                allowed_hosts={request.get_host()},
                require_https=request.is_secure(),
            ):
                return next_url
            return reverse('web:finding-detail', kwargs={'pk': str(finding.id)})

        if not image_url:
            messages.error(request, "No image specified for deletion.")
            return redirect(_redirect_target())

        from core.utils.media_handler import _media_root  # local import to avoid cycles

        media_root = _media_root()
        # The URL served by list_finding_images always starts with MEDIA_URL.
        if not image_url.startswith(settings.MEDIA_URL):
            messages.error(request, "Invalid image URL.")
            return redirect(_redirect_target())

        rel = image_url[len(settings.MEDIA_URL):]
        # Guard against path traversal: resolved path must remain inside media root
        target = (media_root / rel).resolve()
        try:
            target.relative_to(media_root)
        except ValueError:
            messages.error(request, "Invalid image path.")
            return redirect(_redirect_target())

        if not target.is_file():
            messages.warning(request, "Image file not found on disk; nothing deleted.")
            return redirect(_redirect_target())

        try:
            target.unlink()
            messages.success(request, f"Deleted image {target.name}.")
            # Remove references to the deleted image from rich text fields
            self._remove_image_references(finding, image_url)
        except OSError as exc:
            logger.error("Failed to delete image %s: %s", target, exc)
            messages.error(request, "Could not delete the image file.")
        return redirect(_redirect_target())

    def _remove_image_references(self, finding, image_url):
        """Remove HTML <img> tags referencing the deleted image from rich text fields.

        When an image file is deleted from disk, the rich text content fields
        (issue_details, dev_team_justification, appsec_validation) may still
        contain <img src="..."> tags pointing to the now-missing file. This
        method strips those references so saving the form afterwards doesn't
        fail or leave broken image links in the content.
        """
        import re

        # Pattern to match <img> tags with the deleted image URL as src.
        # Handles single quotes, double quotes, and unquoted src values.
        escaped_url = re.escape(image_url)
        pattern = (
            r'<img[^>]*src=["\']?' + escaped_url + r'["\']?[^>]*/?>'
        )

        fields = ['issue_details', 'dev_team_justification', 'appsec_validation']
        updated_fields = []

        for field in fields:
            content = getattr(finding, field, None)
            if content and image_url in content:
                cleaned_content = re.sub(pattern, '', content)
                setattr(finding, field, cleaned_content)
                updated_fields.append(field)

        if updated_fields:
            finding.save(update_fields=updated_fields)
            logger.info(
                "Removed image references from finding %s fields: %s",
                finding.id, ', '.join(updated_fields),
            )


# ============================================================================
# Integrations � per-user BoldDesk credentials page
# ============================================================================
from core.forms import BoldDeskIntegrationForm
from core.services.bolddesk_sync import BoldDeskAPIClient


@login_required
def _get_integration_context(request):
    """
    Helper that gathers the per-request context shared by every
    integrations page (list, create, edit, delete, test).
    """
    from django.conf import settings
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    return {
        'profile': profile,
        'using_personal_token': profile.has_bolddesk_token(),
        'global_api_key_set': bool(getattr(settings, 'BOLDDESK_API_KEY', '')),
        'global_domain': getattr(settings, 'BOLDDESK_DOMAIN', 'vapt.bolddesk.com'),
        'active_domain': (profile.bolddesk_domain or '').strip()
                         or getattr(settings, 'BOLDDESK_DOMAIN', 'vapt.bolddesk.com'),
        'token_set_at': profile.bolddesk_token_set_at,
    }


def integrations_list(request):
    """
    List view: shows the user's current BoldDesk integration as a single
    row (or an empty state) with Edit / Delete / Test actions. This is the
    landing page for ``/integrations/``.
    """
    ctx = _get_integration_context(request)
    return render(request, 'integrations/integrations_list.html', ctx)


@login_required
def integrations_create(request):
    """
    Create view: render an empty form, validate, save the new token,
    redirect back to the list. Only reachable when the user has no token
    saved yet (the list view hides this link otherwise).
    """
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    if profile.has_bolddesk_token():
        messages.info(
            request,
            'You already have a BoldDesk token registered. Use Edit to update it.',
        )
        return redirect('web:integrations')

    if request.method == 'POST':
        form = BoldDeskIntegrationForm(request.POST, instance=profile, is_update=False)
        if form.is_valid():
            form.save()
            messages.success(
                request,
                'BoldDesk token saved. Ticket updates you trigger will be '
                'attributed to your BoldDesk account.',
            )
            return redirect('web:integrations')
    else:
        form = BoldDeskIntegrationForm(instance=profile, is_update=False)

    ctx = _get_integration_context(request)
    ctx['form'] = form
    ctx['mode'] = 'create'
    return render(request, 'integrations/integrations_form.html', ctx)


@login_required
def integrations_edit(request):
    """
    Edit view: same form, but the token field is optional (leaving it
    blank keeps the existing secret).
    """
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    if not profile.has_bolddesk_token():
        messages.info(
            request,
            'No BoldDesk token is registered yet. Use Add to register one.',
        )
        return redirect('web:integrations-create')

    if request.method == 'POST':
        form = BoldDeskIntegrationForm(request.POST, instance=profile, is_update=True)
        if form.is_valid():
            form.save()
            messages.success(
                request,
                'BoldDesk token updated.',
            )
            return redirect('web:integrations')
    else:
        form = BoldDeskIntegrationForm(instance=profile, is_update=True)

    ctx = _get_integration_context(request)
    ctx['form'] = form
    ctx['mode'] = 'edit'
    return render(request, 'integrations/integrations_form.html', ctx)


@login_required
def integrations_delete(request):
    """
    Delete view: a POST-only endpoint that clears the personal token
    and domain on the user's profile, then redirects to the list.
    """
    if request.method != 'POST':
        return redirect('web:integrations')

    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    profile.bolddesk_api_key = ''
    profile.bolddesk_domain = ''
    profile.save()
    messages.success(
        request,
        'Your personal BoldDesk token was cleared. The system will fall back '
        'to the shared BOLDDESK_API_KEY.',
    )
    return redirect('web:integrations')


@login_required
def integrations_test(request):
    """
    Test view: pings the BoldDesk API with the credentials that are
    currently in effect (personal token if set, else env token) and
    redirects back to the list with a success / error flash message.
    """
    client = BoldDeskAPIClient.for_user(request.user)
    if not client.api_key:
        messages.error(
            request,
            'No BoldDesk credentials available. Either save a personal PAT '
            'or configure BOLDDESK_API_KEY in the environment.',
        )
    else:
        try:
            import requests
            resp = client._handle_response(  # noqa: SLF001
                requests.get(
                    f"{client.base_url}/tickets",
                    headers=client._get_headers(),  # noqa: SLF001
                    timeout=15,
                ),
                context='integrations.test_connection',
            )
            if resp is not None:
                messages.success(
                    request,
                    'Connection successful. The BoldDesk API accepted these '
                    'credentials.',
                )
            else:
                messages.error(
                    request,
                    'BoldDesk rejected the credentials (see logs for the HTTP status).',
                )
        except Exception as exc:
            messages.error(
                request,
                f'Connection failed: {exc}',
            )
    return redirect('web:integrations')


# ============================================================================
# Pagination + Filter-preservation Helpers
# ============================================================================
# Used by the list pages (Features, Reviews, and any future paginated view)
# to make the pagination links include every current GET parameter. Without
# this, clicking "Next" on a filtered list drops the user back onto the
# unfiltered list because the pagination anchor is built from
# ``?page=...`` only.

def _querystring_with_overrides(request, overrides=None, remove_keys=None):
    """
    Build a query string from the current ``request.GET`` plus any
    ``overrides`` (a dict of key->value pairs). Keys listed in
    ``remove_keys`` are dropped from the result. ``overrides`` win over
    the original values for keys present in both.

    Multi-valued parameters (e.g. ``?severity=high&severity=critical``)
    are preserved using ``QueryDict.lists()`` so the same value list
    is replayed on the destination page.

    Returns a leading-``?`` query string (e.g. ``"?page=2&status=open"``)
    or an empty string when no parameters remain. The leading ``?`` is
    intentionally included so callers can drop the result straight into
    an ``href="..."`` without a separate separator.
    """
    if overrides is None:
        overrides = {}
    if remove_keys is None:
        remove_keys = set()

    params = {}
    for key, values in request.GET.lists():
        if key in remove_keys or key in overrides:
            continue
        # Drop empty strings so the URL stays clean
        cleaned = [v for v in values if v != '']
        if cleaned:
            params[key] = cleaned

    for key, value in overrides.items():
        if value is None or value == '':
            params.pop(key, None)
        else:
            params[key] = [str(value)]

    encoded = []
    for key, values in params.items():
        for value in values:
            encoded.append(f"{key}={value}")
    return '?' + '&'.join(encoded) if encoded else ''


# ============================================================================
# CSV Export Views — Features & Reviews
# ============================================================================
#
# Both export views support two scopes:
#   * ``scope=page``    → export only the records on the page the user is
#                         currently looking at (uses the ``page`` query
#                         parameter + paginate_by from the list view).
#   * ``scope=all``     → export the full filtered result set, ignoring
#                         pagination entirely.
#
# They reuse the same filter parameters as the list views (search,
# status, severity, complexity, project, team, phase, etc.) so what the
# user sees in the browser is exactly what ends up in the CSV file.
#
# Access control mirrors the list views (PermissionRequiredMixin on
# ``core.view_feature`` / ``core.view_review``).


def _get_page_object_list(request, queryset, paginate_by):
    """
    Helper used by the export-scope=page logic. Returns the list of
    objects that the *current* page would render.

    We do this by reproducing Django's pagination math (no template tag
    is available outside a ListView). Using ``page=1`` when no page is
    supplied matches the default ListView behavior.
    """
    from django.core.paginator import Paginator, EmptyPage
    paginator = Paginator(queryset, paginate_by)
    page_number = request.GET.get('page', '1') or '1'
    try:
        page_number = int(page_number)
    except (TypeError, ValueError):
        page_number = 1
    try:
        page = paginator.page(page_number)
    except EmptyPage:
        page = paginator.page(paginator.num_pages or 1)
    return page.object_list


class FeatureExportCSVView(LoginRequiredMixin, PermissionRequiredMixin, View):
    """
    Export the (filtered) Feature list as a CSV file.

    Route: ``GET /features/export-csv/``

    Query parameters:
      * ``scope``  — ``page`` (default if ``page`` is present) or ``all``.
        When ``page``, only the currently-visible page is exported; the
        ``page`` GET parameter is honoured. When ``all``, the entire
        filtered queryset is exported.
      * All filter parameters accepted by ``FeatureListView`` are honoured:
        search, project, status, severity, complexity, type, release,
        is_active, is_released, is_noc_feature, team, status_exclude, sort.

    File name: ``features_{YYYY_MM_DD_HHMM}.csv`` (timestamp of export).
    """
    permission_required = 'core.view_feature'
    raise_exception = True

    # Must match FeatureListView.paginate_by
    PAGE_SIZE = 20

    def get(self, request):
        # Build the same filtered queryset the list view would render.
        # We instantiate FeatureListView temporarily so the filter
        # logic lives in exactly one place (the list view) — any
        # future filter added there will be automatically honoured by
        # the export as well.
        list_view = FeatureListView()
        list_view.request = request
        list_view.kwargs = {}
        list_view.object_list = None
        queryset = list_view.get_queryset()

        scope = (request.GET.get('scope') or '').strip().lower()
        if scope not in ('page', 'all'):
            scope = 'page' if request.GET.get('page') else 'all'

        if scope == 'page':
            objects = _get_page_object_list(request, queryset, self.PAGE_SIZE)
        else:
            objects = list(queryset)

        # Build a safe file name with a UTC timestamp.
        ts = timezone.localtime().strftime('%Y_%m_%d_%H%M')
        filename = f"features_{ts}.csv"
        response = HttpResponse(content_type='text/csv; charset=utf-8')
        response['Content-Disposition'] = f'attachment; filename="{filename}"'

        writer = csv.writer(response)
        writer.writerow([
            'Feature Name',
            'Project',
            'Release',
            'Type',
            'Severity',
            'Complexity',
            'Status',
            'NOC Feature',
            'Released',
            'Active',
            'Planned Start Date',
            'Planned Release Date',
            'Review Count',
            'URLs',
            'NOC Doc URL',
            'Description',
            'Created At',
            'Updated At',
        ])

        for f in objects:
            release_version = f.release.version if f.release_id else ''
            release_full = (
                f"{f.release.project.name} - {f.release.version}"
                if f.release_id else ''
            )

            # urls is a JSON list; flatten to a " | " separated string
            # so the column is human-readable. Skip rows where it's
            # malformed (defensive — model is JSONField but legacy
            # values may be strings).
            urls_value = f.urls
            if isinstance(urls_value, list):
                if urls_value and isinstance(urls_value[0], dict):
                    urls_flat = ' | '.join(
                        f"{u.get('name', '')}: {u.get('url', '')}".strip(': ')
                        for u in urls_value
                    )
                else:
                    urls_flat = ' | '.join(str(u) for u in urls_value)
            else:
                urls_flat = str(urls_value or '')

            writer.writerow([
                f.name,
                f.project.name if f.project_id else '',
                release_full or release_version,
                f.get_feature_type_display() if f.feature_type else '',
                f.get_severity_display() if f.severity else '',
                f.get_complexity_display() if f.complexity else '',
                f.get_status_display() if f.status else '',
                'Yes' if f.is_noc_feature else 'No',
                'Yes' if f.is_released else 'No',
                'Yes' if f.is_active else 'No',
                f.planned_start_date.strftime('%Y-%m-%d') if f.planned_start_date else '',
                f.planned_release_date.strftime('%Y-%m-%d') if f.planned_release_date else '',
                getattr(f, 'review_count', '') or 0,
                urls_flat,
                f.NocDoc_url or '',
                (f.description or '').replace('\n', ' ').strip(),
                f.created_at.strftime('%Y-%m-%d %H:%M') if f.created_at else '',
                f.updated_at.strftime('%Y-%m-%d %H:%M') if f.updated_at else '',
            ])

        logger.info(
            "CSV export: features scope=%s count=%d user=%s",
            scope, len(objects), request.user.username
        )
        return response


class ReviewExportCSVView(LoginRequiredMixin, PermissionRequiredMixin, View):
    """
    Export the (filtered) Review list as a CSV file.

    Route: ``GET /reviews/export-csv/``

    Query parameters:
      * ``scope`` — ``page`` (default if ``page`` is present) or ``all``.
      * All filter parameters accepted by ``ReviewListView`` are
        honoured: search, status, team, phase, project, assigned_to, sort.

    File name: ``reviews_{YYYY_MM_DD_HHMM}.csv``.
    """
    permission_required = 'core.view_review'
    raise_exception = True

    # Must match ReviewListView.paginate_by
    PAGE_SIZE = 20

    def get(self, request):
        list_view = ReviewListView()
        list_view.request = request
        list_view.kwargs = {}
        list_view.object_list = None
        queryset = list_view.get_queryset()

        scope = (request.GET.get('scope') or '').strip().lower()
        if scope not in ('page', 'all'):
            scope = 'page' if request.GET.get('page') else 'all'

        if scope == 'page':
            objects = _get_page_object_list(request, queryset, self.PAGE_SIZE)
        else:
            objects = list(queryset)

        ts = timezone.localtime().strftime('%Y_%m_%d_%H%M')
        filename = f"reviews_{ts}.csv"
        response = HttpResponse(content_type='text/csv; charset=utf-8')
        response['Content-Disposition'] = f'attachment; filename="{filename}"'

        writer = csv.writer(response)
        writer.writerow([
            'Feature',
            'Project',
            'Team',
            'SDLC Phase',
            'Status',
            'Assigned To',
            'Assigned By',
            'Assigned At',
            'ADO URL',
            'Sync to ADO',
            'Total Time Spent (hrs)',
            'Suspected Threats',
            'Tested Threats',
            'Findings Count',
            'Critical',
            'High',
            'Medium',
            'Low',
            'Info',
            'Created By',
            'Approved By',
            'Approved At',
            'Created At',
            'Updated At',
            'Comments',
        ])

        for r in objects:
            feature_name = r.feature.name if r.feature_id else ''
            project_name = (
                r.feature.project.name if r.feature_id and r.feature.project_id else ''
            )
            team_name = r.team.name if r.team_id else ''
            phase_name = r.sdlc_phase.name if r.sdlc_phase_id else ''
            assigned_to = (
                (r.assigned_to.get_full_name() or r.assigned_to.username)
                if r.assigned_to_id else ''
            )
            assigned_by = (
                (r.assigned_by.get_full_name() or r.assigned_by.username)
                if r.assigned_by_id else ''
            )
            created_by = (
                (r.created_by.get_full_name() or r.created_by.username)
                if r.created_by_id else ''
            )
            approved_by = (
                (r.approved_by.get_full_name() or r.approved_by.username)
                if r.approved_by_id else ''
            )

            writer.writerow([
                feature_name,
                project_name,
                team_name,
                phase_name,
                r.get_status_display() if r.status else '',
                assigned_to,
                assigned_by,
                r.assigned_by_at.strftime('%Y-%m-%d %H:%M') if r.assigned_by_at else '',
                r.ado_url or '',
                'Yes' if r.sync_to_ado else 'No',
                f"{r.total_time_spent:.2f}" if r.total_time_spent is not None else '',
                r.suspected_threats or 0,
                r.tested_threats or 0,
                r.findings_count or 0,
                r.finding_critical or 0,
                r.finding_high or 0,
                r.finding_medium or 0,
                r.finding_low or 0,
                r.finding_info or 0,
                created_by,
                approved_by,
                r.approved_at.strftime('%Y-%m-%d %H:%M') if r.approved_at else '',
                r.created_at.strftime('%Y-%m-%d %H:%M') if r.created_at else '',
                r.updated_at.strftime('%Y-%m-%d %H:%M') if r.updated_at else '',
                (r.comments or '').replace('\n', ' ').strip(),
            ])

        logger.info(
            "CSV export: reviews scope=%s count=%d user=%s",
            scope, len(objects), request.user.username
        )
        return response
