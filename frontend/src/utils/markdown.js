/**
 * Markdown 渲染：把原始文本转换为 HTML 字符串。
 *
 * 特性：
 * - 代码块高亮（highlight.js）与复制按钮；
 * - Mermaid 代码块输出占位容器，挂载后由 markdown-post.js 渲染；
 * - 数学公式先替换为占位符，挂载后由 KaTeX 渲染；
 * - 可选择是否允许原始 HTML；若允许且开启脚本，则用 sandbox iframe 隔离。
 */

import MarkdownIt from 'markdown-it';
import hljs from 'highlight.js';

import { escapeHtml, escapeAttribute } from './escape.js';

/** @type {Map<string, MarkdownIt>} */
const instanceCache = new Map();

/**
 * 获取（或创建）指定配置的 markdown-it 实例。
 *
 * @param {boolean} allowHtml 是否允许原始 HTML
 * @param {boolean} allowScripts 是否允许 HTML 内的脚本
 * @returns {MarkdownIt}
 */
function getInstance(allowHtml, allowScripts) {
    const key = `${allowHtml}:${allowScripts}`;
    if (instanceCache.has(key)) return instanceCache.get(key);

    const md = new MarkdownIt({
        html: allowHtml,
        linkify: true,
        breaks: true,
        typographer: false,
    });
    md.renderer.rules.fence = renderFenceBlock;

    if (allowHtml && allowScripts) {
        md.renderer.rules.html_block = (tokens, index) => renderHtmlFrame(tokens[index].content);
        md.renderer.rules.html_inline = (tokens, index) => renderHtmlFrame(tokens[index].content);
    }

    instanceCache.set(key, md);
    return md;
}

/**
 * 高亮一段代码。
 *
 * @param {string} code 代码文本
 * @param {string} language 语言名
 * @returns {string} 高亮后的 HTML
 */
function highlightCode(code, language) {
    try {
        if (language && hljs.getLanguage(language)) {
            return hljs.highlight(code, { language }).value;
        }
        return hljs.highlightAuto(code).value;
    } catch {
        return escapeHtml(code);
    }
}

