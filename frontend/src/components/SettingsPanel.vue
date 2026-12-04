<script setup>
/**
 * 全局设置面板：外观、聊天与数据管理。
 */

import { ref } from 'vue';

import AppIcon from './AppIcon.vue';
import BaseModal from './BaseModal.vue';
import FontSelect from './FontSelect.vue';
import {
    applyPreferences,
    defaultPreferences,
    exportDataToFile,
    importFromData,
    state,
} from '@/state/appState.js';
import { showToast } from '@/state/toast.js';

defineProps({
    /** 是否打开 */
    open: {
        type: Boolean,
        default: false,
    },
});

const emit = defineEmits(['close']);

const fileInput = ref(null);

const THEMES = [
    { value: 'light', label: '浅色' },
    { value: 'system', label: '跟随系统' },
    { value: 'dark', label: '深色' },
];

const ACCENT_PRESETS = [
    '#00d47a',
    '#4f8cff',
    '#a78bfa',
    '#ff9f43',
    '#ff6b9d',
    '#f43f5e',
];

/**
 * 切换 Markdown 渲染；关闭时同时关闭 HTML 与脚本。
 *
 * @returns {void}
 */
function toggleMarkdown() {
    state.preferences.markdownEnabled = !state.preferences.markdownEnabled;
    if (!state.preferences.markdownEnabled) {
        state.preferences.htmlEnabled = false;
        state.preferences.scriptsEnabled = false;
    }
}

/**
 * 切换 HTML 渲染；关闭时同时关闭脚本执行。
 *
 * @returns {void}
 */
function toggleHtml() {
    if (!state.preferences.markdownEnabled) {
        showToast('请先开启 Markdown 渲染。', 'error', 1800);
        return;
    }
    state.preferences.htmlEnabled = !state.preferences.htmlEnabled;
    if (!state.preferences.htmlEnabled) {
        state.preferences.scriptsEnabled = false;
    }
}

/**
 * 切换 HTML 脚本开关（HTML 渲染关闭时不允许开启）。
 *
 * @returns {void}
 */
function toggleScripts() {
    if (!state.preferences.markdownEnabled || !state.preferences.htmlEnabled) {
        showToast('请先开启 Markdown 与 HTML 渲染。', 'error', 1800);
        return;
    }
    state.preferences.scriptsEnabled = !state.preferences.scriptsEnabled;
}

/**
 * 切换主题。
 *
 * @param {'light'|'system'|'dark'} theme 主题
 * @returns {void}
 */
function setTheme(theme) {
    state.preferences.theme = theme;
    applyPreferences();
}

/**
 * 切换强调色。
 *
 * @param {string} color 十六进制颜色
 * @returns {void}
 */
function setAccent(color) {
    state.preferences.accentColor = color;
    applyPreferences();
}

/**
 * 修改字号并立即应用。
 *
 * @param {Event} event 输入事件
 * @returns {void}
 */
function onFontSizeInput(event) {
    const value = Number(event.target.value);
    if (!Number.isFinite(value)) return;
    state.preferences.fontSize = Math.min(22, Math.max(12, Math.round(value)));
    applyPreferences();
}

/**
 * 应用字体输入。
 *
 * @returns {void}
 */
function applyFonts() {
    applyPreferences();
    showToast('字体设置已应用。', 'success');
}

/**
 * 重置外观设置。
 *
 * @returns {void}
 */
function resetAppearance() {
    const defaults = defaultPreferences();
    state.preferences.theme = defaults.theme;
    state.preferences.accentColor = defaults.accentColor;
    state.preferences.fontSize = defaults.fontSize;
    state.preferences.groupTitleFont = defaults.groupTitleFont;
    state.preferences.markdownFont = defaults.markdownFont;
    state.preferences.codeFont = defaults.codeFont;
    applyPreferences();
    showToast('外观已重置。', 'success');
}

/**
 * 导出本地数据。
 *
 * @returns {void}
 */
function exportData() {
    exportDataToFile();
    showToast('已导出本地数据。', 'success');
}

