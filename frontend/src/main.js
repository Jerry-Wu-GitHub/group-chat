/**
 * 前端入口：应用主题、挂载 Vue。
 */

import { createApp } from 'vue';

import App from './App.vue';
import { applyPreferences } from './state/appState.js';

import 'katex/dist/katex.min.css';
import './styles/variables.css';
import './styles/base.css';
import './styles/layout.css';
import './styles/messages.css';
import './styles/markdown.css';
import './styles/panels.css';

applyPreferences();

createApp(App).mount('#app');
