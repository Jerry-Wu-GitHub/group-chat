/**
 * 简单的 HTML 转义工具，避免把渲染细节散落到各处。
 */

/**
 * 转义 HTML 文本内容。
 *
 * @param {unknown} value 原始值
 * @returns {string}
 */
export function escapeHtml(value) {
    return String(value ?? '')
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#39;');
}

/**
 * 转义 HTML 属性值（额外处理换行，便于放入 srcdoc）。
 *
 * @param {unknown} value 原始值
 * @returns {string}
 */
export function escapeAttribute(value) {
    return escapeHtml(value)
        .replace(/\n/g, '&#10;')
        .replace(/\r/g, '&#13;');
}
