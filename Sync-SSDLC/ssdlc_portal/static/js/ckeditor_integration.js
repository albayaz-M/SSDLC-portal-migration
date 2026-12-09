/*
 * ckeditor_integration.js
 * ------------------------------------------------------------------
 * Wires up django-ckeditor instances for the Finding rich-text fields
 * (issue_details, dev_team_justification, appsec_validation) to the
 * finding-scoped image-upload endpoint added in Task 3.
 *
 * Usage (include after image_upload.js):
 *
 *     <script src="/static/js/image_upload.js"></script>
 *     <script src="/static/js/ckeditor_integration.js"></script>
 *     <script>
 *       // `findingUuid` must be supplied by the template (the Finding's UUID
 *       // once it has been created; for new-findings forms where there's no
 *       // Finding row yet, omit / pass null and uploads will be deferred).
 *       SSDLCDCKEditor.bindAllEditors('1234-...-uuid');
 *     </script>
 *
 * What this file does:
 *   1. Listens for ckeditor 'instanceReady' events globally.
 *   2. For each editor instance:
 *      - Attaches `on('paste')` and `on('drop')` handlers that route image
 *        data through `SSDLCDImageUpload` (which posts to
 *        `/api/findings/{findingUuid}/upload-image/`).
 *      - Inserts the returned `<img>` into the editor on success.
 *      - Shows a spinner placeholder while the upload is in flight.
 *   3. Skips upload logic entirely when `findingUuid` is null/empty (e.g.
 *      when creating a brand-new Finding that has no UUID yet — images can be
 *      added after the Finding is saved).
 *
 * Designed to coexist with django-ckeditor's automatic widget initialisation.
 */
(function (window) {
    'use strict';

    if (!window.CKEDITOR) {
        // django-ckeditor not loaded on this page — nothing to wire up.
        return;
    }

    let currentFindingUuid = null;

    function bindEditor(editor) {
        if (!editor) return;
        if (editor.__ssdlc_image_upload_wired) return;
        editor.__ssdlc_image_upload_wired = true;

        // Paste handler — detects clipboard image data and uploads it.
        editor.on('paste', function (event) {
            if (!currentFindingUuid) return;
            if (!window.SSDLCDImageUpload) return;

            const data = event.data || {};
            const html = data.dataValue || '';
            // Look for <img src="data:..."> entries typically inserted by CKEditor
            // when pasting an image; the data URL form won't work with our
            // storage, so we intercept and replace it.
            const dataUrlMatch = /<img[^>]+src="data:image\/([^;]+);base64,([^"]+)"[^>]*>/i.exec(html);
            if (dataUrlMatch) {
                const mime = 'image/' + dataUrlMatch[1];
                const base64 = dataUrlMatch[2];
                const byteString = atob(base64);
                const buf = new Uint8Array(byteString.length);
                for (let i = 0; i < byteString.length; i++) buf[i] = byteString.charCodeAt(i);
                const blob = new Blob([buf], { type: mime });
                const file = new File([blob], `pasted_${Date.now()}.${dataUrlMatch[1]}`, { type: mime });

                // Prevent default paste insertion of the data: URL; we will
                // insert the uploaded URL ourselves on success.
                event.cancel();

                SSDLCDImageUpload.uploadImageFile(currentFindingUuid, file, 'pasted')
                    .then((url) => {
                        SSDLCDImageUpload.insertIntoEditor(editor, url);
                        SSDLCDImageUpload.toast('Image uploaded', false);
                    })
                    .catch((err) => {
                        SSDLCDImageUpload.toast(err.message || 'Image upload failed', true);
                    });
                return;
            }

            // Also support the native clipboard API path (when CKEditor
            // doesn't already convert to data: URL). Defer to image_upload.js.
            if (event.data && event.data.dataTransfer && event.data.dataTransfer.$.clipboardData) {
                const items = event.data.dataTransfer.$.clipboardData.items;
                if (items && items.length) {
                    for (const item of items) {
                        if (item.type && item.type.indexOf('image/') === 0) {
                            event.cancel();
                            SSDLCDImageUpload.handleImagePaste(
                                event.data.dataTransfer.$,
                                currentFindingUuid,
                                (url) => SSDLCDImageUpload.insertIntoEditor(editor, url),
                                editor
                            );
                            return;
                        }
                    }
                }
            }
        });

        // Drop handler — drops of image files onto the editor.
        editor.on('contentDom', function () {
            const editable = editor.editable && editor.editable();
            const doc = editable ? editable.getDocument() : null;
            const target = doc ? doc.$ : null;
            if (!target) return;
            if (target.__ssdlc_drop_wired) return;
            target.__ssdlc_drop_wired = true;

            target.addEventListener('drop', function (ev) {
                if (!currentFindingUuid) return;
                if (!window.SSDLCDImageUpload) return;
                if (!ev.dataTransfer || !ev.dataTransfer.files) return;
                const files = Array.from(ev.dataTransfer.files).filter(
                    (f) => f.type && f.type.indexOf('image/') === 0
                );
                if (files.length === 0) return;
                ev.preventDefault();
                files.forEach((file) => {
                    const description = file.name.replace(/\.[^.]+$/, '');
                    SSDLCDImageUpload.uploadImageFile(currentFindingUuid, file, description)
                        .then((url) => {
                            SSDLCDImageUpload.insertIntoEditor(editor, url);
                            SSDLCDImageUpload.toast('Image uploaded', false);
                        })
                        .catch((err) => {
                            SSDLCDImageUpload.toast(err.message || 'Image upload failed', true);
                        });
                });
            });
        });
    }

    // Wire up any new editor instance.
    window.CKEDITOR.on('instanceReady', function (evt) {
        bindEditor(evt.editor);
    });

    // Also wire already-created editors (defensive).
    if (window.CKEDITOR.instances) {
        Object.values(window.CKEDITOR.instances).forEach(bindEditor);
    }

    window.SSDLCDCKEditor = {
        /**
         * Bind image upload support to all CKEditor instances on the page.
         * Call this once per Finding form template.
         * @param {string|null} findingUuid
         */
        bindAllEditors: function (findingUuid) {
            currentFindingUuid = findingUuid || null;
            if (window.CKEDITOR.instances) {
                Object.values(window.CKEDITOR.instances).forEach(bindEditor);
            }
        },
        setFindingUuid: function (uuid) {
            currentFindingUuid = uuid || null;
        },
    };
})(window);