const MERMAID_TOKEN_PATTERN = /(%%.*$)|("(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*')|(\b(?:graph|flowchart|sequenceDiagram|classDiagram|stateDiagram(?:-v2)?|erDiagram|journey|gantt|pie|quadrantChart|requirementDiagram|gitGraph|mindmap|timeline|subgraph|end|direction|participant|actor|note|loop|alt|else|opt|par|and|rect|autonumber|activate|deactivate|title|section|dateFormat|axisFormat|click|style|classDef|class|linkStyle|link)\b)|(-->|---|--x|--o|-\.-+>?|==+>?|--|->|<-)|(\b\d+(?:\.\d+)?\b)/gmi;

/**
 * 为 Mermaid 源码提供轻量语法高亮。
 *
 * @param {string} code Mermaid 源码
 * @returns {string} 高亮后的 HTML
 */
function highlightMermaid(code) {
    const source = String(code || '');
    let result = '';
    let lastIndex = 0;
    let match;

    MERMAID_TOKEN_PATTERN.lastIndex = 0;
    while ((match = MERMAID_TOKEN_PATTERN.exec(source)) !== null) {
        result += escapeHtml(source.slice(lastIndex, match.index));
        const tokenText = match[0];
        let className = 'hljs-operator';
        if (match[1]) {
            className = 'hljs-comment';
        } else if (match[2]) {
            className = 'hljs-string';
        } else if (match[3]) {
            className = 'hljs-keyword';
        } else if (match[5]) {
            className = 'hljs-number';
        }
        result += `<span class="${className}">${escapeHtml(tokenText)}</span>`;
        lastIndex = MERMAID_TOKEN_PATTERN.lastIndex;
    }
    result += escapeHtml(source.slice(lastIndex));
    return result;
}

/**
 * 渲染 fenced code block。
 *
 * @param {Array} tokens markdown-it token 列表
 * @param {number} index 当前 token 下标
 * @returns {string}
 */
function renderFenceBlock(tokens, index) {
    const token = tokens[index];
    const rawLanguage = token.info ? token.info.trim().split(/\s+/)[0] : '';
    const language = rawLanguage || 'text';

    if (rawLanguage === 'mermaid') {
        return (
            `<div class="mermaid-wrap" data-view="image">` +
                `<div class="mermaid-header">` +
                    `<span>mermaid</span>` +
                    `<div class="mermaid-actions">` +
                        `<button class="mermaid-copy" type="button">复制</button>` +
                        `<button class="mermaid-toggle" type="button">代码</button>` +
                    `</div>` +
                `</div>` +
                `<div class="mermaid-image-pane">` +
                    `<div class="mermaid-canvas" data-mermaid-code="${escapeAttribute(token.content)}">` +
                        `<div class="mermaid-error">正在渲染图表…</div>` +
                    `</div>` +
                `</div>` +
                `<pre class="mermaid-code-pane"><code class="hljs">${highlightMermaid(token.content)}</code></pre>` +
            `</div>\n`
        );
    }

    const highlighted = highlightCode(token.content, rawLanguage);
    return (
        `<div class="code-block">` +
            `<div class="code-block-header">` +
                `<span>${escapeHtml(language)}</span>` +
                `<button class="code-block-copy" type="button">复制</button>` +
            `</div>` +
            `<pre><code class="hljs">${highlighted}</code></pre>` +
        `</div>\n`
    );
}

/**
 * 在 sandbox iframe 中渲染原始 HTML。
 *
 * @param {string} html 原始 HTML
 * @returns {string}
 */
function renderHtmlFrame(html) {
    const documentText = [
        '<!DOCTYPE html><html><head><meta charset="utf-8">',
        '<style>',
        ':root{color-scheme:light dark}',
        'body{margin:0;padding:6px;font-family:system-ui,sans-serif;font-size:14px;line-height:1.6;',
        'color:#1b241e;background:transparent}',
        '@media (prefers-color-scheme:dark){body{color:#e8f1ea}}',
        '</style></head><body>',
        html,
        '</body></html>',
    ].join('');
    return (
        `<iframe class="md-html-frame" sandbox="allow-scripts" ` +
        `srcdoc="${escapeAttribute(documentText)}"></iframe>`
    );
}

/**
 * 移除危险 HTML（脚本、事件处理器、javascript: 链接等）。
 *
 * @param {string} html 原始 HTML
 * @returns {string} 清理后的 HTML
 */
export function sanitizeHtml(html) {
    return String(html || '')
        .replace(/<script\b[^>]*>[\s\S]*?<\/script\s*>/gi, '')
        .replace(/<style\b[^>]*>[\s\S]*?<\/style\s*>/gi, '')
        .replace(/<(iframe|object|embed|link|meta|base|form)\b[^>]*>[\s\S]*?<\/\1\s*>/gi, '')
        .replace(/<(iframe|object|embed|link|meta|base|form)\b[^>]*\/?>/gi, '')
        .replace(/\son[a-z]+\s*=\s*("[^"]*"|'[^']*'|[^\s>]+)/gi, '')
        .replace(/\s(href|src)\s*=\s*("|')\s*javascript:[^"']*\2/gi, ' $1="#"');
}

/**
 * 把原始 Markdown 渲染为 HTML 字符串。
 *
 * @param {string} text 原始 Markdown
 * @param {object} [options]
 * @param {boolean} [options.allowHtml] 是否允许原始 HTML
 * @param {boolean} [options.allowScripts] 是否允许 HTML 中的脚本
 * @returns {string} HTML 字符串
 */
export function renderMarkdownToHtml(text, options = {}) {
    if (!text) return '';
    const allowHtml = Boolean(options.allowHtml);
    const allowScripts = Boolean(options.allowScripts);

    const md = getInstance(allowHtml, allowScripts);

    const fenceSnapshots = [];
    let working = String(text).replace(
        /^([ \t]*)(`{3,}|~{3,})([^\n]*)\n([\s\S]*?)\n\1\2[ \t]*$/gm,
        (match) => {
            const index = fenceSnapshots.length;
            fenceSnapshots.push(match);
            return `FENCEPLACEHOLDER_${index}_END`;
        },
    );

    const mathSnapshots = [];

    working = working.replace(/^\s*\$\$\n([\s\S]+?)\n\s*\$\$$/gm, (_, inner) => {
        const index = mathSnapshots.length;
        mathSnapshots.push(`\\[\n${inner}\n\\]`);
        return `MATHPLACEHOLDER_BLOCK_${index}_END`;
    });

    working = working.replace(/\$\$([^\n]+?)\$\$/g, (_, inner) => {
        const index = mathSnapshots.length;
        mathSnapshots.push(`\\(${inner}\\)`);
        return `MATHPLACEHOLDER_INLINE_${index}_END`;
    });

    working = working.replace(/\$([^\$\n]+?)\$/g, (_, inner) => {
        const index = mathSnapshots.length;
        mathSnapshots.push(`\\(${inner}\\)`);
        return `MATHPLACEHOLDER_INLINE_${index}_END`;
    });

    working = working.replace(/FENCEPLACEHOLDER_(\d+)_END/g, (_, indexString) => {
        return fenceSnapshots[parseInt(indexString, 10)];
    });

    let html = md.render(working);

    html = html.replace(/MATHPLACEHOLDER_BLOCK_(\d+)_END/g, (_, indexString) => {
        return mathSnapshots[parseInt(indexString, 10)];
    });
    html = html.replace(/MATHPLACEHOLDER_INLINE_(\d+)_END/g, (_, indexString) => {
        return mathSnapshots[parseInt(indexString, 10)];
    });

    if (allowHtml && !allowScripts) {
        html = sanitizeHtml(html);
    }

    return html;
}

/**
 * 将一段 Markdown 按空行切分为若干段落，便于逐段懒渲染。
 *
 * 会跳过代码围栏、数学公式块与缩进代码块内部的空行。
 *
 * @param {string} text 原始 Markdown
 * @returns {string[]} 段落列表
 */
export function splitMarkdownBlocks(text) {
    const source = String(text || '').replace(/\r\n/g, '\n');
    if (!source.trim()) return [];

    const lines = source.split('\n');
    const blocks = [];
    let current = [];
    let fenceMarker = null;
    let inMathBlock = false;

    const flush = () => {
        if (current.length) {
            const block = current.join('\n');
            if (block.trim()) blocks.push(block);
            current = [];
        }
    };

    for (const line of lines) {
        const trimmed = line.trim();

        if (fenceMarker) {
            current.push(line);
            if (trimmed.startsWith(fenceMarker)) {
                fenceMarker = null;
            }
            continue;
        }

        if (inMathBlock) {
            current.push(line);
            if (trimmed === '$$') {
                inMathBlock = false;
            }
            continue;
        }

        const fenceMatch = /^[ \t]*(`{3,}|~{3,})/.exec(line);
        if (fenceMatch) {
            fenceMarker = fenceMatch[1];
            current.push(line);
            continue;
        }

        if (trimmed === '$$') {
            inMathBlock = true;
            current.push(line);
            continue;
        }

        if (!trimmed) {
            flush();
            continue;
        }

        current.push(line);
    }

    flush();
    return blocks.length ? blocks : [source];
}

/**
 * 复制文本到剪贴板。
 *
 * @param {string} text 待复制文本
 * @returns {Promise<void>}
 */
export async function copyText(text) {
    const value = String(text ?? '');
    try {
        if (navigator.clipboard && window.isSecureContext) {
            await navigator.clipboard.writeText(value);
            return;
        }
    } catch {
        // 继续使用回退方案。
    }

    const textarea = document.createElement('textarea');
    textarea.value = value;
    textarea.style.position = 'fixed';
    textarea.style.opacity = '0';
    document.body.appendChild(textarea);
    textarea.select();
    try {
        document.execCommand('copy');
    } finally {
        textarea.remove();
    }
}
