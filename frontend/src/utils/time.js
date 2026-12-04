/**
 * 时间格式化与时间分隔判断。
 */

const MINUTE = 60;
const HOUR = 60 * MINUTE;
const DAY = 24 * HOUR;

/**
 * 将秒级时间戳格式化为 HH:mm。
 *
 * @param {number} timestamp 秒级时间戳
 * @returns {string}
 */
export function formatClock(timestamp) {
    const date = new Date(timestamp * 1000);
    return date.toLocaleTimeString('zh-CN', {
        hour: '2-digit',
        minute: '2-digit',
        hour12: false,
    });
}

/**
 * 将秒级时间戳格式化为列表用的简短时间。
 *
 * @param {number} timestamp 秒级时间戳
 * @returns {string}
 */
export function formatListTime(timestamp) {
    if (!timestamp) return '';
    const date = new Date(timestamp * 1000);
    const now = new Date();
    if (isSameDay(date, now)) {
        return formatClock(timestamp);
    }
    const yesterday = new Date(now.getTime() - DAY * 1000);
    if (isSameDay(date, yesterday)) {
        return '昨天';
    }
    if (date.getFullYear() === now.getFullYear()) {
        return `${date.getMonth() + 1}月${date.getDate()}日`;
    }
    return `${date.getFullYear()}/${date.getMonth() + 1}/${date.getDate()}`;
}

/**
 * 将秒级时间戳格式化为完整日期时间。
 *
 * @param {number} timestamp 秒级时间戳
 * @returns {string}
 */
export function formatDateTime(timestamp) {
    if (!timestamp) return '';
    const date = new Date(timestamp * 1000);
    return date.toLocaleString('zh-CN', {
        year: 'numeric',
        month: '2-digit',
        day: '2-digit',
        hour: '2-digit',
        minute: '2-digit',
        second: '2-digit',
        hour12: false,
    });
}

/**
 * 判断两个日期是否为同一天。
 *
 * @param {Date} first
 * @param {Date} second
 * @returns {boolean}
 */
export function isSameDay(first, second) {
    return first.getFullYear() === second.getFullYear()
        && first.getMonth() === second.getMonth()
        && first.getDate() === second.getDate();
}

/**
 * 判断两条消息之间是否需要插入时间分隔。
 *
 * @param {number} previousTimestamp 上一条消息时间
 * @param {number} currentTimestamp 当前消息时间
 * @returns {boolean}
 */
export function needsTimeDivider(previousTimestamp, currentTimestamp) {
    if (!currentTimestamp) return false;
    if (!previousTimestamp) return true;
    return currentTimestamp - previousTimestamp >= 5 * MINUTE;
}

/**
 * 将秒级时间戳转换为 datetime-local 输入框需要的字符串。
 *
 * @param {number} timestamp 秒级时间戳
 * @returns {string}
 */
export function toDatetimeLocal(timestamp) {
    if (!timestamp) return '';
    const date = new Date(timestamp * 1000);
    const pad = (value) => String(value).padStart(2, '0');
    return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`
        + `T${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

/**
 * 将 datetime-local 输入框的值转换为秒级时间戳。
 *
 * @param {string} value 输入框值
 * @returns {number | null}
 */
export function fromDatetimeLocal(value) {
    if (!value) return null;
    const milliseconds = new Date(value).getTime();
    if (Number.isNaN(milliseconds)) return null;
    return milliseconds / 1000;
}
