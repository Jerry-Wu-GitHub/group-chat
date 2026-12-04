/**
 * 消息流：懒加载消息 ID、按需拉取正文、轮询新消息与跳转定位。
 */

import { reactive, ref } from 'vue';

import {
    getMessage,
    listMessageIds,
} from '@/utils/api.js';

const INITIAL_LIMIT = 50;
const PAGE_LIMIT = 50;
const POLL_LIMIT = 100;

/**
 * 创建消息流控制器。
 *
 * @param {object} options 配置
 * @param {() => string} options.getGroupId 当前群组 ID
 * @param {() => string} options.getToken 当前身份令牌
 * @param {(message: object) => void} [options.onMessageSeen] 消息正文加载后的回调
 * @param {(ids: string[]) => void} [options.onNewMessages] 轮询发现新消息时的回调
 * @param {(error: Error) => void} [options.onError] 错误回调
 * @returns {object}
 */
export function useMessageFeed(options) {
    const messageIds = ref([]);
    const messages = reactive(new Map());
    const loadingInitial = ref(false);
    const loadingOlder = ref(false);
    const hasMore = ref(true);

    let generation = 0;
    const pendingFetches = new Set();
    const failedFetches = new Set();

    /**
     * 加载当前群组的最近消息。
     *
     * @returns {Promise<void>}
     */
    async function loadInitial() {
        generation += 1;
        const currentGeneration = generation;
        const groupId = options.getGroupId();
        const token = options.getToken();
        if (!groupId || !token) return;

        loadingInitial.value = true;
        messageIds.value = [];
        messages.clear();
        pendingFetches.clear();
        failedFetches.clear();
        hasMore.value = true;

        try {
            const response = await listMessageIds(groupId, token, {
                order: 'desc',
                limit: INITIAL_LIMIT,
            });
            if (currentGeneration !== generation) return;
            const ids = Array.isArray(response?.data) ? response.data : [];
            messageIds.value = ids.slice().reverse();
            hasMore.value = ids.length >= INITIAL_LIMIT;
        } catch (error) {
            if (currentGeneration === generation) {
                options.onError?.(error);
            }
        } finally {
            if (currentGeneration === generation) {
                loadingInitial.value = false;
            }
        }
    }

    /**
     * 按需加载某条消息的正文。
     *
     * @param {string} messageId 消息 ID
     * @returns {Promise<object|null>}
     */
    async function ensureMessage(messageId) {
        if (!messageId) return null;
        if (messages.has(messageId)) return messages.get(messageId);
        if (failedFetches.has(messageId) || pendingFetches.has(messageId)) {
            return messages.get(messageId) || null;
        }

        pendingFetches.add(messageId);
        const groupId = options.getGroupId();
        const token = options.getToken();
        try {
            const response = await getMessage(groupId, messageId, token);
            const message = response?.data || null;
            if (message) {
                messages.set(messageId, message);
                options.onMessageSeen?.(message);
            }
            return message;
        } catch (error) {
            failedFetches.add(messageId);
            messages.set(messageId, {
                id: messageId,
                unavailable: true,
                reason: error.status === 404 ? '消息已撤回或过期' : '消息不可见',
            });
            return messages.get(messageId);
        } finally {
            pendingFetches.delete(messageId);
        }
    }

    /**
     * 加载更早的一页消息。
     *
     * @returns {Promise<void>}
     */
    async function loadOlder() {
        if (loadingOlder.value || !hasMore.value || messageIds.value.length === 0) {
            return;
        }
        const currentGeneration = generation;
        const firstId = messageIds.value[0];
        loadingOlder.value = true;

        try {
            const firstMessage = await ensureMessage(firstId);
            let beforeTime = firstMessage?.create_at;
            if (!beforeTime) {
                for (const messageId of messageIds.value) {
                    const message = messages.get(messageId);
                    if (message?.create_at) {
                        beforeTime = message.create_at;
                        break;
                    }
                }
            }
            if (!beforeTime) {
                hasMore.value = false;
                return;
            }

            const response = await listMessageIds(
                options.getGroupId(),
                options.getToken(),
                { before: beforeTime, order: 'desc', limit: PAGE_LIMIT },
            );
            if (currentGeneration !== generation) return;

            const ids = Array.isArray(response?.data) ? response.data : [];
            const known = new Set(messageIds.value);
            const olderIds = ids.slice().reverse().filter((id) => !known.has(id));
            messageIds.value = [...olderIds, ...messageIds.value];
            hasMore.value = ids.length >= PAGE_LIMIT;
        } catch (error) {
            if (currentGeneration === generation) {
                options.onError?.(error);
            }
        } finally {
            if (currentGeneration === generation) {
                loadingOlder.value = false;
            }
        }
    }

    /**
     * 轮询最新消息，把新出现的 ID 追加到末尾。
     *
     * @returns {Promise<void>}
     */
    async function pollNew() {
        const currentGeneration = generation;
        const groupId = options.getGroupId();
        const token = options.getToken();
        if (!groupId || !token) return;

        try {
            const response = await listMessageIds(groupId, token, {
                order: 'desc',
                limit: POLL_LIMIT,
            });
            if (currentGeneration !== generation) return;
            const ids = Array.isArray(response?.data) ? response.data : [];
            const known = new Set(messageIds.value);
            const newIds = ids.slice().reverse().filter((id) => !known.has(id));
            if (newIds.length === 0) return;

            messageIds.value = [...messageIds.value, ...newIds];
            options.onNewMessages?.(newIds);
        } catch (error) {
            if (currentGeneration === generation) {
                options.onError?.(error);
            }
        }
    }

    /**
     * 加载指定时间点前后的消息，并返回目标消息 ID。
     *
     * @param {number} timestamp 目标时间戳（秒）
     * @param {string} [targetId] 目标消息 ID
     * @returns {Promise<string|null>}
     */
    async function loadAround(timestamp, targetId = '') {
        generation += 1;
        const currentGeneration = generation;
        loadingInitial.value = true;
        try {
            const beforeResponse = await listMessageIds(
                options.getGroupId(),
                options.getToken(),
                { end: timestamp, order: 'desc', limit: 30 },
            );
            const afterResponse = await listMessageIds(
                options.getGroupId(),
                options.getToken(),
                { after: timestamp, order: 'asc', limit: 30 },
            );
            if (currentGeneration !== generation) return null;

            const beforeIds = Array.isArray(beforeResponse?.data)
                ? beforeResponse.data.slice().reverse()
                : [];
            const afterIds = Array.isArray(afterResponse?.data)
                ? afterResponse.data
                : [];
            const merged = [...new Set([...beforeIds, ...afterIds])];

            messages.clear();
            pendingFetches.clear();
            failedFetches.clear();
            messageIds.value = merged;
            hasMore.value = true;

            let resolvedTarget = targetId;
            if (!resolvedTarget) {
                resolvedTarget = beforeIds[beforeIds.length - 1] || merged[0] || null;
            }
            if (resolvedTarget) {
                await ensureMessage(resolvedTarget);
            }
            return resolvedTarget;
        } catch (error) {
            if (currentGeneration === generation) {
                options.onError?.(error);
            }
            return null;
        } finally {
            if (currentGeneration === generation) {
                loadingInitial.value = false;
            }
        }
    }

    /**
     * 追加一条刚刚发送成功的消息。
     *
     * @param {object} message 消息对象
     * @returns {void}
     */
    function appendMessage(message) {
        if (!message?.id) return;
        messages.set(message.id, message);
        if (!messageIds.value.includes(message.id)) {
            messageIds.value = [...messageIds.value, message.id];
        }
        options.onMessageSeen?.(message);
    }

    /**
     * 移除一条消息（撤回后）。
     *
     * @param {string} messageId 消息 ID
     * @returns {void}
     */
    function removeMessage(messageId) {
        messages.delete(messageId);
        messageIds.value = messageIds.value.filter((id) => id !== messageId);
    }

    /**
     * 清空状态。
     *
     * @returns {void}
     */
    function clear() {
        generation += 1;
        messageIds.value = [];
        messages.clear();
        pendingFetches.clear();
        failedFetches.clear();
        hasMore.value = true;
        loadingOlder.value = false;
    }

    return {
        messageIds,
        messages,
        loadingInitial,
        loadingOlder,
        hasMore,
        loadInitial,
        ensureMessage,
        loadOlder,
        pollNew,
        loadAround,
        appendMessage,
        removeMessage,
        clear,
    };
}