/**
 * 触发文件选择。
 *
 * @returns {void}
 */
function chooseImportFile() {
    fileInput.value?.click();
}

/**
 * 导入本地数据。
 *
 * @param {Event} event 文件输入事件
 * @returns {Promise<void>}
 */
async function importData(event) {
    const file = event.target.files?.[0];
    event.target.value = '';
    if (!file) return;

    try {
        const text = await file.text();
        const data = JSON.parse(text);
        const result = importFromData(data);
        showToast(
            `导入完成：新增 ${result.added}，更新 ${result.updated}，跳过 ${result.skipped}。`,
            'success',
            3600,
        );
    } catch (error) {
        showToast(error.message || '导入失败。', 'error', 3600);
    }
}
</script>

<template>
    <BaseModal title="设置" :open="open" @close="emit('close')">
        <section class="settings-section">
            <h3>外观</h3>
            <div class="settings-card">
                <div class="settings-row">
                    <div class="settings-row-label">
                        <div class="settings-row-title">主题</div>
                        <div class="settings-row-desc">浅色、深色或跟随系统。</div>
                    </div>
                    <div class="settings-row-control">
                        <div class="theme-track">
                            <button
                                v-for="theme in THEMES"
                                :key="theme.value"
                                type="button"
                                :class="{ active: state.preferences.theme === theme.value }"
                                @click="setTheme(theme.value)"
                            >
                                {{ theme.label }}
                            </button>
                        </div>
                    </div>
                </div>

                <div class="settings-row">
                    <div class="settings-row-label">
                        <div class="settings-row-title">强调色</div>
                        <div class="settings-row-desc">与黑白混合后用于按钮、高亮等。默认终端绿。</div>
                    </div>
                    <div class="settings-row-control accent-row">
                        <button
                            v-for="color in ACCENT_PRESETS"
                            :key="color"
                            type="button"
                            class="accent-swatch"
                            :class="{ active: state.preferences.accentColor === color }"
                            :style="{ background: color }"
                            :title="color"
                            @click="setAccent(color)"
                        ></button>
                        <input
                            class="accent-color-input"
                            type="color"
                            :value="state.preferences.accentColor"
                            @input="setAccent($event.target.value)"
                        />
                    </div>
                </div>

                <div class="settings-row">
                    <div class="settings-row-label">
                        <div class="settings-row-title">字号</div>
                        <div class="settings-row-desc">聊天气泡与界面正文的基准字号。</div>
                    </div>
                    <div class="settings-row-control">
                        <input
                            class="range-input"
                            type="range"
                            min="12"
                            max="22"
                            step="1"
                            :value="state.preferences.fontSize"
                            @input="onFontSizeInput"
                        />
                        <input
                            class="number-input font-size-number"
                            type="number"
                            min="12"
                            max="22"
                            step="1"
                            :value="state.preferences.fontSize"
                            @input="onFontSizeInput"
                        />
                        <span class="range-unit">px</span>
                    </div>
                </div>

                <div class="settings-row">
                    <div class="settings-row-label">
                        <div class="settings-row-title">群聊名称字体</div>
                        <div class="settings-row-desc">侧边栏与聊天顶部的群名。</div>
                    </div>
                    <div class="settings-row-control">
                        <FontSelect v-model="state.preferences.groupTitleFont" />
                    </div>
                </div>

                <div class="settings-row">
                    <div class="settings-row-label">
                        <div class="settings-row-title">消息正文字体</div>
                        <div class="settings-row-desc">Markdown 正文使用的字体。</div>
                    </div>
                    <div class="settings-row-control">
                        <FontSelect v-model="state.preferences.markdownFont" />
                    </div>
                </div>

                <div class="settings-row">
                    <div class="settings-row-label">
                        <div class="settings-row-title">代码字体</div>
                        <div class="settings-row-desc">代码块与行内代码使用的字体。</div>
                    </div>
                    <div class="settings-row-control">
                        <FontSelect v-model="state.preferences.codeFont" />
                    </div>
                </div>
            </div>
            <div style="display: flex; justify-content: flex-end; gap: 8px; margin-top: 9px;">
                <button class="ghost-button" type="button" style="height: 32px; font-size: 0.78em;" @click="applyFonts">应用字体</button>
                <button class="ghost-button" type="button" style="height: 32px; font-size: 0.78em;" @click="resetAppearance">重置外观</button>
            </div>
        </section>

        <section class="settings-section">
            <h3>聊天</h3>
            <div class="settings-card">
                <div class="settings-row">
                    <div class="settings-row-label">
                        <div class="settings-row-title">默认昵称</div>
                        <div class="settings-row-desc">加入群组时使用；留空则由后端随机生成。</div>
                    </div>
                    <div class="settings-row-control">
                        <input
                            v-model="state.preferences.defaultNickname"
                            class="text-input compact-input"
                            type="text"
                            maxlength="16"
                            placeholder="随机昵称"
                        />
                    </div>
                </div>

                <div class="settings-row">
                    <div class="settings-row-label">
                        <div class="settings-row-title">渲染消息为 Markdown</div>
                        <div class="settings-row-desc">关闭后消息按纯文本显示，HTML 与脚本设置也不可用。</div>
                    </div>
                    <div class="settings-row-control">
                        <button
                            class="switch"
                            :class="{ 'is-on': state.preferences.markdownEnabled }"
                            type="button"
                            @click="toggleMarkdown"
                        ></button>
                    </div>
                </div>

                <div class="settings-row">
                    <div class="settings-row-label">
                        <div class="settings-row-title">渲染消息中的 HTML</div>
                        <div class="settings-row-desc">需先开启 Markdown 渲染；关闭时会转义 HTML 标签。</div>
                    </div>
                    <div class="settings-row-control">
                        <button
                            class="switch"
                            :class="{ 'is-on': state.preferences.htmlEnabled }"
                            type="button"
                            :disabled="!state.preferences.markdownEnabled"
                            :style="{ opacity: state.preferences.markdownEnabled ? 1 : 0.4 }"
                            @click="toggleHtml"
                        ></button>
                    </div>
                </div>

                <div class="settings-row">
                    <div class="settings-row-label">
                        <div class="settings-row-title">
                            允许 HTML 中的 JavaScript 执行
                            <span style="color: var(--danger);">（高风险实验功能）</span>
                        </div>
                        <div class="settings-row-desc">
                            即使开启，脚本也会运行在 sandbox iframe 中，无法访问本页面的数据。
                        </div>
                    </div>
                    <div class="settings-row-control">
                        <button
                            class="switch"
                            :class="{ 'is-on': state.preferences.scriptsEnabled }"
                            type="button"
                            :disabled="!state.preferences.markdownEnabled || !state.preferences.htmlEnabled"
                            :style="{ opacity: state.preferences.markdownEnabled && state.preferences.htmlEnabled ? 1 : 0.4 }"
                            @click="toggleScripts"
                        ></button>
                    </div>
                </div>
            </div>
        </section>

        <section class="settings-section">
            <h3>数据</h3>
            <div class="settings-card">
                <div class="settings-row">
                    <div class="settings-row-label">
                        <div class="settings-row-title">导出 / 导入</div>
                        <div class="settings-row-desc">
                            导出为 JSON 文件；导入时若群组 ID 冲突，以最近消息时间较新的数据为准。
                        </div>
                    </div>
                    <div class="settings-row-control data-actions">
                        <button class="ghost-button" type="button" @click="exportData">
                            <AppIcon name="download" :size="15" />
                            导出
                        </button>
                        <button class="ghost-button" type="button" @click="chooseImportFile">
                            <AppIcon name="upload" :size="15" />
                            导入
                        </button>
                        <input ref="fileInput" type="file" accept="application/json,.json" hidden @change="importData" />
                    </div>
                </div>
            </div>
        </section>
    </BaseModal>
</template>
