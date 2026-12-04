<script setup>
/**
 * 单个 Markdown 段落。进入视口附近后才真正渲染，降低长消息列表的开销。
 */

import { onBeforeUnmount, onMounted, ref, watch } from 'vue';

import { copyText, renderMarkdownToHtml } from '@/utils/markdown.js';
import { renderMarkdownPost } from '@/utils/markdown-post.js';

const props = defineProps({
    /** 原始 Markdown 段落 */
    markdown: {
        type: String,
        default: '',
    },
    /** 消息 ID */
    messageId: {
        type: String,
        default: '',
    },
    /** 段落序号 */
    blockIndex: {
        type: Number,
        default: 0,
    },
    /** 是否允许 HTML */
    allowHtml: {
        type: Boolean,
        default: false,
    },
    /** 是否允许 HTML 中的脚本 */
    allowScripts: {
        type: Boolean,
        default: false,
    },
});

const rootRef = ref(null);
const rendered = ref(false);

const RENDER_DELAY_MS = 120;
const ROOT_MARGIN = '640px 0px 640px 0px';

let observer = null;
let timer = null;

/**
 * 真正执行 Markdown 渲染。
 *
 * @returns {Promise<void>}
 */
async function doRender() {
    const element = rootRef.value;
    if (!element || rendered.value) return;
    rendered.value = true;

    const scroller = document.getElementById('message-list');
    let heightBefore = 0;
    let scrollTopBefore = 0;
    let needsCompensation = false;
    if (scroller) {
        scroller.style.overflowAnchor = 'none';
        heightBefore = element.offsetHeight;
        scrollTopBefore = scroller.scrollTop;
        needsCompensation = element.offsetTop < scrollTopBefore;
    }

    element.innerHTML = renderMarkdownToHtml(props.markdown, {
        allowHtml: props.allowHtml,
        allowScripts: props.allowScripts,
    });
    observer?.disconnect();
    observer = null;

    await renderMarkdownPost(element);

    if (scroller) {
        if (needsCompensation) {
            const delta = element.offsetHeight - heightBefore;
            if (delta > 0) scroller.scrollTop = scrollTopBefore + delta;
        }
        scroller.style.overflowAnchor = '';
    }
}

/**
 * 重新渲染当前段落（用于设置变化后立即更新显示）。
 *
 * @returns {void}
 */
function rerender() {
    const element = rootRef.value;
    if (!element) return;
    rendered.value = false;
    doRender();
}

onMounted(() => {
    const element = rootRef.value;
    if (!element) return;
    element.textContent = props.markdown;
    observer = new IntersectionObserver((entries) => {
        for (const entry of entries) {
            if (entry.isIntersecting) {
                if (timer === null) {
                    timer = window.setTimeout(() => {
                        timer = null;
                        doRender();
                    }, RENDER_DELAY_MS);
                }
            } else if (timer !== null) {
                window.clearTimeout(timer);
                timer = null;
            }
        }
    }, { rootMargin: ROOT_MARGIN, threshold: 0 });
    observer.observe(element);
});

onBeforeUnmount(() => {
    if (timer !== null) {
        window.clearTimeout(timer);
        timer = null;
    }
    observer?.disconnect();
    observer = null;
});

watch(
    () => [props.markdown, props.allowHtml, props.allowScripts],
    () => {
        if (rendered.value) {
            rerender();
        }
    },
);

/**
 * 复制代码块内容。
 *
 * @param {MouseEvent} event 点击事件
 * @returns {Promise<void>}
 */
/**
 * 临时把按钮文字替换为反馈文案。
 *
 * @param {HTMLElement} button 按钮
 * @param {string} text 反馈文案
 * @returns {void}
 */
function flashButton(button, text) {
    const original = button.textContent;
    button.textContent = text;
    window.setTimeout(() => {
        button.textContent = original;
    }, 1200);
}

/**
 * 切换 Mermaid 的渲染图 / 代码视图。
 *
 * @param {HTMLElement} button 切换按钮
 * @returns {void}
 */
function toggleMermaidView(button) {
    const wrap = button.closest('.mermaid-wrap');
    if (!wrap) return;
    const nextView = wrap.dataset.view === 'code' ? 'image' : 'code';
    wrap.dataset.view = nextView;
    button.textContent = nextView === 'image' ? '代码' : '图片';
}

/**
 * 复制 Mermaid 内容：图片视图复制 SVG，代码视图复制源码。
 *
 * @param {HTMLElement} button 复制按钮
 * @returns {Promise<void>}
 */
async function copyMermaid(button) {
    const wrap = button.closest('.mermaid-wrap');
    if (!wrap) return;

    if (wrap.dataset.view === 'image') {
        const svg = wrap.querySelector('.mermaid-canvas svg');
        if (svg) {
            const clone = svg.cloneNode(true);
            clone.setAttribute('xmlns', 'http://www.w3.org/2000/svg');
            const svgText = new XMLSerializer().serializeToString(clone);
            await copyText(svgText);
            flashButton(button, '已复制');
            return;
        }
    }

    const code = wrap.querySelector('.mermaid-code-pane code')?.innerText || '';
    await copyText(code);
    flashButton(button, '已复制');
}

/**
 * 复制代码块内容或处理 Mermaid 操作。
 *
 * @param {MouseEvent} event 点击事件
 * @returns {Promise<void>}
 */
async function onRootClick(event) {
    const target = event.target;
    if (!(target instanceof Element)) return;

    const mermaidToggle = target.closest('.mermaid-toggle');
    if (mermaidToggle) {
        toggleMermaidView(mermaidToggle);
        return;
    }

    const mermaidCopy = target.closest('.mermaid-copy');
    if (mermaidCopy) {
        await copyMermaid(mermaidCopy);
        return;
    }

    const button = target.closest('.code-block-copy');
    if (!button) return;
    const block = button.closest('.code-block');
    const code = block?.querySelector('code')?.innerText || '';
    await copyText(code);
    flashButton(button, '已复制');
}
</script>

<template>
    <div
        ref="rootRef"
        class="md-block"
        :data-block-index="blockIndex"
        @click="onRootClick"
    ></div>
</template>
