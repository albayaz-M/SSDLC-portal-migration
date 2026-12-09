from django.contrib.auth.models import Permission, User
from django.test import TestCase
from django.urls import reverse

from core.models import Feature, FindingReport, Project, Review, SDLCPhase, Team


class FindingReportViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="report-author", password="test")
        permissions = Permission.objects.filter(
            content_type__app_label="core",
            codename__in=["change_review", "view_review"],
        )
        self.user.user_permissions.add(*permissions)
        self.client.force_login(self.user)

        project = Project.objects.create(name="Finding Report Project", product_type="Web")
        feature = Feature.objects.create(
            project=project,
            name="Finding Report Feature",
            status="in_progress",
            complexity="Medium",
        )
        team = Team.objects.create(
            name="Finding Report Team",
            description="Test team",
            role_description="Test reviews",
        )
        phase = SDLCPhase.objects.create(name="Finding Report Phase", order_index=99)
        self.review = Review.objects.create(feature=feature, team=team, sdlc_phase=phase)

    def test_adds_multiple_finding_report_links_to_review(self):
        response = self.client.post(
            reverse("web:finding-report-add", args=[self.review.pk]),
            {
                "title": ["SAST Report", "DAST Report"],
                "url": [
                    "https://reports.example.com/sast",
                    "https://reports.example.com/dast",
                ],
            },
        )

        self.assertRedirects(response, reverse("web:finding-report-overview", args=[self.review.pk]))
        self.assertCountEqual(
            list(
                FindingReport.objects.filter(review=self.review)
                .values_list("title", "url")
            ),
            [
                ("SAST Report", "https://reports.example.com/sast"),
                ("DAST Report", "https://reports.example.com/dast"),
            ],
        )
        overview_response = self.client.get(reverse("web:finding-report-overview", args=[self.review.pk]))
        self.assertContains(overview_response, "SAST Report")
        self.assertContains(overview_response, "DAST Report")

        detail_response = self.client.get(reverse("web:review-detail", args=[self.review.pk]))
        self.assertEqual(detail_response.context["finding_report_count"], 2)
        self.assertContains(detail_response, reverse("web:finding-report-overview", args=[self.review.pk]))
        self.assertNotContains(detail_response, "SAST Report")

    def test_rejects_invalid_finding_report_urls_without_saving_any_links(self):
        response = self.client.post(
            reverse("web:finding-report-add", args=[self.review.pk]),
            {
                "title": ["Valid report", "Unsafe report"],
                "url": [
                    "https://reports.example.com/valid",
                    "javascript:alert(1)",
                ],
            },
        )

        self.assertRedirects(response, reverse("web:finding-report-overview", args=[self.review.pk]))
        self.assertEqual(FindingReport.objects.filter(review=self.review).count(), 0)

    def test_requires_review_change_permission(self):
        unauthorized_user = User.objects.create_user(username="read-only", password="test")
        self.client.force_login(unauthorized_user)

        response = self.client.post(
            reverse("web:finding-report-add", args=[self.review.pk]),
            {
                "title": ["Unauthorized report"],
                "url": ["https://reports.example.com/unauthorized"],
            },
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(FindingReport.objects.filter(review=self.review).count(), 0)

    def test_can_mark_a_finding_report_reviewed_and_unreviewed(self):
        report = FindingReport.objects.create(
            review=self.review,
            title="SSRF Report",
            url="https://reports.example.com/ssrf",
        )
        toggle_url = reverse("web:finding-report-toggle", args=[report.pk])

        response = self.client.post(toggle_url, {"reviewed": "true"})

        self.assertRedirects(response, reverse("web:finding-report-overview", args=[self.review.pk]))
        report.refresh_from_db()
        self.assertTrue(report.is_reviewed)

        response = self.client.post(toggle_url)

        self.assertRedirects(response, reverse("web:finding-report-overview", args=[self.review.pk]))
        report.refresh_from_db()
        self.assertFalse(report.is_reviewed)

    def test_finding_report_list_shows_review_checkbox(self):
        FindingReport.objects.create(
            review=self.review,
            title="SSRF Report",
            url="https://reports.example.com/ssrf",
        )

        response = self.client.get(reverse("web:finding-report-overview", args=[self.review.pk]))

        self.assertContains(response, 'aria-label="Mark SSRF Report as reviewed"')
        self.assertContains(response, 'id="cancel-finding-report-form"')

    def test_can_edit_and_delete_finding_report_from_overview(self):
        report = FindingReport.objects.create(
            review=self.review,
            title="Old title",
            url="https://reports.example.com/old",
        )

        edit_response = self.client.post(
            reverse("web:finding-report-update", args=[report.pk]),
            {
                "title": "Updated title",
                "url": "https://reports.example.com/updated",
            },
        )
        self.assertRedirects(edit_response, reverse("web:finding-report-overview", args=[self.review.pk]))
        report.refresh_from_db()
        self.assertEqual(report.title, "Updated title")
        self.assertEqual(report.url, "https://reports.example.com/updated")

        delete_response = self.client.post(reverse("web:finding-report-delete", args=[report.pk]))
        self.assertRedirects(delete_response, reverse("web:finding-report-overview", args=[self.review.pk]))
        self.assertFalse(FindingReport.objects.filter(pk=report.pk).exists())
