/**
 * Markdown 渲染后的 DOM 后处理：KaTeX 数学公式与 Mermaid 图表。
 */

import renderMathInElement from 'katex/contrib/auto-render';
import mermaid from 'mermaid';

let mermaidTheme = '';
let mermaidSequence = 0;

/**
 * 在指定容器内渲染数学公式。
 *
 * @param {HTMLElement} root 容器元素
 * @returns {void}
 */
export function renderMathInElementTree(root) {
    if (!root) return;
    renderMathInElement(root, {
        delimiters: [
            { left: '\\[', right: '\\]', display: true },
            { left: '\\(', right: '\\)', display: false },
        ],
        throwOnError: false,
        errorColor: '#e5484d',
    });
}

/**
 * 确保 Mermaid 使用当前主题初始化。
 *
 * @returns {void}
 */
function ensureMermaidInitialized() {
    const resolvedTheme = document.documentElement.getAttribute('data-resolved-theme') || 'light';
    if (mermaidTheme === resolvedTheme) return;
    mermaid.initialize({
        startOnLoad: false,
        securityLevel: 'loose',
        theme: resolvedTheme === 'dark' ? 'dark' : 'default',
    });
    mermaidTheme = resolvedTheme;
}

/**
 * 渲染容器内的所有 Mermaid 占位块。
 *
 * @param {HTMLElement} root 容器元素
 * @returns {Promise<void>}
 */
export async function renderMermaidBlocks(root) {
    if (!root) return;
    ensureMermaidInitialized();

    const canvases = root.querySelectorAll('[data-mermaid-code]');
    for (const canvas of canvases) {
        if (canvas.dataset.mermaidRendered === 'true') continue;
        const code = canvas.dataset.mermaidCode || '';
        if (!code.trim()) {
            canvas.dataset.mermaidRendered = 'true';
            continue;
        }
        try {
            mermaidSequence += 1;
            const renderId = `mermaid-${Date.now()}-${mermaidSequence}`;
            const { svg } = await mermaid.render(renderId, code);
            canvas.innerHTML = svg;
            canvas.dataset.mermaidRendered = 'true';
        } catch (error) {
            console.warn('Mermaid 渲染失败:', error);
            canvas.innerHTML = '<div class="mermaid-error">Mermaid 渲染失败</div>';
            canvas.dataset.mermaidRendered = 'true';
        }
    }
}

/**
 * 执行全部后处理。
 *
 * @param {HTMLElement} root 容器元素
 * @returns {Promise<void>}
 */
export async function renderMarkdownPost(root) {
    if (!root) return;
    renderMathInElementTree(root);
    await renderMermaidBlocks(root);
}
