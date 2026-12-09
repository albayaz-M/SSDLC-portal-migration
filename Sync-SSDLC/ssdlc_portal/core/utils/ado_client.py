import base64
import requests
import re
from typing import Optional, Dict, Any
from django.conf import settings

# Timeout (seconds) for each individual ADO HTTP request.
#
#   (connect_timeout, read_timeout)
#   connect_timeout – max seconds to establish the TCP connection to ADO
#   read_timeout    – max seconds to wait for ADO to send back a response
#
# This is PER CALL, not for the whole bulk sync.
# Worst-case sync duration = num_reviews × (1 + avg_child_tasks) × read_timeout
# Tune read_timeout down (e.g. 10) if ADO is reliably fast on your network.
_DEFAULT_TIMEOUT = (10, 30)  # (connect timeout, read timeout)


class AzureDevOpsClient:
    """
    Client for interacting with Azure DevOps Work Item Tracking API.

    Performance notes:
    - Uses a persistent requests.Session for connection keep-alive / pooling.
    - Auth header is computed once and cached on the instance.
    - All HTTP calls have a (connect, read) timeout to avoid blocking threads.
    """

    def __init__(
        self,
        organization: Optional[str] = None,
        project: Optional[str] = None,
        pat: Optional[str] = None,
    ):
        self.organization = organization or getattr(settings, 'ADO_ORGANIZATION', None)
        self.project = project or getattr(settings, 'ADO_PROJECT', None)
        self.pat = pat or getattr(settings, 'ADO_PAT', None)

        # Build and cache the auth header once to avoid re-computing base64
        # on every request.
        self._auth_header: Dict[str, str] = {}
        if self.pat:
            auth_bytes = f":{self.pat}".encode('ascii')
            base64_auth = base64.b64encode(auth_bytes).decode('ascii')
            self._auth_header = {"Authorization": f"Basic {base64_auth}"}

        # Persistent session for TCP keep-alive & connection reuse across calls
        self._session = requests.Session()
        self._session.headers.update(self._auth_header)

    @property
    def auth_header(self) -> Dict[str, str]:
        """Cached auth header (computed once at init)."""
        return self._auth_header

    def get_work_item(self, work_item_id: str, expand: str = None) -> Dict[str, Any]:
        """Fetch work item details."""
        url = (
            f"https://dev.azure.com/{self.organization}/{self.project}"
            f"/_apis/wit/workitems/{work_item_id}?api-version=7.1"
        )
        if expand:
            url += f"&$expand={expand}"
        response = self._session.get(url, timeout=_DEFAULT_TIMEOUT)
        response.raise_for_status()
        return response.json()

    def get_work_item_updates(self, work_item_id: str) -> Dict[str, Any]:
        """Fetch work item updates (for comments/history)."""
        url = (
            f"https://dev.azure.com/{self.organization}/{self.project}"
            f"/_apis/wit/workitems/{work_item_id}/updates?api-version=7.1"
        )
        response = self._session.get(url, timeout=_DEFAULT_TIMEOUT)
        response.raise_for_status()
        return response.json()

    def update_work_item(self, work_item_id: str, operations: list) -> Dict[str, Any]:
        """Update work item using JSON Patch."""
        url = (
            f"https://dev.azure.com/{self.organization}/{self.project}"
            f"/_apis/wit/workitems/{work_item_id}?api-version=7.1"
        )
        response = self._session.patch(
            url,
            headers={"Content-Type": "application/json-patch+json"},
            json=operations,
            timeout=_DEFAULT_TIMEOUT,
        )
        response.raise_for_status()
        return response.json()

    def get_current_iteration(self, team_name: str = None) -> Optional[str]:
        """
        Fetch the current iteration path for the project or a specific team.
        """
        # Default to the project's current iteration if no team specified
        team_part = f"/{team_name}" if team_name else ""
        url = (
            f"https://dev.azure.com/{self.organization}/{self.project}{team_part}"
            f"/_apis/work/teamsettings/iterations?$timeframe=current&api-version=7.1-preview.1"
        )
        try:
            response = self._session.get(url, timeout=_DEFAULT_TIMEOUT)
            response.raise_for_status()
            data = response.json()
            iterations = data.get('value', [])
            if iterations:
                return iterations[0].get('path')
        except Exception as exc:
            import logging
            logging.getLogger(__name__).warning("Could not fetch current iteration: %s", exc)
        return None

    def create_work_item(self, work_item_type: str, operations: list) -> Dict[str, Any]:
        """Create a new work item."""
        url = (
            f"https://dev.azure.com/{self.organization}/{self.project}"
            f"/_apis/wit/workitems/${work_item_type}?api-version=7.1"
        )
        response = self._session.post(
            url,
            headers={"Content-Type": "application/json-patch+json"},
            json=operations,
            timeout=_DEFAULT_TIMEOUT,
        )
        response.raise_for_status()
        return response.json()

    @staticmethod
    def extract_work_item_id(url: str) -> Optional[str]:
        """Extract Work Item ID from an Azure DevOps URL."""
        if not url:
            return None
        # Matches .../_workitems/edit/771082 or .../workItems/771082
        match = re.search(r'work[iI]tems/(?:edit/)?(\d+)', url)
        return match.group(1) if match else None


# ---------------------------------------------------------------------------
# Module-level singleton — reuses the same session/connection pool for the
# lifetime of the process.  Do NOT call AzureDevOpsClient() in a tight loop.
# ---------------------------------------------------------------------------
_client_instance: Optional[AzureDevOpsClient] = None


def get_ado_client() -> AzureDevOpsClient:
    """Return the process-level singleton ADO client."""
    global _client_instance
    if _client_instance is None:
        _client_instance = AzureDevOpsClient()
    return _client_instance
