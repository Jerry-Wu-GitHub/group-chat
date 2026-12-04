/**
 * 轻量提示条状态。
 */

import { reactive } from 'vue';

let nextId = 1;

export const toastState = reactive({
    items: [],
});

/**
 * 显示一条提示。
 *
 * @param {string} message 提示文案
 * @param {'info'|'success'|'error'} [kind] 提示类型
 * @param {number} [duration] 显示时长，单位：毫秒
 * @returns {void}
 */
export function showToast(message, kind = 'info', duration = 2600) {
    const id = nextId;
    nextId += 1;
    toastState.items.push({ id, message, kind });
    window.setTimeout(() => {
        const index = toastState.items.findIndex((item) => item.id === id);
        if (index >= 0) {
            toastState.items.splice(index, 1);
        }
    }, duration);
}
