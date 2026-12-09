/*
 * rich_text_editor.js
 * ------------------------------------------------------------------
 * Enhanced rich text editor with toolbar, image paste support, and
 * drag-and-drop functionality for the Finding form.
 *
 * Features:
 *   - Toolbar buttons for text formatting (bold, italic, underline, lists, etc.)
 *   - Image paste detection and upload
 *   - Drag-and-drop image support
 *   - Visual feedback for image uploads
 *   - Automatic image insertion after successful upload
 */
(function (window) {
    'use strict';

    class RichTextEditor {
        constructor(editorId, findingUuid, scanReportUuid) {
            this.editorId = editorId;
            this.editorElement = document.getElementById(editorId);
            this.findingUuid = findingUuid || null;
            this.scanReportUuid = scanReportUuid || null;
            this.history = [];
            this.historyIndex = -1;
            this.isApplyingHistory = false;
            this.previewElement = null;
            this.isPreviewMode = false;

            if (!this.editorElement) {
                console.warn(`[RichTextEditor] Editor ${editorId} not found`);
                return;
            }

            this.textareaId = this.editorElement.querySelector('textarea')?.id;
            this.textarea = this.editorElement.querySelector('textarea');
            this.spinnerElement = this.editorElement.querySelector('.image-upload-spinner');

            if (!this.textarea) {
                console.warn(`[RichTextEditor] Textarea not found in ${editorId}`);
                return;
            }

            this.init();
        }

        init() {
            this.setupToolbar();
            this.setupImagePaste();
            this.setupDragDrop();
            this.setupTextarea();
            this.setupPreview();
            // Default state: editor is in edit mode (textarea visible, preview hidden).
            // The matching CSS rules in scan_reports.css use the
            // .rich-text-editor.edit-mode / .rich-text-editor.preview-ready
            // classes to swap visibility.
            this.editorElement.classList.add('edit-mode');
            this.pushHistorySnapshot();
        }

        /**
         * Setup toolbar button click handlers
         */
        setupToolbar() {
            const buttons = this.editorElement.querySelectorAll('.btn-format');
            buttons.forEach((btn) => {
                btn.addEventListener('click', (e) => {
                    e.preventDefault();
                    this.handleToolbarClick(btn);
                });
            });
        }

        /**
         * Handle toolbar button clicks
         */
        handleToolbarClick(btn) {
            const cmd = btn.dataset.cmd;
            if (!cmd) return;

            // Focus textarea to ensure commands work
            this.textarea.focus();

            switch (cmd) {
                case 'bold':
                case 'italic':
                case 'underline':
                    this.execCommand(cmd, false, null);
                    break;
                case 'insertUnorderedList':
                    this.insertList('unordered');
                    break;
                case 'insertOrderedList':
                    this.insertList('ordered');
                    break;
                case 'createLink':
                    this.createLink();
                    break;
                case 'insertImage':
                    this.triggerImageUpload();
                    break;
                case 'undo':
                    this.undo();
                    break;
                case 'redo':
                    this.redo();
                    break;
                case 'insertTable':
                    if (window.SSDLCTextEditor && window.SSDLCTextEditor.openTablePicker) {
                        window.SSDLCTextEditor.openTablePicker(btn, this.textarea);
                    }
                    break;
                case 'preview':
                    this.togglePreview();
                    break;
            }
        }

        /**
         * Execute a contentEditable command (for supported browsers)
         * Note: textareas don't support contentEditable commands, so we insert
         * formatted text manually using markdown-like syntax
         */
        execCommand(command, showUI, value) {
            // For textarea elements, we'll provide visual feedback and use markdown
            // syntax internally. For now, we'll just show a message.
            const format = this.getFormatSymbol(command);
            if (format) {
                this.wrapSelectedText(...format);
            }
        }

        /**
         * Get markdown symbols for formatting commands
         */
        getFormatSymbol(command) {
            const map = {
                bold: ['**', '**'],
                italic: ['*', '*'],
                underline: ['__', '__'],
            };
            return map[command] || null;
        }

        /**
         * Wrap selected text with formatting symbols
         */
        wrapSelectedText(prefix, suffix) {
            const start = this.textarea.selectionStart;
            const end = this.textarea.selectionEnd;
            const selectedText = this.textarea.value.substring(start, end);
            const beforeText = this.textarea.value.substring(0, start);
            const afterText = this.textarea.value.substring(end);

            this.textarea.value = beforeText + prefix + selectedText + suffix + afterText;

            // Re-select the wrapped text
            this.textarea.selectionStart = start + prefix.length;
            this.textarea.selectionEnd = end + prefix.length;
            this.textarea.focus();
            this.notifyContentChanged();
        }

        /**
         * Insert unordered/ordered list markers for selected lines
         */
        insertList(type) {
            const start = this.textarea.selectionStart;
            const end = this.textarea.selectionEnd;
            const selectedText = this.textarea.value.substring(start, end);
            const beforeText = this.textarea.value.substring(0, start);
            const afterText = this.textarea.value.substring(end);

            const lines = (selectedText || 'List item').split('\n');
            const listText = lines
                .map((line, index) => {
                    const content = line.trim() || 'List item';
                    if (type === 'ordered') {
                        return `${index + 1}. ${content}`;
                    }
                    return `- ${content}`;
                })
                .join('\n');

            this.textarea.value = beforeText + listText + afterText;
            this.textarea.selectionStart = start;
            this.textarea.selectionEnd = start + listText.length;
            this.textarea.focus();
            this.notifyContentChanged();
        }

        /**
         * Create a link prompt and insert
         */
        createLink() {
            const url = prompt('Enter URL:', 'https://');
            if (url && url !== 'https://') {
                const start = this.textarea.selectionStart;
                const end = this.textarea.selectionEnd;
                const selectedText = this.textarea.value.substring(start, end) || 'Link';
                const beforeText = this.textarea.value.substring(0, start);
                const afterText = this.textarea.value.substring(end);

                // Use markdown link format
                const linkText = `[${selectedText}](${url})`;
                this.textarea.value = beforeText + linkText + afterText;

                this.textarea.selectionStart = start;
                this.textarea.selectionEnd = start + linkText.length;
                this.textarea.focus();
                this.notifyContentChanged();
            }
        }

        /**
         * Trigger image file upload dialog
         */
        triggerImageUpload() {
            const fileInput = document.createElement('input');
            fileInput.type = 'file';
            fileInput.accept = 'image/*';
            fileInput.addEventListener('change', (e) => {
                const file = e.target.files[0];
                if (file) {
                    this.uploadImage(file, 'toolbar-upload');
                }
            });
            fileInput.click();
        }

        /**
         * Setup paste event handler for images
         */
        setupImagePaste() {
            this.textarea.addEventListener('paste', (e) => {
                const items = (e.clipboardData || e.originalEvent.clipboardData)?.items;
                if (!items) return;

                // Some clipboard implementations expose the same image more than once.
                // Upload only the first image item for each paste event.
                for (const item of items) {
                    if (item.type && item.type.indexOf('image/') === 0) {
                        const file = item.getAsFile();
                        if (file) {
                            e.preventDefault();
                            this.uploadImage(file, 'paste');
                        }
                        return;
                    }
                }
            });
        }

        /**
         * Setup drag and drop handler for images
         */
        setupDragDrop() {
            this.editorElement.addEventListener('dragover', (e) => {
                e.preventDefault();
                e.stopPropagation();
                this.editorElement.classList.add('drag-over');
            });

            this.editorElement.addEventListener('dragleave', (e) => {
                e.preventDefault();
                e.stopPropagation();
                if (e.target === this.editorElement) {
                    this.editorElement.classList.remove('drag-over');
                }
            });

            this.editorElement.addEventListener('drop', (e) => {
                e.preventDefault();
                e.stopPropagation();
                this.editorElement.classList.remove('drag-over');

                const files = Array.from(e.dataTransfer.files).filter(
                    (f) => f.type && f.type.indexOf('image/') === 0
                );

                files.forEach((file) => {
                    this.uploadImage(file, 'drag-drop');
                });
            });
        }

        /**
         * Setup textarea focus styling
         */
        setupTextarea() {
            this.textarea.addEventListener('input', () => {
                if (!this.isApplyingHistory) {
                    this.pushHistorySnapshot();
                }
                this.updatePreview();
            });

            this.textarea.addEventListener('focus', () => {
                this.editorElement.style.borderColor = '#80bdff';
            });

            this.textarea.addEventListener('blur', () => {
                this.editorElement.style.borderColor = '#dee2e6';
            });
        }

        /**
         * Add preview area and initialize state. Visibility is controlled
         * by the .rich-text-editor.edit-mode / .rich-text-editor.preview-ready
         * classes on the editor element (see scan_reports.css).
         */
        setupPreview() {
            const contentBox = this.editorElement.querySelector('.rich-text-content');
            if (!contentBox || !this.textarea) return;

            const preview = document.createElement('div');
            preview.className = 'rich-text-preview';
            preview.setAttribute('data-placeholder', 'No content to preview yet.');

            contentBox.insertBefore(preview, this.textarea);
            this.previewElement = preview;
            this.updatePreview();
        }

        /**
         * Toggle between edit mode and preview mode.
         * Uses CSS class-based toggling (preview-ready / edit-mode) on the
         * editor element so that the !important rules on
         * .rich-text-textarea don't override the hide/show state. The matching
         * rules are defined in scan_reports.css:
         *   .rich-text-editor.preview-ready .rich-text-content textarea { display: none; }
         *   .rich-text-editor.edit-mode     .rich-text-preview          { display: none; }
         */
        togglePreview() {
            if (!this.previewElement) return;

            this.isPreviewMode = !this.isPreviewMode;
            const previewBtn = this.editorElement.querySelector('.btn-format[data-cmd="preview"]');

            if (this.isPreviewMode) {
                this.updatePreview();
                this.editorElement.classList.remove('edit-mode');
                this.editorElement.classList.add('preview-ready');
                if (previewBtn) previewBtn.classList.add('active');
            } else {
                this.editorElement.classList.remove('preview-ready');
                this.editorElement.classList.add('edit-mode');
                if (previewBtn) previewBtn.classList.remove('active');
                this.textarea.focus();
            }
        }

        /**
         * Render preview HTML with markdown-to-HTML conversion and sanitization.
         * The toolbar inserts markdown syntax (**bold**, *italic*, __underline__,
         * - lists, [text](url)) which must be converted to HTML so the
         * `.rich-text-preview` CSS rules can style it.
         */
        updatePreview() {
            if (!this.previewElement) return;

            const raw = (this.textarea.value || '').trim();
            if (!raw) {
                this.previewElement.classList.add('empty');
                this.previewElement.innerHTML = '';
                return;
            }

            this.previewElement.classList.remove('empty');
            const converted = this.markdownToHtml(raw);
            this.previewElement.innerHTML = this.sanitizeHtml(converted);
        }

        /**
         * Escape user-provided text before applying markdown transformations.
         * This neutralises any HTML the user may have typed so that only
         * the explicit markdown tokens become live markup. Sanitization
         * still runs after this to keep things safe.
         */
        escapeHtml(str) {
            return String(str)
                .replace(/&/g, '&amp;')
                .replace(/</g, '&lt;')
                .replace(/>/g, '&gt;')
                .replace(/"/g, '&quot;')
                .replace(/'/g, '&#39;');
        }

        /**
         * Convert the markdown-like syntax produced by the toolbar into
         * real HTML so the preview can style it.
         *
         * Supported tokens (matching the toolbar output):
         *   **text**   -> <strong>   (bold button)
         *   __text__   -> <u>        (underline button)
         *   *text*     -> <em>       (italic button)
         *   [label](url) -> <a>      (link button)
         *   - item     -> <ul><li>   (unordered list button)
         *   1. item    -> <ol><li>   (ordered list button)
         *   blank line -> paragraph break
         */
        markdownToHtml(input) {
            // 1. Extract & protect <img> tags so the rest of the pipeline
            //    doesn't mangle their attributes (especially the inline
            //    style and src that the image uploader inserts).
            const imgPlaceholders = [];
            let working = String(input).replace(/<img\b[^>]*>/gi, (match) => {
                const idx = imgPlaceholders.length;
                imgPlaceholders.push(match);
                return `\u0000IMG${idx}\u0000`;
            });

            // 2. Extract & protect <br> tags the same way so any
            //    line-break tokens the user has typed (or the toolbar
            //    has inserted) are rendered as live markup in the
            //    preview instead of being shown as the literal text
            //    "<br>". The placeholder always restores to a clean
            //    `<br>` so that variants like `<br />` or `<br/>` get
            //    normalised.
            const brPlaceholders = [];
            working = working.replace(/<br\s*\/?>/gi, () => {
                const idx = brPlaceholders.length;
                brPlaceholders.push('<br>');
                return `\u0000BR${idx}\u0000`;
            });

            // 3. Escape any other HTML the user may have typed.
            working = this.escapeHtml(working);

            // 4. Restore the protected <img> / <br> tags verbatim.
            working = working.replace(/\u0000IMG(\d+)\u0000/g, (_, n) => imgPlaceholders[Number(n)]);
            working = working.replace(/\u0000BR(\d+)\u0000/g, (_, n) => brPlaceholders[Number(n)]);

            // 5. Markdown links: [label](url). The label is already escaped
            //    from step 3, so it can be inserted as text content. We
            //    validate the URL with a permissive but safe regex.
            working = working.replace(
                /\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/gi,
                (_match, label, url) => {
                    const safeUrl = url.replace(/"/g, '&quot;');
                    return `<a href="${safeUrl}" target="_blank" rel="noopener noreferrer">${label}</a>`;
                }
            );

            // 6. Bold (**text**) before italic so asterisks are not consumed
            //    twice. The toolbar emits ** for bold.
            working = working.replace(/\*\*([^*\n]+)\*\*/g, '<strong>$1</strong>');

            // 7. Underline (__text__) is what the toolbar produces for
            //    underline (see getFormatSymbol('underline') in this file).
            //    Run this BEFORE italic so single underscores are not
            //    consumed by the italic rule when they appear as part
            //    of the underline pair.
            working = working.replace(/__([^_\n]+)__/g, '<u>$1</u>');

            // 8. Italic (*text*) — single asterisk, not part of a pair.
            working = working.replace(/(^|[^*])\*([^*\n]+)\*(?=$|[^*])/g, '$1<em>$2</em>');

            // 9. Lists: split on blank lines so consecutive "- item" lines
            //    group into a single <ul>.
            const blocks = working.split(/\n{2,}/);
            const html = blocks.map((block) => this.renderBlock(block)).join('');

            return html;
        }

        /**
         * Render a single text block. A block may be a list (lines starting
         * with "- " or "1. ") or a plain paragraph. Newlines within a
         * paragraph become <br>.
         */
        renderBlock(block) {
            const lines = block.split('\n');
            const isUnordered = lines.every((l) => /^- /.test(l));
            const isOrdered = lines.every((l) => /^\d+\.\s/.test(l));

            const table = this.renderTable(lines);
            if (table) return table;

            if (isUnordered) {
                const items = lines.map((l) => `<li>${l.replace(/^-\s+/, '')}</li>`).join('');
                return `<ul>${items}</ul>`;
            }
            if (isOrdered) {
                const items = lines.map((l) => `<li>${l.replace(/^\d+\.\s+/, '')}</li>`).join('');
                return `<ol>${items}</ol>`;
            }

            // Plain paragraph: preserve single newlines as <br>.
            return `<p>${lines.join('<br>')}</p>`;
        }

        /**
         * Markdown pipe table:  | A | B |  /  | --- | --- |  /  | 1 | 2 |
         * Cell text is already HTML-escaped by markdownToHtml, so it is
         * inserted as-is. Returns null when the block is not a table.
         */
        renderTable(lines) {
            const rows = lines.map((l) => l.trim()).filter(Boolean);
            const isRow = (l) => l.startsWith('|') && l.endsWith('|') && l.length > 1;
            const isSep = (l) => /^\|(\s*:?-{3,}:?\s*\|)+$/.test(l);
            if (rows.length < 2 || !rows.every(isRow) || !isSep(rows[1])) return null;
            const cells = (l) => l.slice(1, -1).split('|').map((c) => c.trim());
            const head = cells(rows[0]);
            const body = rows.slice(2).map((r) => {
                const c = cells(r);
                return '<tr>' + head.map((_, i) => `<td>${c[i] || ''}</td>`).join('') + '</tr>';
            }).join('');
            return '<table><thead><tr>' + head.map((h) => `<th>${h}</th>`).join('') +
                   '</tr></thead><tbody>' + body + '</tbody></table>';
        }

        sanitizeHtml(html) {
            const temp = document.createElement('div');
            temp.innerHTML = html;

            const allowedTags = ['p', 'br', 'strong', 'b', 'em', 'i', 'u', 'a', 'ul', 'ol', 'li', 'img', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'blockquote', 'pre', 'code', 'table', 'thead', 'tbody', 'tr', 'th', 'td'];
            const allowedAttrs = {
                a: ['href', 'title', 'target', 'rel'],
                img: ['src', 'alt', 'title', 'style', 'class'],
                '*': ['style', 'class'],
            };

            this.sanitizeNode(temp, allowedTags, allowedAttrs);
            return temp.innerHTML;
        }

        sanitizeNode(node, allowedTags, allowedAttrs) {
            for (let i = node.children.length - 1; i >= 0; i--) {
                const child = node.children[i];
                const tagName = child.tagName.toLowerCase();

                if (!allowedTags.includes(tagName)) {
                    while (child.firstChild) {
                        node.insertBefore(child.firstChild, child);
                    }
                    node.removeChild(child);
                    continue;
                }

                const allowed = allowedAttrs[tagName] || allowedAttrs['*'] || [];
                Array.from(child.attributes).forEach((attr) => {
                    if (!allowed.includes(attr.name)) {
                        child.removeAttribute(attr.name);
                    }
                });

                if (tagName === 'a') {
                    const href = (child.getAttribute('href') || '').trim().toLowerCase();
                    if (href.startsWith('javascript:') || href.startsWith('data:')) {
                        child.removeAttribute('href');
                    }
                }

                if (tagName === 'img') {
                    const src = (child.getAttribute('src') || '').trim().toLowerCase();
                    if (src.startsWith('javascript:') || src.startsWith('data:text/html')) {
                        child.removeAttribute('src');
                    }
                }

                this.sanitizeNode(child, allowedTags, allowedAttrs);
            }
        }

        /**
         * Prevent accidental duplicate uploads for the same file in a short period.
         */
        isDuplicateUpload(file, source) {
            if (!file) return false;
            if (!window.__ssdlcRecentUploads) {
                window.__ssdlcRecentUploads = new Map();
            }

            const key = `${this.editorId}:${source}:${file.type}:${file.size}:${file.lastModified || 0}`;
            const now = Date.now();
            const previous = window.__ssdlcRecentUploads.get(key);

            window.__ssdlcRecentUploads.set(key, now);

            window.__ssdlcRecentUploads.forEach((timestamp, mapKey) => {
                if (now - timestamp > 10000) {
                    window.__ssdlcRecentUploads.delete(mapKey);
                }
            });

            return typeof previous === 'number' && (now - previous) < 1500;
        }

        /**
         * Upload image file.
         *
         * When `this.findingUuid` is set the image is written directly to
         * the finding's permanent media folder. Otherwise — when a
         * `scanReportUuid` is available — the image is staged under the
         * user's per-session staging area and the URL is rewritten to
         * the permanent path on Finding save (see FindingForm.save()).
         */
        uploadImage(file, source) {
            if (!this.findingUuid && !this.scanReportUuid) {
                this.showMessage('Cannot upload image: no Finding or Scan Report context', true);
                return;
            }

            if (this.isDuplicateUpload(file, source)) {
                return;
            }

            this.showSpinner(true);

            // Use the existing SSDLCDImageUpload if available
            if (window.SSDLCDImageUpload && window.SSDLCDImageUpload.uploadImageFile) {
                const options = this.findingUuid
                    ? null
                    : { scanReportUuid: this.scanReportUuid };
                const promise = options
                    ? window.SSDLCDImageUpload.uploadImageFile(null, file, source, options)
                    : window.SSDLCDImageUpload.uploadImageFile(this.findingUuid, file, source);

                promise
                    .then((url) => {
                        this.insertImageMarkdown(url);
                        this.showMessage('Image uploaded successfully', false);
                    })
                    .catch((err) => {
                        this.showMessage(err.message || 'Image upload failed', true);
                    })
                    .finally(() => {
                        this.showSpinner(false);
                    });
            } else {
                this.showMessage('Image upload not available', true);
                this.showSpinner(false);
            }
        }

        /**
         * Insert image HTML into the textarea. The image's inline
         * `display:block` style is what places it on its own line in the
         * preview — we deliberately do NOT wrap it with literal `<br>`
         * tags, because the preview's markdown-to-HTML pipeline would
         * otherwise display the `<br>` text verbatim.
         */
        insertImageMarkdown(url) {
            const position = this.textarea.selectionStart;
            const beforeText = this.textarea.value.substring(0, position);
            const afterText = this.textarea.value.substring(position);

            const safeUrl = url.replace(/"/g, '&quot;');
            const imageHtml = `<img src="${safeUrl}" alt="uploaded-image" class="finding-image" style="display:block; max-width: 100%; margin: 0.75rem auto;" />\n`;
            this.textarea.value = beforeText + imageHtml + afterText;

            // Move cursor after the image
            this.textarea.selectionStart = position + imageHtml.length;
            this.textarea.selectionEnd = position + imageHtml.length;
            this.textarea.focus();

            // Trigger input event to mark form as dirty
            this.textarea.dispatchEvent(new Event('input', { bubbles: true }));
        }

        pushHistorySnapshot() {
            const currentValue = this.textarea.value;
            if (this.historyIndex >= 0 && this.history[this.historyIndex] === currentValue) {
                return;
            }

            if (this.historyIndex < this.history.length - 1) {
                this.history = this.history.slice(0, this.historyIndex + 1);
            }

            this.history.push(currentValue);
            if (this.history.length > 50) {
                this.history.shift();
            }
            this.historyIndex = this.history.length - 1;
        }

        undo() {
            if (this.historyIndex <= 0) return;
            this.historyIndex -= 1;
            this.applyHistoryValue(this.history[this.historyIndex]);
        }

        redo() {
            if (this.historyIndex >= this.history.length - 1) return;
            this.historyIndex += 1;
            this.applyHistoryValue(this.history[this.historyIndex]);
        }

        applyHistoryValue(value) {
            this.isApplyingHistory = true;
            this.textarea.value = value;
            const end = value.length;
            this.textarea.selectionStart = end;
            this.textarea.selectionEnd = end;
            this.textarea.focus();
            this.notifyContentChanged();
            this.isApplyingHistory = false;
        }

        notifyContentChanged() {
            this.textarea.dispatchEvent(new Event('input', { bubbles: true }));
        }

        /**
         * Show upload spinner
         */
        showSpinner(show) {
            if (this.spinnerElement) {
                if (show) {
                    this.spinnerElement.classList.add('active');
                    this.spinnerElement.style.display = 'block';
                } else {
                    this.spinnerElement.classList.remove('active');
                    this.spinnerElement.style.display = 'none';
                }
            }
        }

        /**
         * Show user message
         */
        showMessage(message, isError) {
            // Use existing toast system if available
            if (window.SSDLCDImageUpload && window.SSDLCDImageUpload.toast) {
                window.SSDLCDImageUpload.toast(message, isError);
            } else {
                console.log(`[RichTextEditor] ${isError ? 'ERROR' : 'INFO'}: ${message}`);
            }
        }

        /**
         * Set the finding UUID (for new findings created via form)
         */
        setFindingUuid(uuid) {
            this.findingUuid = uuid || null;
        }

        /**
         * Set the scan report UUID used as the staging key when the
         * Finding has not been saved yet.
         */
        setScanReportUuid(uuid) {
            this.scanReportUuid = uuid || null;
        }

        /**
         * Convert markdown to HTML and sanitize it. Exposed as a STATIC
         * method so that the read-only detail page can use exactly the
         * same renderer that the editor's preview uses, keeping both
         * displays perfectly in sync.
         *
         * Usage from a template (see finding_detail.html):
         *   <div class="reading-content">
         *     {{ value|RichTextRender }}
         *   </div>
         *
         * The function falls back to a tiny regex-based implementation
         * when no DOM is available (e.g., when called from a Node
         * test), but in the browser it uses the rich text editor's
         * proper markdown-to-HTML + sanitizer pipeline so both the
         * edit-page preview and the detail page render identically.
         */
        static renderPreviewHtml(input) {
            if (input === null || input === undefined) return '';
            const raw = String(input);
            if (!raw.trim()) return '';

            // If we have a DOM (browser context), use the full pipeline.
            if (typeof document !== 'undefined') {
                const helper = new RichTextEditor.__Renderer();
                return helper.sanitizeHtml(helper.markdownToHtml(raw));
            }

            // Fallback for non-browser environments (tests, SSR, etc.).
            return RichTextEditor.__fallbackRender(raw);
        }

        /**
         * Fallback renderer used only when `document` is unavailable.
         * Applies the same markdown-to-HTML rules as the main pipeline
         * but skips the DOM-based sanitizer.
         */
        static __fallbackRender(input) {
            const escapeHtml = (s) => String(s)
                .replace(/&/g, '&amp;')
                .replace(/</g, '&lt;')
                .replace(/>/g, '&gt;')
                .replace(/"/g, '&quot;')
                .replace(/'/g, '&#39;');

            // Protect <img> and <br> tags from being escaped.
            const imgPlaceholders = [];
            const brPlaceholders = [];
            let work = String(input).replace(/<img\b[^>]*>/gi, (m) => {
                const idx = imgPlaceholders.length;
                imgPlaceholders.push(m);
                return `\u0000IMG${idx}\u0000`;
            });
            work = work.replace(/<br\s*\/?>/gi, () => {
                const idx = brPlaceholders.length;
                brPlaceholders.push('<br>');
                return `\u0000BR${idx}\u0000`;
            });

            let out = escapeHtml(work);
            out = out.replace(/\u0000IMG(\d+)\u0000/g, (_, n) => imgPlaceholders[Number(n)]);
            out = out.replace(/\u0000BR(\d+)\u0000/g, (_, n) => brPlaceholders[Number(n)]);
            out = out.replace(
                /\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/gi,
                (_m, label, url) =>
                    `<a href="${url.replace(/"/g, '&quot;')}" target="_blank" rel="noopener noreferrer">${label}</a>`
            );
            out = out.replace(/\*\*([^*\n]+)\*\*/g, '<strong>$1</strong>');
            out = out.replace(/__([^_\n]+)__/g, '<u>$1</u>');
            out = out.replace(/(^|[^*])\*([^*\n]+)\*(?=$|[^*])/g, '$1<em>$2</em>');
            const blocks = out.split(/\n{2,}/);
            return blocks.map((block) => {
                const lines = block.split('\n');
                if (lines.every((l) => /^- /.test(l))) {
                    return '<ul>' + lines.map((l) => `<li>${l.replace(/^-\s+/, '')}</li>`).join('') + '</ul>';
                }
                if (lines.every((l) => /^\d+\.\s/.test(l))) {
                    return '<ol>' + lines.map((l) => `<li>${l.replace(/^\d+\.\s+/, '')}</li>`).join('') + '</ol>';
                }
                return `<p>${lines.join('<br>')}</p>`;
            }).join('');
        }
    }

    /**
     * Internal helper that exposes the markdown-to-HTML + sanitizer
     * pipeline as a throwaway instance. Used by the static
     * `renderPreviewHtml` method so that both the editor's preview
     * and the detail page share the SAME conversion logic.
     */
    RichTextEditor.__Renderer = class __Renderer {
        constructor() {}
        markdownToHtml(input) { return new RichTextEditor().markdownToHtml(input); }
        sanitizeHtml(html) { return new RichTextEditor().sanitizeHtml(html); }
    };

    // Initialize all rich text editors on page load
    window.initializeRichTextEditors = function (findingUuid, scanReportUuid) {
        const editors = document.querySelectorAll('.rich-text-editor');
        editors.forEach((editor) => {
            const editorId = editor.id;
            window[`editor_${editorId}`] = new RichTextEditor(editorId, findingUuid, scanReportUuid);
        });
    };

    // Also expose the class globally for manual initialization
    window.RichTextEditor = RichTextEditor;
})(window);
