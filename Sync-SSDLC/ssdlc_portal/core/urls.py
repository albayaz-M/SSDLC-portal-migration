"""
URL routing for core app API endpoints
"""

from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

app_name = 'core'

# Create router for viewsets
router = DefaultRouter()
router.register(r'teams', views.TeamViewSet, basename='team')
router.register(r'projects', views.ProjectViewSet, basename='project')
router.register(r'releases', views.ReleaseViewSet, basename='release')
router.register(r'features', views.FeatureViewSet, basename='feature')
router.register(r'sdlc-phases', views.SDLCPhaseViewSet, basename='sdlc-phase')
router.register(r'reviews', views.ReviewViewSet, basename='review')
router.register(r'users', views.UserViewSet, basename='user')
router.register(r'engineers', views.EngineersMetricsViewSet, basename='engineers')

urlpatterns = [
    path('', include(router.urls)),
    path('auth/me/', views.CurrentUserView.as_view(), name='current-user'),
    path('bolddesk/sync/run-now/', views.BoldDeskSyncRunNowView.as_view(), name='bolddesk-sync-run-now'),
    # Scan Reports / Findings — image upload (Task 3)
    path('findings/<uuid:finding_uuid>/upload-image/',
         views.FindingImageUploadView.as_view(),
         name='finding-upload-image'),
    # Staged image upload for new, unsaved Findings (rewrite on save).
    path('findings/stage-image/',
         views.StagedFindingImageUploadView.as_view(),
         name='finding-stage-image'),
]
