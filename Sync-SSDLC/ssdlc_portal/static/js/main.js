/* SSDLC Portal - Main JavaScript */

document.addEventListener('DOMContentLoaded', function() {
    // Initialize tooltips
    initTooltips();
    
    // Initialize popovers
    initPopovers();
    
    // Setup CSRF token for AJAX
    setupCSRFToken();
    
    // Auto-dismiss alerts after 5 seconds
    autoDismissAlerts();
    
    // Sync ADO status
    syncAdoStatuses();

    // Theme preference
    setupThemeToggle();
});

function setupThemeToggle() {
    const themeToggle = document.getElementById('themeToggle');
    const themeToggleLabel = themeToggle ? themeToggle.querySelector('.theme-toggle-label') : null;
    const themeToggleIcon = themeToggle ? themeToggle.querySelector('i') : null;

    const setTheme = (theme) => {
        const isDark = theme === 'dark';
        document.documentElement.setAttribute('data-theme', theme);
        document.documentElement.setAttribute('data-bs-theme', theme);
        if (themeToggleLabel) {
            themeToggleLabel.textContent = isDark ? 'Light mode' : 'Dark mode';
        }
        if (themeToggleIcon) {
            themeToggleIcon.classList.toggle('fa-sun', isDark);
            themeToggleIcon.classList.toggle('fa-moon', !isDark);
        }
        syncEmbeddedThemes();
    };

    function syncEmbeddedThemes() {
        const theme = document.documentElement.getAttribute('data-theme') === 'dark' ? 'dark' : 'light';
        document.querySelectorAll('iframe').forEach((frame) => {
            const childDocument = frame.contentDocument;
            if (!childDocument) return;
            childDocument.documentElement.setAttribute('data-theme', theme);
            childDocument.documentElement.setAttribute('data-bs-theme', theme);
        });
    }

    setTheme(document.documentElement.getAttribute('data-theme') === 'dark' ? 'dark' : 'light');

    document.querySelectorAll('iframe').forEach((frame) => {
        frame.addEventListener('load', syncEmbeddedThemes);
    });
    window.addEventListener('storage', (event) => {
        if (event.key === 'ssdlc-theme') {
            setTheme(event.newValue === 'dark' ? 'dark' : 'light');
        }
    });

    if (!themeToggle) return;

    themeToggle.addEventListener('click', () => {
        const nextTheme = document.documentElement.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
        setTheme(nextTheme);

        try {
            window.localStorage.setItem('ssdlc-theme', nextTheme);
        } catch (error) {
            console.error('Unable to save theme preference:', error);
        }
    });
}

// Sync ADO status across the UI
let isSyncing = false;
function syncAdoStatuses() {
    if (isSyncing) return;
    isSyncing = true;
    
    const syncStatusElements = document.querySelectorAll('[data-ado-url]');
    
    syncStatusElements.forEach(async el => {
        const reviewId = el.getAttribute('data-review-id');
        const adoUrl = el.getAttribute('data-ado-url');
        
        if (reviewId && adoUrl) {
            try {
                const res = await fetch(`/reviews/${reviewId}/ado-data/?ado_url=${encodeURIComponent(adoUrl)}`);
                const data = await res.json();
                
                if (data.ok) {
                    const statusBadge = document.getElementById(`review-status-${reviewId}`);
                    if (statusBadge) {
                        statusBadge.textContent = data.ado.status_name;
                        statusBadge.className = 'badge ' + getStatusBadge(data.ado.status);
                    }

                    // Update total time in the feature list view if present
                    const timeEl = document.getElementById(`review-total-time-${reviewId}`);
                    const newTime = parseFloat(data.ado.total_time_spent);
                    if (timeEl && !Number.isNaN(newTime)) {
                        // Determine previous time (if any)
                        const prevTime = parseFloat(timeEl.dataset.oldValue ?? timeEl.textContent.replace(/[^0-9.]/g, ''));
                        const oldTime = Number.isNaN(prevTime) ? 0 : prevTime;

                        // Update the review row time
                        timeEl.textContent = `${newTime}h`;
                        timeEl.className = 'badge bg-info';
                        timeEl.dataset.oldValue = newTime;

                        // Update grand total time (if shown)
                        const grandEl = document.getElementById('grand-total-time-spent');
                        if (grandEl) {
                            const currentGrand = parseFloat(grandEl.dataset.value ?? grandEl.textContent.replace(/[^0-9.]/g, ''));
                            if (!Number.isNaN(currentGrand)) {
                                const newGrand = currentGrand - oldTime + newTime;
                                grandEl.dataset.value = newGrand;
                                grandEl.innerHTML = `<i class="fas fa-clock"></i> ${newGrand}h`;
                            }
                        }
                    }
                }
            } catch (err) {
                console.error(`Sync failed for review ${reviewId}:`, err);
            }
        }
    });
    
    // Unlock after a short delay
    setTimeout(() => { isSyncing = false; }, 2000);
}

// Observe DOM changes
const observer = new MutationObserver((mutations) => {
    // Only trigger if we find new elements with data-ado-url
    let found = false;
    mutations.forEach(m => {
        m.addedNodes.forEach(node => {
            if (node.nodeType === 1 && (node.matches('[data-ado-url]') || node.querySelector('[data-ado-url]'))) {
                found = true;
            }
        });
    });
    
    if (found) {
        syncAdoStatuses();
    }
});
observer.observe(document.body, { childList: true, subtree: true });




