/**
 * 本地状态：已加入的群组、偏好设置与本地存储导入导出。
 *
 * 本地不保存消息正文，只保存群组元数据、身份令牌、未读数与时间戳。
 */

import { computed, reactive, watch } from 'vue';

import { applyAccentColor, applyTheme, applyTypography } from '@/utils/theme.js';

const STORAGE_KEY = 'group_chat_state_v1';

/**
 * 默认偏好设置。
 *
 * @returns {object}
 */
export function defaultPreferences() {
    return {
        theme: 'system',
        accentColor: '#00d47a',
        fontSize: 15,
        groupTitleFont: 'system-ui, sans-serif',
        markdownFont: 'system-ui, sans-serif',
        codeFont: 'ui-monospace, Consolas, monospace',
        defaultNickname: '',
        markdownEnabled: true,
        htmlEnabled: false,
        scriptsEnabled: false,
        sendShortcut: 'enter',
        sidebarWidth: 292,
        composerHeight: 160,
    };
}

/**
 * 补全本地群组记录的字段。
 *
 * @param {object} raw 原始记录
 * @returns {object}
 */
function normalizeGroup(raw) {
    return {
        groupId: String(raw.groupId || ''),
        title: String(raw.title || 'New Group'),
        remark: String(raw.remark || ''),
        memberId: String(raw.memberId || ''),
        token: String(raw.token || ''),
        pinned: Boolean(raw.pinned),
        lastFetchedAt: Number(raw.lastFetchedAt) || 0,
        latestMessageAt: Number(raw.latestMessageAt) || 0,
        unread: Number(raw.unread) || 0,
        joinedAt: Number(raw.joinedAt) || Date.now() / 1000,
    };
}

/**
 * 补全并校正偏好设置，避免导入损坏的数据导致界面异常。
 *
 * @param {object} raw 原始偏好
 * @returns {object}
 */
function normalizePreferences(raw) {
    const preferences = defaultPreferences();
    if (!raw || typeof raw !== 'object') return preferences;

    if (['light', 'system', 'dark'].includes(raw.theme)) {
        preferences.theme = raw.theme;
    }
    if (typeof raw.accentColor === 'string' && /^#[0-9a-f]{6}$/i.test(raw.accentColor)) {
        preferences.accentColor = raw.accentColor;
    }
    const fontSize = Number(raw.fontSize);
    if (Number.isFinite(fontSize)) {
        preferences.fontSize = Math.min(22, Math.max(12, fontSize));
    }
    for (const fontKey of ['groupTitleFont', 'markdownFont', 'codeFont']) {
        if (typeof raw[fontKey] === 'string' && raw[fontKey].trim()) {
            preferences[fontKey] = raw[fontKey];
        }
    }
    if (typeof raw.defaultNickname === 'string') {
        preferences.defaultNickname = raw.defaultNickname.slice(0, 16);
    }
    preferences.markdownEnabled = raw.markdownEnabled !== false;
    preferences.htmlEnabled = Boolean(raw.htmlEnabled);
    preferences.scriptsEnabled = Boolean(raw.scriptsEnabled);
    if (!preferences.markdownEnabled) {
        preferences.htmlEnabled = false;
        preferences.scriptsEnabled = false;
    }
    if (!preferences.htmlEnabled) {
        preferences.scriptsEnabled = false;
    }
    if (['enter', 'ctrl-enter'].includes(raw.sendShortcut)) {
        preferences.sendShortcut = raw.sendShortcut;
    }
    const sidebarWidth = Number(raw.sidebarWidth);
    if (Number.isFinite(sidebarWidth)) {
        preferences.sidebarWidth = Math.min(700, Math.max(168, sidebarWidth));
    }
    const composerHeight = Number(raw.composerHeight);
    if (Number.isFinite(composerHeight)) {
        preferences.composerHeight = Math.min(900, Math.max(150, composerHeight));
    }
    return preferences;
}

/**
 * 从 localStorage 读取初始状态。
 *
 * @returns {{ groups: object[], preferences: object, activeGroupId: string|null }}
 */
function loadInitialState() {
    let preferences = defaultPreferences();
    let groups = [];
    let activeGroupId = null;

    try {
        const raw = localStorage.getItem(STORAGE_KEY);
        if (raw) {
            const parsed = JSON.parse(raw);
            if (Array.isArray(parsed.groups)) {
                groups = parsed.groups
                    .filter((item) => item && item.groupId && item.token && item.memberId)
                    .map(normalizeGroup);
            }
            preferences = normalizePreferences(parsed.preferences);
            if (typeof parsed.activeGroupId === 'string') {
                activeGroupId = parsed.activeGroupId;
            }
        }
    } catch (error) {
        console.warn('读取本地群聊数据失败:', error);
    }

    return { groups, preferences, activeGroupId };
}

const initial = loadInitialState();

export const state = reactive({
    groups: initial.groups,
    preferences: initial.preferences,
    activeGroupId: initial.activeGroupId,
});

/**
 * 将当前状态写入 localStorage。
 *
 * @returns {void}
 */
export function persistState() {
    try {
        localStorage.setItem(STORAGE_KEY, JSON.stringify({
            groups: state.groups,
            preferences: state.preferences,
            activeGroupId: state.activeGroupId,
        }));
    } catch (error) {
        console.warn('保存本地群聊数据失败:', error);
    }
}

let persistTimer = null;

/**
 * 延迟持久化，避免拖动分隔线时高频写入 localStorage。
 *
 * @returns {void}
 */
