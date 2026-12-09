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
 *      * "Send to DefectDojo" -> preview / typed-YES consent / toast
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

    function getSelectedFindings() {
        var result = {newRows: [], alreadyImportedRows: []};
        $('.finding-checkbox:checked').each(function () {
            var $row = $(this).closest('tr');
            if ($row.attr('data-defectdojo-imported') === 'true') {
                result.alreadyImportedRows.push(this);
            } else {
                result.newRows.push(this);
            }
        });
        return result;
    }

    function refreshDefectDojoHint() {
        var ids = getSelectedFindingIds();
        var $hint = $('#bulk-defectdojo-hint');
        if (!ids.length) {
            $hint.addClass('d-none').text('');
            return;
        }
        var sel = getSelectedFindings();
        if (sel.alreadyImportedRows.length === 0) {
            $hint.removeClass('text-warning')
                .addClass('text-muted')
                .text('All ' + ids.length + ' selected finding(s) will be sent to DefectDojo.');
        } else {
            $hint.removeClass('text-muted')
                .addClass('text-warning')
                .text(
                    sel.alreadyImportedRows.length + ' of ' + ids.length +
                    ' selected finding(s) were already sent to DefectDojo. ' +
                    'You will be asked to confirm before re-sending.'
                );
        }
    }

    function updateBulkUI() {
        var ids = getSelectedFindingIds();
        var any = ids.length > 0;
        $('#bulk-action-select').prop('disabled', !any);
        $('#bulk-action-submit').prop('disabled', !any);
        $('#bulk-selected-count').text(any ? ids.length + ' selected' : '');
        refreshDefectDojoHint();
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

    /**
     * Replace native window.alert / window.confirm with a centered Bootstrap
     * modal so the DefectDojo action gets a richer, branded UI and the user
     * can type a confirmation token when required.
     */
    var ddModalInstance = null;

    function ensureDefectDojoModal() {
        if (ddModalInstance) return ddModalInstance;
        if (!$('#defectDojoBulkModal').length) {
            var html = '' +
                '<div class="modal fade" id="defectDojoBulkModal" tabindex="-1" aria-hidden="true">' +
                '  <div class="modal-dialog">' +
                '    <div class="modal-content">' +
                '      <div class="modal-header">' +
                '        <h5 class="modal-title">DefectDojo import</h5>' +
                '        <button type="button" class="btn-close" data-bs-dismiss="modal" aria-label="Close"></button>' +
                '      </div>' +
                '      <div class="modal-body">' +
                '        <p id="defectDojoBulkMessage" class="mb-2" style="white-space: pre-line;"></p>' +
                '        <p id="defectDojoBulkSummary" class="small text-muted mb-2"></p>' +
                '        <div id="defectDojoBulkConsentWrap" class="d-none">' +
                '          <label class="form-label small">Type <strong>YES</strong> to confirm sending' +
                '            <span id="defectDojoBulkConsentAction">these findings</span> to DefectDojo' +
                '            <span id="defectDojoBulkConsentAgain"></span>:</label>' +
                '          <input type="text" id="defectDojoBulkConsentInput" class="form-control" ' +
                '                 autocomplete="off" placeholder="YES">' +
                '        </div>' +
                '      </div>' +
                '      <div class="modal-footer">' +
                '        <button type="button" class="btn btn-outline-secondary" data-bs-dismiss="modal">Cancel</button>' +
                '        <button type="button" class="btn btn-primary d-none" id="defectDojoBulkConfirm">' +
                '          <i class="fas fa-paper-plane"></i> Send to DefectDojo' +
                '        </button>' +
                '        <button type="button" class="btn btn-warning d-none" id="defectDojoBulkConfirmOverride">' +
                '          <i class="fas fa-paper-plane"></i> <span id="defectDojoBulkOverrideLabel">Re-send</span>' +
                '        </button>' +
                '        <button type="button" class="btn btn-outline-secondary d-none" data-bs-dismiss="modal" ' +
                '                id="defectDojoBulkDone">Close</button>' +
                '      </div>' +
                '    </div>' +
                '  </div>' +
                '</div>';
            $('body').append(html);
        }
        var el = document.getElementById('defectDojoBulkModal');
        if (window.bootstrap && el) {
            ddModalInstance = new bootstrap.Modal(el, {backdrop: 'static', keyboard: false});
        }
        return ddModalInstance;
    }

    function showMessage(message, opts) {
        opts = opts || {};
        var m = ensureDefectDojoModal();
        $('#defectDojoBulkMessage').text(message);
        $('#defectDojoBulkSummary').text(opts.summary || '');
        $('#defectDojoBulkConsentWrap').addClass('d-none');
        $('#defectDojoBulkConsentInput').val('');
        $('#defectDojoBulkConfirm').addClass('d-none');
        $('#defectDojoBulkConfirmOverride').addClass('d-none');
        $('#defectDojoBulkDone').addClass('d-none');
        if (opts.requireConsent) {
            $('#defectDojoBulkConsentWrap').removeClass('d-none');
            $('#defectDojoBulkConsentAction').text(opts.consentActionPhrase || 'these findings');
            $('#defectDojoBulkConsentAgain').text(opts.consentAgainPhrase || '');
            $('#defectDojoBulkConfirmOverride').removeClass('d-none');
            $('#defectDojoBulkOverrideLabel').text(opts.overrideLabel || 'Re-send');
        } else if (opts.confirm) {
            $('#defectDojoBulkConfirm').removeClass('d-none');
        } else {
            $('#defectDojoBulkDone').removeClass('d-none');
        }
        if (m) m.show();
    }

    /**
     * Bootstrap-styled toast. Falls back to a tiny custom toast if Bootstrap
     * is unavailable for any reason.
     */
    function ensureToastContainer() {
        if ($('#bulkToastContainer').length) return;
        $('body').append(
            '<div id="bulkToastContainer" aria-live="polite" aria-atomic="true" ' +
            'class="position-fixed top-0 end-0 p-3" style="z-index: 10800;"></div>'
        );
    }

    function showToast(opts) {
        opts = opts || {};
        ensureToastContainer();
        var variant = opts.variant || 'primary';
        var title = opts.title || '';
        var body = opts.body || '';
        var id = 'btoast-' + Date.now();
        var html = '' +
            '<div id="' + id + '" class="toast align-items-center text-bg-' + variant +
            ' border-0 mb-2" role="alert" aria-live="assertive" aria-atomic="true">' +
            '  <div class="d-flex">' +
            '    <div class="toast-body">' +
            (title ? ('<strong class="me-2">' + title + '</strong>') : '') +
            '<span>' + body + '</span>' +
            '    </div>' +
            '    <button type="button" class="btn-close btn-close-white me-2 m-auto" ' +
            '            data-bs-dismiss="toast" aria-label="Close"></button>' +
            '  </div>' +
            '</div>';
        var $el = $(html);
        $('#bulkToastContainer').append($el);
        try {
            var t = new bootstrap.Toast($el[0], {delay: opts.delay || 6500});
            t.show();
            $el[0].addEventListener('hidden.bs.toast', function () { $el.remove(); });
        } catch (e) {
            $el.addClass('show').css('display', 'block');
            setTimeout(function () { $el.remove(); }, opts.delay || 6500);
        }
    }

    function postDefectDojoBulk(payload) {
        var reportId = $('#bulk-action-select').data('report-id');
        var csrf = $('input[name=csrfmiddlewaretoken]:first').val();
        var body = new URLSearchParams();
        Object.keys(payload).forEach(function (k) {
            var v = payload[k];
            if (Array.isArray(v)) {
                v.forEach(function (vv) { body.append(k, vv); });
            } else {
                body.append(k, v);
            }
        });
        return fetch('/scan-reports/' + reportId + '/bulk-defectdojo-import/', {
            method: 'POST',
            headers: {'Content-Type': 'application/x-www-form-urlencoded', 'X-CSRFToken': csrf},
            body: body
        });
    }

    function runBulkDefectDojoImport(ids, forceFlag) {
        showMessage('Sending ' + ids.length + ' finding(s) to DefectDojo...', {
            summary: 'Please wait while the API call completes.'
        });
        var payload = {
            finding_ids: ids,
            force: forceFlag ? 'true' : 'false'
        };
        if (forceFlag) payload.duplicate_ack = 'YES';
        postDefectDojoBulk(payload).then(function (response) {
            return response.json().then(function (data) { return {status: response.status, data: data}; });
        }).then(function (out) {
            if (out.status === 200 && out.data && out.data.ok) {
                handleBulkImportResult(out.data);
            } else if (out.status === 409 && out.data && out.data.requires_consent) {
                promptForDuplicateConsent(ids, out.data);
            } else {
                handleBulkImportResult(out.data || {});
            }
        }).catch(function (error) {
            showMessage('DefectDojo import failed: ' + error, {confirm: false});
            showToast({
                variant: 'danger', title: 'DefectDojo import failed',
                body: String(error)
            });
        });
    }

    function handleBulkImportResult(data) {
        var results = data.results || [];
        var imported = results.filter(function (row) { return row.status === 'imported'; });
        var duplicates = results.filter(function (row) { return row.status === 'duplicate'; });
        var errors = results.filter(function (row) { return row.status === 'error'; });

        var summary = [];
        if (data.imported_count !== undefined) summary.push(data.imported_count + ' imported');
        if (data.duplicate_count) summary.push(data.duplicate_count + ' duplicates');
        if (data.error_count) summary.push(data.error_count + ' errors');

        var lines = [];
        if (imported.length) {
            lines.push('Imported (' + imported.length + '):');
            imported.slice(0, 10).forEach(function (r) {
                var id = r.defectdojo_id ? ' (DefectDojo #' + r.defectdojo_id + ')' : '';
                lines.push('  \u2022 ' + r.title + id);
            });
            if (imported.length > 10) lines.push('  \u2026and ' + (imported.length - 10) + ' more.');
        }
        if (duplicates.length) {
            lines.push('Already imported (' + duplicates.length + '):');
            duplicates.slice(0, 10).forEach(function (r) {
                lines.push('  \u2022 ' + r.title);
            });
            if (duplicates.length > 10) lines.push('  \u2026and ' + (duplicates.length - 10) + ' more.');
        }
        if (errors.length) {
            lines.push('Errors (' + errors.length + '):');
            errors.slice(0, 5).forEach(function (r) {
                lines.push('  \u2022 ' + r.title + ' \u2014 ' + r.message);
            });
            if (errors.length > 5) lines.push('  \u2026and ' + (errors.length - 5) + ' more.');
        }
        if (!lines.length) lines.push('No findings were processed.');

        var variant = 'primary';
        var title = 'DefectDojo import complete';
        if (errors.length && !imported.length) {
            variant = 'danger';
            title = 'DefectDojo import failed';
        } else if (errors.length) {
            variant = 'warning';
            title = 'DefectDojo import finished with errors';
        } else if (duplicates.length && !imported.length) {
            variant = 'info';
            title = 'All selected findings already imported';
        } else if (imported.length) {
            variant = 'success';
            title = 'Sent to DefectDojo';
        }
        showToast({
            variant: variant,
            title: title,
            body: summary.join(' \u00b7 '),
            delay: 9000
        });

        var detail = lines.join('\n');
        showMessage(detail, {confirm: false});

        if (imported.length || duplicates.length) {
            // Defer page refresh so the user gets to see the toast
            setTimeout(function () { window.location.reload(); }, 1800);
        }
    }

    function promptForDuplicateConsent(ids, data) {
        var dupCount = data.duplicate_count || 0;
        var newCount = ids.length - dupCount;
        var summaryParts = [];
        if (newCount) summaryParts.push(newCount + ' new');
        if (dupCount) summaryParts.push(dupCount + ' already sent');

        showMessage(
            (data.message || 'Some of the selected findings are already imported.'),
            {
                summary: summaryParts.join(' \u00b7 '),
                requireConsent: true,
                consentActionPhrase: (
                    newCount ? 'the ' + newCount + ' new finding(s)' :
                    'the selected findings'
                ),
                consentAgainPhrase: (dupCount ? ' again' : ''),
                overrideLabel: (
                    dupCount ? 'Re-send duplicates' : 'Confirm'
                )
            }
        );

        $('#defectDojoBulkConsentInput').off('input').on('input', function () {
            var typed = $(this).val().trim().toUpperCase();
            var btn = $('#defectDojoBulkConfirmOverride');
            btn.prop('disabled', typed !== 'YES');
        });

        $('#defectDojoBulkConfirmOverride').off('click').on('click', function () {
            var typed = $('#defectDojoBulkConsentInput').val().trim().toUpperCase();
            if (typed !== 'YES') {
                showToast({
                    variant: 'warning',
                    title: 'Confirmation required',
                    body: 'Type YES to confirm re-sending duplicates.'
                });
                return;
            }
            runBulkDefectDojoImport(ids, true);
        });
    }

    function startBulkDefectDojoFlow(ids) {
        // For each selected row, flag duplicates immediately so the user is
        // warned before we even talk to the server.
        var sel = getSelectedFindings();
        if (sel.alreadyImportedRows.length === 0) {
            var ok = window.confirm('Send ' + ids.length + ' finding(s) to DefectDojo now?');
            if (!ok) return;
            runBulkDefectDojoImport(ids, false);
            return;
        }
        // Ask the server to confirm state (in case the cache is stale),
        // then drive the consent flow.
        showMessage('Checking which finding(s) were already sent...', {confirm: false});
        postDefectDojoBulk({finding_ids: ids, preview: '1'})
            .then(function (r) { return r.json(); })
            .then(function (data) {
                var dup = data.duplicate_count || 0;
                var pending = data.pending_count || 0;
                if (dup === 0) {
                    runBulkDefectDojoImport(ids, false);
                    return;
                }
                promptForDuplicateConsent(ids, {
                    duplicate_count: dup,
                    message: (
                        pending + ' new finding(s) and ' + dup +
                        ' already-sent. Re-sending the duplicate(s) will create a ' +
                        'new record in DefectDojo \u2014 type YES to confirm.'
                    )
                });
            })
            .catch(function (err) {
                showMessage('Could not preview DefectDojo state: ' + err, {confirm: false});
            });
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
        } else if (action === 'defectdojo') {
            var selectedRows = $('.finding-checkbox:checked').closest('tr');
            var hasFalsePositive = selectedRows.filter(function () {
                return $(this).find('.finding-status-badge').text().trim() === 'False positive';
            }).length > 0;
            if (hasFalsePositive) {
                var fpOk = window.confirm('The selection includes false-positive findings. Import them to DefectDojo?');
                if (!fpOk) return;
            }
            startBulkDefectDojoFlow(ids);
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
            } else if (v === 'defectdojo') {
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

        // Re-affirm the consent button gets disabled until YES is typed
        $(document).on('shown.bs.modal', '#defectDojoBulkModal', function () {
            var $input = $('#defectDojoBulkConsentInput');
            if ($input.length && !$input.parent().hasClass('d-none')) {
                $input.focus();
            }
            var $btn = $('#defectDojoBulkConfirmOverride');
            if (!$btn.hasClass('d-none')) {
                $btn.prop('disabled', $input.val().trim().toUpperCase() !== 'YES');
            } else {
                $btn.prop('disabled', false);
            }
        });

        updateBulkUI();
    });
})(jQuery);
