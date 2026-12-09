/*
 * image_upload.js
 * ------------------------------------------------------------------
 * Image upload helpers for the Scan Reports / Findings feature (Task 3).
 *
 * Provides:
 *   - handleImagePaste(event, findingUuid, onInserted)
 *   - handleDragDrop(event, findingUuid, onInserted)
 *
 * Both helpers:
 *   1. Extract image data from the clipboard / drop event
 *   2. Build a FormData instance
 *   3. POST it to one of:
 *        a) `/api/findings/{findingUuid}/upload-image/`  (when a UUID is
 *           available — image is stored under the finding's media folder)
 *        b) `/api/findings/stage-image/`                (when only a
 *           scan_report_uuid is available — image is staged and the
 *           FindingForm rewrites the URL on save)
 *   4. On success, call `onInserted(url)` so the caller can insert
 *      an `<img src="...">` into the editor (or wherever it belongs)
 *   5. On failure, show a user-visible toast / console.error
 *
 * All functions are exposed on `window.SSDLCDImageUpload` so they can be
 * referenced from inline `onpaste`/`ondrop` handlers if needed.
 */
(function (window) {
    'use strict';

    const UPLOAD_BASE = '/api/findings/';
    const STAGE_URL = `${UPLOAD_BASE}stage-image/`;

    function getCookie(name) {
        const value = `; ${document.cookie}`;
        const parts = value.split(`; ${name}=`);
        if (parts.length === 2) return parts.pop().split(';').shift();
        return null;
    }

    function csrfToken() {
        // Prefer the dedicated CSRF input rendered by Django's {% csrf_token %}
        const input = document.querySelector('[name=csrfmiddlewaretoken]');
        if (input && input.value) return input.value;
        return getCookie('csrftoken');
    }

    /**
     * Determine an approximate, browser-supported file-type extension from a
     * MIME type (e.g. image/png -> png).  Returns `png` as a sensible default.
     */
    function extensionFromMime(mime) {
        if (!mime) return 'png';
        const parts = mime.split('/');
        return parts.length === 2 ? parts[1].split('+')[0] : 'png';
    }

    /**
     * Upload a single image File to the finding's upload endpoint.
     *
     * If `findingUuid` is supplied, the image is written directly into
     * the finding's permanent media folder. Otherwise — and when
     * `scanReportUuid` is supplied — the image is staged under the
     * user's per-session staging area and the URL is rewritten to the
     * permanent path on FindingForm save.
     *
     * @param {string|null} findingUuid
     * @param {File|Blob} file  - the image to upload
     * @param {string} [description='']
     * @param {object} [options]
     * @param {string} [options.scanReportUuid]  - required when
     *     `findingUuid` is not provided.
     * @returns {Promise<string>} resolves with the uploaded image URL
     */
    function uploadImageFile(findingUuid, file, description, options) {
        description = description || '';
        options = options || {};

        // Ensure the File has a usable name (Blob objects from clipboard may not).
        if (!file.name) {
            const ext = extensionFromMime(file.type);
            file = new File([file], `pasted_${Date.now()}.${ext}`, { type: file.type });
        }

        const formData = new FormData();
        formData.append('image', file);
        if (description) {
            formData.append('description', description);
        }

        let url;
        if (findingUuid) {
            url = `${UPLOAD_BASE}${findingUuid}/upload-image/`;
        } else {
            const scanReportUuid = options.scanReportUuid;
            if (!scanReportUuid) {
                return Promise.reject(
                    new Error('Either findingUuid or scanReportUuid is required.')
                );
            }
            formData.append('scan_report_uuid', scanReportUuid);
            url = STAGE_URL;
        }

        const headers = {};
        const token = csrfToken();
        if (token) headers['X-CSRFToken'] = token;

        return fetch(url, {
            method: 'POST',
            credentials: 'same-origin',
            headers: headers,
            body: formData,
        })
            .then((resp) => {
                // Both 2xx and 4xx responses are JSON; 5xx may be a text page.
                if (!resp.ok && resp.status >= 500) {
                    return resp.text().then((txt) => {
                        throw new Error(`Server error ${resp.status}: ${txt}`);
                    });
                }
                return resp.json().then((body) => ({ status: resp.status, body: body }));
            })
            .then(({ status, body }) => {
                if (status >= 200 && status < 300 && body && body.success) {
                    return body.url;
                }
                const msg = (body && body.message) || `Upload failed (status ${status})`;
                throw new Error(msg);
            });
    }

    /**
     * Insert an `<img>` element into the supplied CKEditor instance.
     * Falls back to a DOM insert into the target element if no editor is given.
     */
    function insertIntoEditor(editor, url) {
        if (editor && typeof editor.insertHtml === 'function') {
            editor.insertHtml(`<img src="${url}" alt="" class="finding-image" /><br />`);
            return true;
        }
        return false;
    }

    /**
     * Show a brief user-visible toast message. Re-uses Bootstrap toast if
     * available; otherwise emits a console log.
     */
    function toast(message, isError) {
        if (isError) {
            console.error('[SSDLC] ' + message);
        } else {
            console.log('[SSDLC] ' + message);
        }
        // If a #ssdlc-toast container is present, also show a visible alert.
        const holder = document.getElementById('ssdlc-toast');
        if (holder) {
            const cls = isError ? 'alert-danger' : 'alert-success';
            const div = document.createElement('div');
            div.className = `alert ${cls} m-2`;
            div.textContent = message;
            holder.appendChild(div);
            setTimeout(() => div.remove(), 4000);
        }
    }

    /**
     * Spinner control: shows/hides a `.image-upload-spinner` element that the
     * caller may render next to the editor.
     */
    function showSpinner(state) {
        document.querySelectorAll('.image-upload-spinner').forEach((el) => {
            el.style.display = state ? 'inline-block' : 'none';
        });
    }

    function safeOnInserted(onInserted, url) {
        if (typeof onInserted === 'function') {
            try { onInserted(url); } catch (e) { console.error(e); }
        }
    }

    /**
     * Handle a "paste" event. Looks for image data in the clipboard and uploads
     * each image in turn.
     *
     * @param {ClipboardEvent} event - the paste event
     * @param {string|null} findingUuid
     * @param {function} [onInserted]  - callback(url, editor)
     * @param {object} [editor]        - CKEditor instance, optional
     * @param {object} [options]       - forwarded to uploadImageFile
     * @param {string} [options.scanReportUuid] - staged upload target
     */
    function handleImagePaste(event, findingUuid, onInserted, editor, options) {
        if (!findingUuid && !(options && options.scanReportUuid)) return;
        const items = (event.clipboardData || event.originalEvent.clipboardData || {}).items;
        if (!items) return;

        let foundImage = false;
        for (const item of items) {
            if (item.type && item.type.indexOf('image/') === 0) {
                foundImage = true;
                const file = item.getAsFile();
                if (!file) continue;
                event.preventDefault();
                showSpinner(true);
                uploadImageFile(findingUuid, file, 'pasted', options)
                    .then((url) => {
                        if (editor) insertIntoEditor(editor, url);
                        safeOnInserted(onInserted, url);
                        toast('Image uploaded', false);
                    })
                    .catch((err) => {
                        toast(err.message || 'Image upload failed', true);
                    })
                    .finally(() => showSpinner(false));
            }
        }
        // If a paste contains no image, leave default behaviour alone so text
        // pastes still work.
        if (!foundImage) return;
    }

    /**
     * Handle a "drop" event. Validates dropped files, upload each image, and
     * insert the returned URLs into the editor.
     *
     * @param {DragEvent} event - the drop event
     * @param {string|null} findingUuid
     * @param {function} [onInserted]  - callback(url, editor)
     * @param {object} [editor]        - CKEditor instance, optional
     * @param {object} [options]       - forwarded to uploadImageFile
     * @param {string} [options.scanReportUuid] - staged upload target
     */
    function handleDragDrop(event, findingUuid, onInserted, editor, options) {
        if (!findingUuid && !(options && options.scanReportUuid)) return;
        if (!event.dataTransfer || !event.dataTransfer.files) return;

        const files = Array.from(event.dataTransfer.files).filter(
            (f) => f.type && f.type.indexOf('image/') === 0
        );
        if (files.length === 0) return;

        event.preventDefault();
        showSpinner(true);
        const uploads = files.map((file) => {
            const description = file.name.replace(/\.[^.]+$/, '');
            return uploadImageFile(findingUuid, file, description, options)
                .then((url) => {
                    if (editor) insertIntoEditor(editor, url);
                    safeOnInserted(onInserted, url);
                })
                .catch((err) => toast(err.message || 'Image upload failed', true));
        });

        Promise.all(uploads).finally(() => {
            showSpinner(false);
            toast('Image(s) uploaded', false);
        });
    }

    // Expose helpers globally.
    window.SSDLCDImageUpload = {
        uploadImageFile: uploadImageFile,
        insertIntoEditor: insertIntoEditor,
        handleImagePaste: handleImagePaste,
        handleDragDrop: handleDragDrop,
        toast: toast,
    };
})(window);
