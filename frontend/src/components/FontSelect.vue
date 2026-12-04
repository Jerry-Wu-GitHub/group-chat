<script setup>
/**
 * 字体选择下拉框：字体名称使用该字体本身预览。
 *
 * 优先展示常见本机字体；在支持的浏览器中点击下拉框时会尝试读取
 * 本机字体列表（需要用户授权），失败则静默回退到常见字体。
 */

import { computed, onBeforeUnmount, ref } from 'vue';

const props = defineProps({
    /** 当前选中的字体 */
    modelValue: {
        type: String,
        default: '',
    },
});

const emit = defineEmits(['update:modelValue']);

const COMMON_FONTS = [
    'system-ui',
    'sans-serif',
    'serif',
    'monospace',
    'Microsoft YaHei',
    '微软雅黑',
    'SimSun',
    '宋体',
    'SimHei',
    '黑体',
    'KaiTi',
    '楷体',
    'FangSong',
    '仿宋',
    'DengXian',
    '等线',
    'Microsoft JhengHei',
    'Segoe UI',
    'Arial',
    'Calibri',
    'Cambria',
    'Candara',
    'Consolas',
    'Courier New',
    'Georgia',
    'Tahoma',
    'Times New Roman',
    'Trebuchet MS',
    'Verdana',
    'Cascadia Code',
    'JetBrains Mono',
    'Fira Code',
];

const open = ref(false);
const triggerRef = ref(null);
const localFonts = ref([]);
const loadingLocalFonts = ref(false);
const menuStyle = ref({});

let localFontsLoaded = false;

const fonts = computed(() => {
    const seen = new Set();
    const result = [];
    for (const font of [props.modelValue, ...COMMON_FONTS, ...localFonts.value]) {
        const name = String(font || '').trim();
        if (!name) continue;
        const key = name.toLowerCase();
        if (seen.has(key)) continue;
        seen.add(key);
        result.push(name);
    }
    return result;
});

/**
 * 计算浮动菜单的位置，避免超出视口。
 *
 * @returns {void}
 */
function positionMenu() {
    const trigger = triggerRef.value;
    if (!trigger) return;
    const rect = trigger.getBoundingClientRect();
    const width = Math.max(rect.width, 224);
    const spaceBelow = window.innerHeight - rect.bottom - 12;
    const spaceAbove = rect.top - 12;
    const openAbove = spaceBelow < 220 && spaceAbove > spaceBelow;
    const maxHeight = Math.max(140, Math.min(280, openAbove ? spaceAbove : spaceBelow));

    menuStyle.value = {
        width: `${width}px`,
        left: `${Math.max(8, Math.min(rect.left, window.innerWidth - width - 12))}px`,
        maxHeight: `${maxHeight}px`,
        ...(openAbove
            ? { bottom: `${window.innerHeight - rect.top + 4}px`, top: 'auto' }
            : { top: `${rect.bottom + 4}px`, bottom: 'auto' }),
    };
}

/**
 * 尝试读取本机字体列表。
 *
 * @returns {Promise<void>}
 */
async function loadLocalFonts() {
    if (localFontsLoaded || loadingLocalFonts.value) return;
    if (typeof window.queryLocalFonts !== 'function') {
        localFontsLoaded = true;
        return;
    }

    loadingLocalFonts.value = true;
    try {
        const fontData = await window.queryLocalFonts();
        const families = new Set();
        for (const item of fontData) {
            if (item?.family) families.add(item.family);
        }
        localFonts.value = [...families].sort((first, second) => {
            return first.localeCompare(second);
        });
    } catch (error) {
        console.warn('读取本机字体失败:', error);
    } finally {
        loadingLocalFonts.value = false;
        localFontsLoaded = true;
    }
}

/**
 * 打开或收起下拉框。
 *
 * @returns {void}
 */
function toggleMenu() {
    if (open.value) {
        open.value = false;
        return;
    }
    positionMenu();
    open.value = true;
    loadLocalFonts();
}

/**
 * 选择字体。
 *
 * @param {string} font 字体名称
 * @returns {void}
 */
function selectFont(font) {
    emit('update:modelValue', font);
    open.value = false;
}

/**
 * 点击其他区域时关闭菜单。
 *
 * @param {MouseEvent} event 点击事件
 * @returns {void}
 */
function onDocumentClick(event) {
    const target = event.target;
    if (!(target instanceof Element)) return;
    if (target.closest('.font-select') || target.closest('.font-select-menu')) return;
    open.value = false;
}

/**
 * 按下 Esc 时关闭菜单。
 *
 * @param {KeyboardEvent} event 键盘事件
 * @returns {void}
 */
function onKeyDown(event) {
    if (event.key === 'Escape') open.value = false;
}

/**
 * 窗口尺寸变化时关闭菜单。
 *
 * @returns {void}
 */
function onWindowChange() {
    open.value = false;
}

document.addEventListener('click', onDocumentClick);
document.addEventListener('keydown', onKeyDown);
window.addEventListener('resize', onWindowChange);

onBeforeUnmount(() => {
    document.removeEventListener('click', onDocumentClick);
    document.removeEventListener('keydown', onKeyDown);
    window.removeEventListener('resize', onWindowChange);
});
</script>

<template>
    <div class="font-select" @click.stop>
        <button
            ref="triggerRef"
            class="font-select-trigger"
            type="button"
            :style="{ fontFamily: modelValue || 'inherit' }"
            @click="toggleMenu"
        >
            <span>{{ modelValue || '选择字体' }}</span>
            <span class="font-select-arrow">▾</span>
        </button>
    </div>

    <Teleport to="body">
        <div
            v-if="open"
            class="font-select-menu"
            :style="menuStyle"
            @click.stop
        >
            <button
                v-for="font in fonts"
                :key="font"
                class="font-option"
                type="button"
                :class="{ active: font === modelValue }"
                :style="{ fontFamily: font }"
                @click="selectFont(font)"
            >
                {{ font }}
            </button>
            <div v-if="loadingLocalFonts" class="font-select-loading">正在读取本机字体…</div>
        </div>
    </Teleport>
</template>
