import json
import os
from importlib import import_module
from unittest import TestCase
from unittest.mock import patch

from django.db import OperationalError
from django.test import RequestFactory

from core.apps import CoreConfig
from ssdlc_project.health import health


class CloudflareHealthViewTests(TestCase):
    @patch("ssdlc_project.health.connection.cursor")
    def test_reports_healthy_when_database_query_succeeds(self, cursor):
        response = health(RequestFactory().get("/healthz/"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(json.loads(response.content), {"status": "ok"})
        cursor.return_value.__enter__.return_value.execute.assert_called_once_with("SELECT 1")

    @patch("ssdlc_project.health.connection.cursor")
    def test_hides_database_error_details_when_database_is_unavailable(self, cursor):
        cursor.side_effect = OperationalError("private database connection detail")

        response = health(RequestFactory().get("/healthz/"))

        self.assertEqual(response.status_code, 503)
        self.assertEqual(json.loads(response.content), {"status": "unavailable"})
        self.assertNotIn("private database connection detail", response.content.decode())

    def test_container_can_disable_in_process_scheduler(self):
        with (
            patch.dict(os.environ, {"DISABLE_SCHEDULER": "true"}),
            patch("core.scheduler.start_scheduler") as start_scheduler,
        ):
            CoreConfig("core", import_module("core")).ready()

        start_scheduler.assert_not_called()
