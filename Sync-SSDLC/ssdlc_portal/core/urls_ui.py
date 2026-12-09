"""
URL routing for SSDLC Portal web UI
"""

from django.urls import path
from core import views_ui

app_name = 'web'

urlpatterns = [
    # Authentication
    path('login/', views_ui.CustomLoginView.as_view(), name='login'),
    path('logout/', views_ui.CustomLogoutView.as_view(), name='logout'),
    
    # Dashboard
    path('', views_ui.home, name='home'),
    path('dashboard/', views_ui.unified_dashboard, name='unified-dashboard'),
    
    # Projects
    path('projects/', views_ui.ProjectListView.as_view(), name='project-list'),
    path('projects/<uuid:pk>/', views_ui.ProjectDetailView.as_view(), name='project-detail'),
    path('projects/new/', views_ui.ProjectCreateView.as_view(), name='project-create'),
    path('projects/<uuid:pk>/edit/', views_ui.ProjectUpdateView.as_view(), name='project-update'),
    path('projects/<uuid:pk>/delete/', views_ui.ProjectDeleteView.as_view(), name='project-delete'),
    # Project aliases (used by the BoldDesk sync to resolve external
    # product/platform names to the right Project row). Scoped under
    # the project URL so an admin can never accidentally remove an
    # alias belonging to a different project.
    path('projects/<uuid:pk>/aliases/add/', views_ui.ProjectAliasCreateView.as_view(), name='project-alias-add'),
    path('projects/<uuid:pk>/aliases/<uuid:alias_id>/delete/', views_ui.ProjectAliasDeleteView.as_view(), name='project-alias-delete'),
    
    # Features
    path('features/', views_ui.FeatureListView.as_view(), name='feature-list'),
    path('features/', views_ui.FeatureListView.as_view(), name='feature_list'),
    path('features/export-csv/', views_ui.FeatureExportCSVView.as_view(), name='feature-export-csv'),
    path('features/<uuid:pk>/', views_ui.FeatureDetailView.as_view(), name='feature-detail'),
    path('features/new/', views_ui.FeatureCreateView.as_view(), name='feature-create'),
    path('features/<uuid:pk>/edit/', views_ui.FeatureUpdateView.as_view(), name='feature-update'),
    path('features/<uuid:pk>/delete/', views_ui.FeatureDeleteView.as_view(), name='feature-delete'),

    # Reviews
    path('reviews/', views_ui.ReviewListView.as_view(), name='review-list'),
    path('reviews/export-csv/', views_ui.ReviewExportCSVView.as_view(), name='review-export-csv'),
    path('reviews/<uuid:pk>/', views_ui.ReviewDetailView.as_view(), name='review-detail'),
    path('reviews/new/', views_ui.ReviewCreateView.as_view(), name='review-create'),
    path('reviews/<uuid:pk>/edit/', views_ui.ReviewUpdateView.as_view(), name='review-update'),
    path('reviews/<uuid:pk>/delete/', views_ui.ReviewDeleteView.as_view(), name='review-delete'),
    path('reviews/<uuid:review_id>/updatecontent/', views_ui.review_content_update, name='review_content_update'),
    path('reviews/<uuid:review_id>/finding-reports/', views_ui.finding_report_overview, name='finding-report-overview'),
    path('reviews/<uuid:review_id>/finding-reports/add/', views_ui.finding_report_add, name='finding-report-add'),
    path('finding-reports/<uuid:report_id>/toggle-reviewed/', views_ui.finding_report_toggle_reviewed, name='finding-report-toggle'),
    path('finding-reports/<uuid:report_id>/edit/', views_ui.finding_report_update, name='finding-report-update'),
    path('finding-reports/<uuid:report_id>/delete/', views_ui.finding_report_delete, name='finding-report-delete'),
    path('reviews/ado-data/', views_ui.get_review_ado_data, name='review_get_ado_data_new'),
    path('reviews/<uuid:review_id>/ado-data/', views_ui.get_review_ado_data, name='review_get_ado_data'),
    
    # Documents
    path('reviews/<uuid:review_id>/documents/upload/', views_ui.upload_document, name='upload-document'),
    path('documents/<uuid:document_id>/delete/', views_ui.delete_document, name='delete-document'),
    path("documents/<uuid:document_id>/download/", views_ui.download_document, name="document-download"),
    
    # Reports and Dashboards
    path('matrix/project/<uuid:project_id>/', views_ui.review_matrix, name='review-matrix'),
    path('vulnerability/dashboard/', views_ui.vulnerability_dashboard, name='vulnerability-dashboard'),
    path('reports/noc-overview/', views_ui.noc_overview, name='noc-overview'),
    path('team/<uuid:team_id>/dashboard/', views_ui.team_dashboard, name='team-dashboard'),
    path('team/<uuid:team_id>/sync-ado/', views_ui.bulk_sync_ado, name='team-sync-ado'),
    
    # Engineers Metrics Pages
    path('engineers/', views_ui.engineers_list, name='engineers-list'),
    path('engineers/<int:user_id>/', views_ui.engineer_detail, name='engineer-detail'),

    # Integrations (per-user BoldDesk credentials) — CRUD flow
    path('integrations/', views_ui.integrations_list, name='integrations'),
    path('integrations/create/', views_ui.integrations_create, name='integrations-create'),
    path('integrations/edit/', views_ui.integrations_edit, name='integrations-edit'),
    path('integrations/delete/', views_ui.integrations_delete, name='integrations-delete'),
    path('integrations/test/', views_ui.integrations_test, name='integrations-test'),
    
    # Release Planner
    path('release-planner/', views_ui.release_planner, name='release-planner'),
    
    # Release Management
    path('releases/', views_ui.ReleaseListView.as_view(), name='release-list'),
    path('releases/new/', views_ui.ReleaseCreateView.as_view(), name='release-create'),
    path('releases/<uuid:pk>/edit/', views_ui.ReleaseUpdateView.as_view(), name='release-update'),
    path('releases/<uuid:pk>/delete/', views_ui.ReleaseDeleteView.as_view(), name='release-delete'),
    # Reopen a confirmed-closed release (allow auto-reopen again)
    path('releases/<uuid:pk>/reopen/', views_ui.release_reopen, name='release-reopen'),
    # Confirm-close a release so it stops auto-reopening
    path('releases/<uuid:pk>/confirm-close/', views_ui.release_confirm_close, name='release-confirm-close'),

    # Scan Reports & Findings (Task 4 - Web UI)
    path('features/<uuid:feature_uuid>/scan-reports/', views_ui.ScanReportListView.as_view(), name='scanreport-list'),
    path('features/<uuid:feature_uuid>/scan-reports/create/', views_ui.ScanReportCreateView.as_view(), name='scanreport-create'),
    path('scan-reports/<uuid:pk>/', views_ui.ScanReportDetailView.as_view(), name='scanreport-detail'),
    path('scan-reports/<uuid:pk>/edit/', views_ui.ScanReportUpdateView.as_view(), name='scanreport-update'),
    path('scan-reports/<uuid:pk>/delete/', views_ui.ScanReportDeleteView.as_view(), name='scanreport-delete'),
    path('scan-reports/<uuid:scan_report_uuid>/findings/create/', views_ui.FindingCreateView.as_view(), name='finding-create'),
    path('findings/<uuid:pk>/', views_ui.FindingDetailView.as_view(), name='finding-detail'),
    path('findings/<uuid:pk>/edit/', views_ui.FindingUpdateView.as_view(), name='finding-update'),
    path('findings/<uuid:pk>/delete/', views_ui.FindingDeleteView.as_view(), name='finding-delete'),
    path('findings/<uuid:pk>/inline-update/', views_ui.finding_inline_update, name='finding-inline-update'),
    path('findings/<uuid:pk>/defectdojo-import/', views_ui.defectdojo_import, name='finding-defectdojo-import'),
    # Finding comments (collaboration thread)
    path('findings/<uuid:pk>/comments/add/', views_ui.finding_add_comment, name='finding-add-comment'),
    path('findings/<uuid:finding_pk>/comments/<uuid:comment_pk>/delete/', views_ui.finding_delete_comment, name='finding-delete-comment'),

    # Scan Reports & Findings — Task 5 (Integration, Polish & Finalization)
    path('scan-reports/<uuid:pk>/export-csv/', views_ui.FindingExportCSVView.as_view(), name='finding-export-csv'),
    path('scan-reports/<uuid:pk>/bulk-update-status/', views_ui.BulkFindingStatusUpdateView.as_view(), name='finding-bulk-update-status'),
    path('scan-reports/<uuid:pk>/bulk-assign/', views_ui.BulkFindingAssignView.as_view(), name='finding-bulk-assign'),
    path('scan-reports/<uuid:pk>/bulk-delete/confirm/', views_ui.BulkFindingDeleteConfirmView.as_view(), name='finding-bulk-delete-confirm'),
    path('scan-reports/<uuid:pk>/bulk-delete/', views_ui.BulkFindingDeleteView.as_view(), name='finding-bulk-delete'),
    path('scan-reports/<uuid:pk>/bulk-defectdojo-import/', views_ui.defectdojo_bulk_import, name='finding-bulk-defectdojo-import'),
    path('findings/<uuid:finding_pk>/images/delete/', views_ui.FindingImageDeleteView.as_view(), name='finding-image-delete'),

    # Automated findings creation — JSON import flow
    # ---------------------------------------------------------------------------
    # Both GET (renders the upload form) and POST (validates + creates
    # findings) are routed to the same view. The view itself decides
    # what to do based on ``request.method``.
    # ---------------------------------------------------------------------------
    path('scan-reports/<uuid:pk>/import-json/', views_ui.ScanReportImportJsonView.as_view(), name='scanreport-import-json'),
]
