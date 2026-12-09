/**
 * Rich Text Editor with Preview Mode
 * 
 * Converts rich text editor textareas into professional preview-mode editors.
 * - Shows rendered HTML in preview mode
 * - Switches to edit mode for editing
 * - Shows toolbar only in edit mode
 * - Supports image uploads and drag-and-drop
 */

class RichTextPreviewEditor {
    constructor(container) {
        this.container = container;
        this.textarea = container.querySelector('textarea');
        this.toolbar = container.querySelector('.rich-text-toolbar');
        this.hintsBox = container.querySelector('.rich-text-hints');
        this.contentBox = container.querySelector('.rich-text-content');
        this.isEditMode = false;

        if (!this.textarea) return;

        this.init();
    }

    init() {
        this.container.classList.add('preview-ready');

        // Create preview element
        this.previewBox = document.createElement('div');
        this.previewBox.className = 'rich-text-preview';
        this.previewBox.setAttribute('data-placeholder', 'Click to add content...');
        
        // Insert preview before textarea
        this.contentBox.insertBefore(this.previewBox, this.textarea);

        // Set initial content
        this.updatePreview();

        // Start in preview mode intentionally
        this.textarea.style.display = 'none';

        // Event listeners
        this.previewBox.addEventListener('click', () => this.enterEditMode());
        this.textarea.addEventListener('blur', () => this.exitEditMode());
        this.textarea.addEventListener('input', () => this.updatePreview());
        this.textarea.addEventListener('paste', (e) => this.handlePaste(e));
        this.textarea.addEventListener('drop', (e) => this.handleDrop(e));
        this.textarea.addEventListener('dragover', (e) => this.handleDragOver(e));
        this.textarea.addEventListener('dragleave', () => this.handleDragLeave());

        // Prevent toolbar buttons from blurring textarea
        this.toolbar?.querySelectorAll('.btn-format').forEach(btn => {
            btn.addEventListener('click', (e) => {
                e.preventDefault();
                this.textarea.focus();
                return false;
            });
        });
    }

    updatePreview() {
        const content = this.textarea.value.trim();
        
        if (!content) {
            this.previewBox.classList.add('empty');
            this.previewBox.innerHTML = '';
        } else {
            this.previewBox.classList.remove('empty');
            this.previewBox.innerHTML = this.sanitizeHtml(content);
        }
    }

    enterEditMode() {
        if (this.isEditMode) return;
        this.isEditMode = true;
        this.container.classList.add('edit-mode');
        this.previewBox.style.display = 'none';
        this.textarea.style.display = 'block';
        this.textarea.focus();
    }

    exitEditMode() {
        if (!this.isEditMode) return;
        this.isEditMode = false;
        this.container.classList.remove('edit-mode');
        this.textarea.style.display = 'none';
        this.previewBox.style.display = 'block';
        this.updatePreview();
    }

    sanitizeHtml(html) {
        // Create a temporary DOM element
        const temp = document.createElement('div');
        temp.innerHTML = html;

        // Define allowed tags and attributes
        const allowedTags = ['p', 'br', 'strong', 'b', 'em', 'i', 'u', 'a', 'ul', 'ol', 'li', 'img', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'blockquote'];
        const allowedAttrs = {
            'a': ['href', 'title'],
            'img': ['src', 'alt', 'title', 'style', 'class'],
            '*': ['style', 'class']
        };

        // Sanitize recursively
        this.sanitizeNode(temp, allowedTags, allowedAttrs);

        return temp.innerHTML;
    }

    sanitizeNode(node, allowedTags, allowedAttrs) {
        // Process all child nodes
        for (let i = node.children.length - 1; i >= 0; i--) {
            const child = node.children[i];
            const tagName = child.tagName.toLowerCase();

            // Remove disallowed tags but keep content
            if (!allowedTags.includes(tagName)) {
                while (child.firstChild) {
                    node.insertBefore(child.firstChild, child);
                }
                node.removeChild(child);
            } else {
                // Remove disallowed attributes
                const allowed = allowedAttrs[tagName] || allowedAttrs['*'] || [];
                const attrs = Array.from(child.attributes);
                attrs.forEach(attr => {
                    if (!allowed.includes(attr.name)) {
                        child.removeAttribute(attr.name);
                    }
                });

                // Recursively sanitize child's children
                this.sanitizeNode(child, allowedTags, allowedAttrs);

                // Security: Check href for javascript: and data: protocols
                if (tagName === 'a' && child.href && (child.href.startsWith('javascript:') || child.href.startsWith('data:'))) {
                    child.removeAttribute('href');
                }

                // Security: Check img src
                if (tagName === 'img' && child.src && (child.src.startsWith('javascript:') || child.src.startsWith('data:text/html'))) {
                    child.removeAttribute('src');
                }
            }
        }
    }

    handlePaste(e) {
        // Let browser handle paste, but update preview
        setTimeout(() => this.updatePreview(), 10);
    }

    handleDrop(e) {
        e.preventDefault();
        this.container.classList.remove('drag-over');
    }

    handleDragOver(e) {
        e.preventDefault();
        this.container.classList.add('drag-over');
    }

    handleDragLeave() {
        this.container.classList.remove('drag-over');
    }
}

// Initialize all rich text editors when DOM is ready
document.addEventListener('DOMContentLoaded', function() {
    document.querySelectorAll('.rich-text-editor').forEach(container => {
        new RichTextPreviewEditor(container);
    });
});
