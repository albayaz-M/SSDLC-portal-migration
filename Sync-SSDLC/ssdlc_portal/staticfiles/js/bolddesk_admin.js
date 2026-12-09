/**
 * BoldDesk Admin JS
 * Handles the "Run Now" button functionality via AJAX
 */
document.addEventListener('DOMContentLoaded', function() {
    const runNowBtn = document.getElementById('run-now-btn');
    if (runNowBtn) {
        runNowBtn.addEventListener('click', function(e) {
            e.preventDefault();
            
            if (!confirm('Are you sure you want to trigger the BoldDesk sync now?')) {
                return;
            }

            runNowBtn.disabled = true;
            runNowBtn.innerText = 'Syncing...';
            
            const csrfToken = document.querySelector('[name=csrfmiddlewaretoken]').value;

            fetch('/api/bolddesk/sync/run-now/', {
                method: 'POST',
                headers: {
                    'X-CSRFToken': csrfToken,
                    'Content-Type': 'application/json'
                }
            })
            .then(response => response.json())
            .then(data => {
                if (data.status === 'success') {
                    alert('Sync started successfully in the background: ' + data.message);
                } else {
                    alert('Error starting sync: ' + data.message);
                }
            })
            .catch(error => {
                console.error('Error:', error);
                alert('An error occurred while trying to start the sync.');
            })
            .finally(() => {
                runNowBtn.disabled = false;
                runNowBtn.innerText = 'Run Now';
                // Reload after a delay to show updated logs/status
                setTimeout(() => window.location.reload(), 2000);
            });
        });
    }
});
