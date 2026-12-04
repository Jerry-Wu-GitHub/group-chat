<script setup>
/**
 * 消息正文：按段落拆分为多个懒渲染的 Markdown 块。
 */

import { computed } from 'vue';

import MarkdownBlock from './MarkdownBlock.vue';
import { splitMarkdownBlocks } from '@/utils/markdown.js';

const props = defineProps({
    /** 原始 Markdown 文本 */
    text: {
        type: String,
        default: '',
    },
    /** 消息 ID */
    messageId: {
        type: String,
        default: '',
    },
    /** 是否渲染 Markdown */
    markdownEnabled: {
        type: Boolean,
        default: true,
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

const blocks = computed(() => {
    const result = splitMarkdownBlocks(props.text);
    return result.length ? result : [''];
});
</script>

<template>
    <div v-if="!markdownEnabled" class="md-body md-plain-text">{{ text }}</div>
    <div v-else class="md-body">
        <MarkdownBlock
            v-for="(block, index) in blocks"
            :key="index"
            :markdown="block"
            :message-id="messageId"
            :block-index="index"
            :allow-html="allowHtml"
            :allow-scripts="allowScripts"
        />
    </div>
</template>
