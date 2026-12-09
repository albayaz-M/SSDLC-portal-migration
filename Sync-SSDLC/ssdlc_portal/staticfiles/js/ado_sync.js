
document.addEventListener("DOMContentLoaded", function() {
    const syncStatusElements = document.querySelectorAll('[data-ado-url]');
    
    syncStatusElements.forEach(async el => {
        const reviewId = el.getAttribute('data-review-id');
        const adoUrl = el.getAttribute('data-ado-url');
        
        if (reviewId && adoUrl) {
            try {
                // Call the existing utility view to trigger background sync and fetch status
                const res = await fetch(`/reviews/${reviewId}/ado-data/?ado_url=${encodeURIComponent(adoUrl)}`);
                const data = await res.json();
                
                if (data.ok) {
                    // Update UI status badge if synced successfully
                    const statusBadge = document.getElementById(`review-status-${reviewId}`);
                    if (statusBadge) {
                        statusBadge.textContent = data.ado.status_name;
                        statusBadge.className = 'badge ' + getStatusBadge(data.ado.status);
                    }

                    // Update total time in feature list view
                    const timeEl = document.getElementById(`review-total-time-${reviewId}`);
                    const newTime = parseFloat(data.ado.total_time_spent);
                    if (!Number.isNaN(newTime) && timeEl) {
                        // Update the review's time cell
                        timeEl.textContent = `${newTime}h`;
                        timeEl.className = 'badge bg-info';

                        // Update grand total if present
                        const grandEl = document.getElementById('grand-total-time-spent');
                        if (grandEl) {
                            const currentGrand = parseFloat(grandEl.dataset.value || grandEl.textContent.replace(/[^0-9.]/g, ''));
                            if (!Number.isNaN(currentGrand)) {
                                const oldTime = parseFloat(timeEl.dataset.oldValue || '0');
                                const newGrand = (currentGrand - (Number.isNaN(oldTime) ? 0 : oldTime)) + newTime;
                                grandEl.dataset.value = newGrand;
                                grandEl.innerHTML = `<i class="fas fa-clock"></i> ${newGrand}h`;
                            }
                        }

                        // Store new time for delta calculations in case of subsequent updates
                        timeEl.dataset.oldValue = newTime;
                    }
                }
            } catch (err) {
                console.error(`Background sync failed for review ${reviewId}:`, err);
            }
        }
    });
});
