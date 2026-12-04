/**
 * 颜色工具：十六进制转 HSL、根据成员 ID 生成稳定的头像颜色。
 */

/**
 * 将 6 位十六进制颜色转换为 HSL 分量。
 *
 * @param {string} hex 形如 "#00d47a" 或 "00d47a"
 * @returns {{ h: number, s: number, l: number } | null} 解析失败返回 null
 */
export function hexToHsl(hex) {
    const match = /^#?([a-f\d]{6})$/i.exec(hex || '');
    if (!match) return null;

    const intValue = parseInt(match[1], 16);
    const red = ((intValue >> 16) & 0xff) / 255;
    const green = ((intValue >> 8) & 0xff) / 255;
    const blue = (intValue & 0xff) / 255;

    const max = Math.max(red, green, blue);
    const min = Math.min(red, green, blue);
    const lightness = (max + min) / 2;

    let hue = 0;
    let saturation = 0;

    if (max !== min) {
        const delta = max - min;
        saturation = lightness > 0.5
            ? delta / (2 - max - min)
            : delta / (max + min);

        switch (max) {
            case red:
                hue = (green - blue) / delta + (green < blue ? 6 : 0);
                break;
            case green:
                hue = (blue - red) / delta + 2;
                break;
            default:
                hue = (red - green) / delta + 4;
                break;
        }
        hue /= 6;
    }

    return {
        h: Math.round(hue * 360),
        s: Math.round(saturation * 100),
        l: Math.round(lightness * 100),
    };
}

/**
 * 根据字符串生成稳定的色相。
 *
 * @param {string} value 任意字符串（通常为成员 ID）
 * @returns {number} 0 到 359 的色相
 */
export function hashHue(value) {
    let hash = 0;
    const text = String(value || '');
    for (let index = 0; index < text.length; index += 1) {
        hash = (hash * 31 + text.charCodeAt(index)) >>> 0;
    }
    return hash % 360;
}

/**
 * 根据成员 ID 生成头像背景色。
 *
 * @param {string} memberId 成员 ID
 * @returns {string} CSS 颜色值
 */
export function colorFromId(memberId) {
    const hue = hashHue(memberId);
    return `hsl(${hue}, 58%, 46%)`;
}

/**
 * 取昵称首字符作为头像文字。
 *
 * @param {string} name 昵称
 * @returns {string} 首字符
 */
export function avatarLetter(name) {
    const text = String(name || '?').trim();
    return text ? text[0].toUpperCase() : '?';
}
