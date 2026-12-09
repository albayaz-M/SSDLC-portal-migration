/*
 * bulk_actions.js — Task 5
 *
 * Wires up the bulk-action UI on the ScanReport detail (findings table) page.
 *
 * Responsibilities:
 *  - Toggle individual / select-all checkboxes
 *  - Show / hide the bulk action panel based on selection state
 *  - Drive a modal collect-user-input flow:
 *      * "Change Status"  -> asks for new_status      -> POST bulk-update-status
 *      * "Assign To"      -> asks for assigned_to     -> POST bulk-assign
 *      * "Export visible" -> GET export-csv (no IDs needed)
 *      * "Delete"         -> GET bulk-delete-confirm?finding_ids=...
 *  - Persist current filter GET params so applying a bulk action returns the
 *    user to the same filtered view.
 *
 * Requires jQuery (loaded by base.html).
 */
(function ($) {
    'use strict';

    function getSelectedFindingIds() {
        return $('.finding-checkbox:checked').map(function () {
            return $(this).val();
        }).get();
    }

    function updateBulkUI() {
        var ids = getSelectedFindingIds();
        var any = ids.length > 0;
        $('#bulk-action-select').prop('disabled', !any);
        $('#bulk-action-submit').prop('disabled', !any);
        $('#bulk-selected-count').text(any ? ids.length + ' selected' : '');
    }

    function currentFilterQuery() {
        // Preserve severity/status/assigned_to/per_page/page filter params
        // after a bulk action. These may be multi-value (the filter form
        // uses <select multiple>), so we use getAll() to keep every
        // repeated value (e.g. severity=high&severity=critical).
        var params = new URLSearchParams(window.location.search);
        var keep = ['severity', 'status', 'assigned_to', 'per_page', 'page'];
        var out = new URLSearchParams();
        keep.forEach(function (k) {
            params.getAll(k).forEach(function (v) {
                out.append(k, v);
            });
        });
        var s = out.toString();
        return s ? ('?' + s) : '';
    }

    function postForm(url, data) {
        var form = $('<form method="post" action="' + url + '"></form>');
        // CSRF token
        var csrf = $('input[name=csrfmiddlewaretoken]:first').val();
        if (csrf) {
            form.append('<input type="hidden" name="csrfmiddlewaretoken" value="' + csrf + '">');
        }
        Object.keys(data).forEach(function (k) {
            var val = data[k];
            if (Array.isArray(val)) {
                val.forEach(function (v) {
                    form.append('<input type="hidden" name="' + k + '" value="' + v + '">');
                });
            } else {
                form.append('<input type="hidden" name="' + k + '" value="' + val + '">');
            }
        });
        $('body').append(form);
        form.submit();
    }

    function applyBulkAction(action) {
        var ids = getSelectedFindingIds();
        if (!ids.length) return;

        var reportId = $('#bulk-action-select').data('report-id');
        var baseUrl = '/scan-reports/' + reportId;

        if (action === 'status') {
            // Build a small prompt overlay using the hidden status <select>
            var statusSelect = $('#bulk-status-select');
            if (!statusSelect.val()) {
                alert('Please choose a status first.');
                return;
            }
            postForm(baseUrl + '/bulk-update-status/', {
                finding_ids: ids,
                new_status: statusSelect.val()
            });
        } else if (action === 'assign') {
            var userSelect = $('#bulk-assign-select');
            if (!userSelect.val()) {
                alert('Please choose a user first.');
                return;
            }
            postForm(baseUrl + '/bulk-assign/', {
                finding_ids: ids,
                assigned_to: userSelect.val()
            });
        } else if (action === 'delete') {
            // Redirect to confirmation page; preserves IDs in the querystring.
            var qs = ids.map(function (i) { return 'finding_ids=' + encodeURIComponent(i); }).join('&');
            window.location.href = baseUrl + '/bulk-delete/confirm/?' + qs;
        } else {
            alert('Unknown bulk action: ' + action);
        }
    }

    function exportCsv() {
        var reportId = $('#bulk-action-select').data('report-id');
        var filters = currentFilterQuery();
        // Strip leading "?" so the URL is clean
        if (filters.indexOf('?') === 0) filters = filters.slice(1);
        var url = '/scan-reports/' + reportId + '/export-csv/' + (filters ? ('?' + filters) : '');
        window.location.href = url;
    }

    $(function () {
        // Select all
        $('#select-all-findings').on('change', function () {
            $('.finding-checkbox').prop('checked', this.checked);
            updateBulkUI();
        });
        // Individual checkbox
        $(document).on('change', '.finding-checkbox', updateBulkUI);

        // Toggle inline inputs based on the chosen action
        $('#bulk-action-select').on('change', function () {
            var v = $(this).val();
            $('#bulk-status-wrap').addClass('d-none');
            $('#bulk-assign-wrap').addClass('d-none');
            $('#bulk-action-submit').addClass('d-none');
            $('#export-csv-btn').addClass('d-none');
            if (v === 'status') {
                $('#bulk-status-wrap').removeClass('d-none');
                $('#bulk-action-submit').removeClass('d-none');
            } else if (v === 'assign') {
                $('#bulk-assign-wrap').removeClass('d-none');
                $('#bulk-action-submit').removeClass('d-none');
            } else if (v === 'delete') {
                $('#bulk-action-submit').removeClass('d-none');
            } else if (v === 'export') {
                $('#export-csv-btn').removeClass('d-none');
            }
        });

        $('#bulk-action-submit').on('click', function (e) {
            e.preventDefault();
            var action = $('#bulk-action-select').val();
            if (action) applyBulkAction(action);
        });

        $('#export-csv-btn').on('click', function (e) {
            e.preventDefault();
            exportCsv();
        });

        updateBulkUI();
    });
})(jQuery);
