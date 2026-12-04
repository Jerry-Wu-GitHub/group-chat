/**
 * 主题、强调色与字体的应用工具。
 *
 * 这些函数不依赖 Pinia / Vue 上下文，可在挂载前调用以避免主题闪烁。
 */

import { hexToHsl } from './color.js';

/**
 * 应用主题并更新解析后的明暗状态。
 *
 * @param {'light'|'system'|'dark'} theme 主题
 * @returns {void}
 */
export function applyTheme(theme) {
    const htmlElement = document.documentElement;
    htmlElement.setAttribute('data-theme', theme);

    const resolved = theme === 'system'
        ? (window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light')
        : theme;
    htmlElement.setAttribute('data-resolved-theme', resolved);
}

/**
 * 应用强调色。
 *
 * @param {string} hexColor 形如 "#00d47a"
 * @returns {void}
 */
export function applyAccentColor(hexColor) {
    const hsl = hexToHsl(hexColor);
    if (!hsl) return;
    const rootStyle = document.documentElement.style;
    rootStyle.setProperty('--accent-h', String(hsl.h));
    rootStyle.setProperty('--accent-s', `${hsl.s}%`);
    rootStyle.setProperty('--accent-l', `${hsl.l}%`);

    // 浅强调色上白字对比度不足，按明度切换自己消息气泡的文字颜色。
    rootStyle.setProperty(
        '--bubble-self-text',
        hsl.l >= 58 ? '#142018' : '#ffffff',
    );

    // 选区使用强调色的互补色，并在明暗上与原色拉开差距，
    // 避免在同样使用强调色的自己消息气泡上难以辨认。
    const selectionHue = (hsl.h + 180) % 360;
    const selectionSaturation = Math.max(hsl.s, 60);
    const selectionLightness = hsl.l > 55 ? 32 : 66;
    rootStyle.setProperty(
        '--selection-bg',
        `hsl(${selectionHue}, ${selectionSaturation}%, ${selectionLightness}%)`,
    );
    rootStyle.setProperty(
        '--selection-text',
        selectionLightness > 55 ? '#141712' : '#ffffff',
    );
}

/**
 * 应用字体与字号偏好。
 *
 * @param {object} preferences 偏好设置
 * @param {number} preferences.fontSize 正文字号（px）
 * @param {string} preferences.groupTitleFont 群名 / 群组标题字体
 * @param {string} preferences.markdownFont Markdown 正文字体
 * @param {string} preferences.codeFont 代码字体
 * @returns {void}
 */
export function applyTypography(preferences) {
    const rootStyle = document.documentElement.style;
    const fontSize = Number(preferences.fontSize) || 15;
    rootStyle.setProperty('--font-size-base', `${Math.min(22, Math.max(12, fontSize))}px`);
    if (preferences.groupTitleFont) {
        rootStyle.setProperty('--font-group-title', preferences.groupTitleFont);
    }
    if (preferences.markdownFont) {
        rootStyle.setProperty('--font-markdown', preferences.markdownFont);
    }
    if (preferences.codeFont) {
        rootStyle.setProperty('--font-code', preferences.codeFont);
    }
}
