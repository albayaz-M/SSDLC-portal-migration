from datetime import timedelta

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from core.models import Feature, Project, Review, SDLCPhase, Team


class NocOverviewViewTests(TestCase):
    def test_feature_statuses_include_appsec_and_vapt_pending(self):
        status_choices = dict(Feature._meta.get_field("status").choices)

        self.assertEqual(status_choices["appsec_pending"], "Appsec Pending")
        self.assertEqual(status_choices["vapt_pending"], "VAPT Pending")

    def test_home_dashboard_shows_vapt_pending_count_and_filter(self):
        Feature.objects.create(
            project=self.project,
            name="VAPT Pending Feature 1",
            status="vapt_pending",
            complexity="Medium",
        )
        Feature.objects.create(
            project=self.project,
            name="VAPT Pending Feature 2",
            status="vapt_pending",
            complexity="Medium",
        )
        Feature.objects.create(
            project=self.project,
            name="Appsec Pending Feature",
            status="appsec_pending",
            complexity="Medium",
        )

        response = self.client.get(reverse("web:home"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["VAPT_Pending_Count"], 2)
        self.assertContains(response, '?status=vapt_pending')
        self.assertContains(response, "VAPT Pending")

    def setUp(self):
        self.user = User.objects.create_user(username="noc-engineer", password="test")
        self.other_user = User.objects.create_user(username="other-engineer", password="test")
        self.client.force_login(self.user)
        self.project = Project.objects.create(name="NOC Demo Product", product_type="Web")
        self.other_project = Project.objects.create(name="Other Demo Product", product_type="Web")
        self.team = Team.objects.create(
            name="NOC Demo Team",
            description="Test team",
            role_description="Test reviews",
        )
        self.phase = SDLCPhase.objects.create(name="NOC Demo Phase", order_index=99)

    def create_noc_feature(self, name, status, *, project=None, days_ago=1, engineer=None):
        feature = Feature.objects.create(
            project=project or self.project,
            name=name,
            status=status,
            complexity="Medium",
            is_noc_feature=True,
        )
        created_at = timezone.now() - timedelta(days=days_ago)
        Feature.objects.filter(pk=feature.pk).update(created_at=created_at)
        if engineer:
            Review.objects.create(
                feature=feature,
                team=self.team,
                sdlc_phase=self.phase,
                assigned_to=engineer,
            )
        return feature

    def test_summarizes_noc_features_by_status(self):
        self.create_noc_feature("Working", "in_progress")
        self.create_noc_feature("Approved", "approved")
        self.create_noc_feature("Released", "released")
        self.create_noc_feature("Review", "in_review")
        self.create_noc_feature("Paused", "on hold")
        self.create_noc_feature("Draft", "draft")
        self.create_noc_feature("VAPT Pending", "vapt_pending")
        self.create_noc_feature("Appsec Pending", "appsec_pending")

        response = self.client.get(reverse("web:noc-overview"), {"period": "30"})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.context["summary"],
            {
                "total": 8,
                "in_progress": 1,
                "complete": 3,
                "review": 1,
                "hold": 1,
            },
        )
        self.assertEqual(len(response.context["features"]), 8)

    def test_filters_by_product_date_and_assigned_engineer(self):
        matching = self.create_noc_feature("Matching NOC", "in_progress", engineer=self.user)
        self.create_noc_feature("Different product", "in_progress", project=self.other_project, engineer=self.user)
        self.create_noc_feature("Different engineer", "in_progress", engineer=self.other_user)
        self.create_noc_feature("Outside date", "in_progress", days_ago=20, engineer=self.user)

        response = self.client.get(
            reverse("web:noc-overview"),
            {
                "product": str(self.project.pk),
                "period": "15",
                "engineer": str(self.user.pk),
            },
        )

        self.assertEqual(response.context["summary"]["total"], 1)
        self.assertEqual(list(response.context["features"]), [matching])

    def test_custom_range_requires_valid_start_and_end_dates(self):
        response = self.client.get(
            reverse("web:noc-overview"),
            {"period": "custom", "date_from": "not-a-date", "date_to": ""},
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["filter_form"].errors)

    def test_custom_range_includes_both_boundary_dates(self):
        earliest = self.create_noc_feature("Range start", "draft", days_ago=3)
        latest = self.create_noc_feature("Range end", "draft", days_ago=1)
        self.create_noc_feature("Outside custom range", "draft", days_ago=4)

        response = self.client.get(
            reverse("web:noc-overview"),
            {
                "period": "custom",
                "date_from": (timezone.localdate() - timedelta(days=3)).isoformat(),
                "date_to": (timezone.localdate() - timedelta(days=1)).isoformat(),
            },
        )

        self.assertEqual(set(response.context["features"]), {earliest, latest})

    def test_hide_nav_only_uses_default_thirty_day_range(self):
        response = self.client.get(reverse("web:noc-overview"), {"hide_nav": "true"})

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["filter_form"].is_valid())
        self.assertEqual(response.context["filter_form"].cleaned_data["period"], "30")

    def test_print_view_contains_pdf_export_action_and_feature_links(self):
        feature = self.create_noc_feature("Linked NOC", "in_progress")

        response = self.client.get(reverse("web:noc-overview"), {"period": "30"})

        self.assertContains(response, "Export PDF")
        self.assertContains(response, reverse("web:feature-detail", args=[feature.pk]))
        self.assertContains(response, "noc-status-in-progress")

    def test_selected_product_is_named_in_the_report_heading(self):
        response = self.client.get(
            reverse("web:noc-overview"),
            {"product": str(self.project.pk), "period": "30"},
        )

        self.assertContains(response, "Product:")
        self.assertContains(response, "NOC Demo Product")

    def test_unified_dashboard_has_overview_tab_after_vulnerability(self):
        response = self.client.get(reverse("web:unified-dashboard"), {"tab": "overview"})

        self.assertContains(response, "Overview")
        self.assertContains(response, reverse("web:noc-overview"))