function schedulePersist() {
    if (persistTimer !== null) {
        window.clearTimeout(persistTimer);
    }
    persistTimer = window.setTimeout(() => {
        persistTimer = null;
        persistState();
    }, 150);
}

watch(state, schedulePersist, { deep: true });

/**
 * 根据群 ID 查找本地群组记录。
 *
 * @param {string} groupId 群组 ID
 * @returns {object | null}
 */
export function findLocalGroup(groupId) {
    return state.groups.find((item) => item.groupId === groupId) || null;
}

/**
 * 添加或更新本地群组记录。
 *
 * @param {object} group 群组记录
 * @returns {object} 最终记录
 */
export function upsertLocalGroup(group) {
    const normalized = normalizeGroup(group);
    const index = state.groups.findIndex((item) => item.groupId === normalized.groupId);
    if (index >= 0) {
        state.groups[index] = { ...state.groups[index], ...normalized };
        return state.groups[index];
    }
    state.groups.push(normalized);
    return normalized;
}

/**
 * 修改本地群组记录的若干字段。
 *
 * @param {string} groupId 群组 ID
 * @param {object} patch 字段补丁
 * @returns {void}
 */
export function updateLocalGroup(groupId, patch) {
    const group = findLocalGroup(groupId);
    if (!group) return;
    Object.assign(group, patch);
}

/**
 * 删除本地群组记录。
 *
 * @param {string} groupId 群组 ID
 * @returns {void}
 */
export function removeLocalGroup(groupId) {
    const index = state.groups.findIndex((item) => item.groupId === groupId);
    if (index >= 0) {
        state.groups.splice(index, 1);
    }
    if (state.activeGroupId === groupId) {
        state.activeGroupId = state.groups[0]?.groupId || null;
    }
}

/**
 * 切换当前群组。
 *
 * @param {string|null} groupId 群组 ID
 * @returns {void}
 */
export function setActiveGroup(groupId) {
    state.activeGroupId = groupId;
    if (groupId) {
        updateLocalGroup(groupId, { unread: 0 });
    }
}

/**
 * 群组排序：未读优先，其次最近消息时间降序。
 */
export const sortedGroups = computed(() => {
    return [...state.groups].sort((first, second) => {
        const firstUnread = first.unread > 0 ? 1 : 0;
        const secondUnread = second.unread > 0 ? 1 : 0;
        if (firstUnread !== secondUnread) return secondUnread - firstUnread;
        if (first.latestMessageAt !== second.latestMessageAt) {
            return second.latestMessageAt - first.latestMessageAt;
        }
        return first.title.localeCompare(second.title);
    });
});

/**
 * 应用主题、强调色与字体。
 *
 * @returns {void}
 */
export function applyPreferences() {
    applyTheme(state.preferences.theme);
    applyAccentColor(state.preferences.accentColor);
    applyTypography(state.preferences);
}

/**
 * 监听系统主题变化，在“跟随系统”时自动刷新。
 *
 * @returns {() => void} 取消监听的函数
 */
export function watchSystemTheme() {
    const media = window.matchMedia('(prefers-color-scheme: dark)');
    const listener = () => {
        if (state.preferences.theme === 'system') {
            applyTheme('system');
        }
    };
    media.addEventListener('change', listener);
    return () => media.removeEventListener('change', listener);
}

/**
 * 构造导出数据。
 *
 * @returns {object}
 */
export function buildExportData() {
    return {
        version: 1,
        exportedAt: Date.now(),
        groups: state.groups.map(normalizeGroup),
        preferences: { ...state.preferences },
        activeGroupId: state.activeGroupId,
    };
}

/**
 * 下载导出文件。
 *
 * @returns {void}
 */
export function exportDataToFile() {
    const data = buildExportData();
    const blob = new Blob([JSON.stringify(data, null, 4)], {
        type: 'application/json;charset=utf-8',
    });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement('a');
    anchor.href = url;
    anchor.download = `group-chat-export-${new Date().toISOString().slice(0, 10)}.json`;
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
    URL.revokeObjectURL(url);
}

/**
 * 导入数据并合并到本地存储。
 *
 * 群组 ID 冲突时，比较“最近一条消息的发送时间戳”，较新的数据覆盖旧的。
 *
 * @param {unknown} data 导入的 JSON 对象
 * @returns {{ added: number, updated: number, skipped: number }}
 */
export function importFromData(data) {
    if (!data || typeof data !== 'object') {
        throw new Error('文件格式不正确。');
    }

    const importedGroups = Array.isArray(data.groups) ? data.groups : [];
    let added = 0;
    let updated = 0;
    let skipped = 0;

    for (const raw of importedGroups) {
        if (!raw || !raw.groupId || !raw.token || !raw.memberId) {
            skipped += 1;
            continue;
        }
        const incoming = normalizeGroup(raw);
        const existing = findLocalGroup(incoming.groupId);
        if (!existing) {
            state.groups.push(incoming);
            added += 1;
            continue;
        }
        if (incoming.latestMessageAt > existing.latestMessageAt) {
            Object.assign(existing, incoming);
            updated += 1;
        } else {
            skipped += 1;
        }
    }

    if (data.preferences && typeof data.preferences === 'object') {
        Object.assign(state.preferences, normalizePreferences(data.preferences));
    }

    if (
        typeof data.activeGroupId === 'string'
        && findLocalGroup(data.activeGroupId)
    ) {
        state.activeGroupId = data.activeGroupId;
        updateLocalGroup(data.activeGroupId, { unread: 0 });
    }

    applyPreferences();
    return { added, updated, skipped };
}