// Initialize Bootstrap Tooltips
function initTooltips() {
    const tooltipTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="tooltip"]'));
    tooltipTriggerList.map(function (tooltipTriggerEl) {
        return new bootstrap.Tooltip(tooltipTriggerEl);
    });
}

// Initialize Bootstrap Popovers
function initPopovers() {
    const popoverTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="popover"]'));
    popoverTriggerList.map(function (popoverTriggerEl) {
        return new bootstrap.Popover(popoverTriggerEl);
    });
}

// Setup CSRF Token for AJAX requests
function setupCSRFToken() {
    const csrftoken = document.querySelector('[name=csrfmiddlewaretoken]')?.value;
    if (csrftoken) {
        $.ajaxSetup({
            beforeSend: function(xhr, settings) {
                if (!(/^http:.*/.test(settings.url) || /^https:.*/.test(settings.url))) {
                    xhr.setRequestHeader("X-CSRFToken", csrftoken);
                }
            }
        });
    }
}

// Auto-dismiss alerts
function autoDismissAlerts() {
    const alerts = document.querySelectorAll('.alert:not(.alert-persistent)');
    alerts.forEach(alert => {
        setTimeout(() => {
            const bsAlert = new bootstrap.Alert(alert);
            bsAlert.close();
        }, 5000);
    });
}

// Show loading spinner
function showSpinner(container = 'body') {
    const spinner = document.createElement('div');
    spinner.className = 'spinner';
    spinner.id = 'loadingSpinner';
    document.querySelector(container).appendChild(spinner);
}

// Hide loading spinner
function hideSpinner() {
    const spinner = document.getElementById('loadingSpinner');
    if (spinner) {
        spinner.remove();
    }
}

// Format date to readable format
function formatDate(dateString) {
    const options = { year: 'numeric', month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' };
    return new Date(dateString).toLocaleDateString('en-US', options);
}

// Copy to clipboard
function copyToClipboard(text) {
    navigator.clipboard.writeText(text).then(() => {
        showAlert('Copied to clipboard!', 'success');
    }).catch(() => {
        showAlert('Failed to copy', 'danger');
    });
}

// Show custom alert
function showAlert(message, type = 'info') {
    const alertDiv = document.createElement('div');
    alertDiv.className = `alert alert-${type} alert-dismissible fade show`;
    alertDiv.role = 'alert';
    alertDiv.innerHTML = `
        ${message}
        <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
    `;
    
    const container = document.querySelector('.messages-container') || document.body;
    container.insertAdjacentElement('afterbegin', alertDiv);
    
    setTimeout(() => {
        const bsAlert = new bootstrap.Alert(alertDiv);
        bsAlert.close();
    }, 5000);
}

// Confirm delete action
function confirmDelete(message = 'Are you sure you want to delete this item?') {
    return confirm(message);
}

// Format status badge
function getStatusBadge(status) {
    const statusMap = {
        'open': 'badge-open',
        'started': 'badge-started',
        'in_progress': 'badge-in-progress',
        'approved': 'badge-approved',
        'declined': 'badge-declined',
        'draft': 'badge-draft',
        'in_review': 'badge-in-review',
        'released': 'badge-released',
        'deprecated': 'badge-secondary',
        'pending': 'badge-warning'
    };
    
    return statusMap[status] || 'badge-secondary';
}

// Debounce function for search
function debounce(func, wait) {
    let timeout;
    return function executedFunction(...args) {
        const later = () => {
            clearTimeout(timeout);
            func(...args);
        };
        clearTimeout(timeout);
        timeout = setTimeout(later, wait);
    };
}

// Search handler
const searchHandler = debounce(function(searchTerm) {
    if (searchTerm.length > 0) {
        // Trigger search
        console.log('Searching for:', searchTerm);
    }
}, 300);

// Filter handler
function applyFilters() {
    const filters = new FormData(document.querySelector('.filter-form'));
    const params = new URLSearchParams(filters);
    window.location.href = `?${params.toString()}`;
}

// Reset filters
function resetFilters() {
    document.querySelector('.filter-form')?.reset();
    window.location.href = window.location.pathname;
}

// Export table to CSV
function exportToCSV(tableId, filename = 'export.csv') {
    const table = document.getElementById(tableId);
    let csv = [];
    
    // Get headers
    const headers = [];
    table.querySelectorAll('thead th').forEach(th => {
        headers.push(th.textContent.trim());
    });
    csv.push(headers.join(','));
    
    // Get rows
    table.querySelectorAll('tbody tr').forEach(tr => {
        const row = [];
        tr.querySelectorAll('td').forEach(td => {
            row.push('"' + td.textContent.trim().replace(/"/g, '""') + '"');
        });
        csv.push(row.join(','));
    });
    
    // Download
    const csvContent = csv.join('\n');
    const link = document.createElement('a');
    link.href = 'data:text/csv;charset=utf-8,' + encodeURIComponent(csvContent);
    link.download = filename;
    link.click();
}

// Print page
function printPage(title = '') {
    const printWindow = window.open('', '', 'width=800,height=600');
    const doc = printWindow.document;
    doc.write('<html><head><title>' + title + '</title>');
    doc.write('<link rel="stylesheet" href="' + window.location.origin + '/static/css/style.css">');
    doc.write('</head><body>');
    doc.write(document.body.innerHTML);
    doc.write('</body></html>');
    doc.close();
    printWindow.print();
}

// Calculate percentage for progress bars
function calcPercentage(value, total) {
    if (total === 0) return 0;
    return Math.round((value / total) * 100);
}
