<template>
  <div class="editor-wrapper">
    <!-- 多文件标签栏 -->
    <div class="editor-tabs" v-if="projectStore.openFiles.length > 0">
      <div class="tabs-container">
        <div
          v-for="(file, index) in projectStore.openFiles"
          :key="file.path"
          :class="['tab', { active: index === projectStore.activeFileIndex }]"
          @click="switchTab(file.path)"
        >
          <span class="tab-icon">◆</span>
          <span class="tab-name" :title="file.path">{{ getFileName(file.path) }}</span>
          <span v-if="file.isModified" class="tab-modified" title="未保存">●</span>
          <button class="tab-close" @click.stop="closeTab(file.path)" title="关闭">×</button>
        </div>
      </div>
      <div class="tab-actions">
        <span v-if="autoSaveEnabled" class="auto-save-indicator" title="自动保存已启用">
          🔄 自动保存
        </span>
        <button class="save-btn" @click="saveFile" :disabled="!isModified" title="保存 (Ctrl+S)">
          💾 保存
        </button>
      </div>
    </div>
    <!-- 无文件提示 -->
    <div v-else class="no-file-hint">
      <p>请从左侧选择或创建文件</p>
    </div>
    <!-- 编辑器 -->
    <div ref="editorContainer" class="editor-container" :class="{ hidden: projectStore.openFiles.length === 0 }"></div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted, watch } from 'vue';
import * as monaco from 'monaco-editor';
import { useASTStore } from '@/stores/astStore';
import { useProjectStore } from '@/stores/projectStore';
import { useUIStore } from '@/stores/uiStore';
import { parseDSL, generateDSL, saveFile as apiSaveFile } from '@/services/api';
import { registerDSLCompletion } from './dslCompletion';

const editorContainer = ref<HTMLDivElement>();
const astStore = useASTStore();
const projectStore = useProjectStore();
const uiStore = useUIStore();

let editor: monaco.editor.IStandaloneCodeEditor | null = null;
let isUpdatingFromGraph = false;
let parseTimeout: number | null = null;
let autoSaveTimeout: number | null = null;
let completionDisposable: monaco.IDisposable | null = null;
const isModified = ref(false);
const originalContent = ref('');
const autoSaveEnabled = ref(true);
const AUTO_SAVE_DELAY = 2000; // 2秒自动保存

// 计算属性
const fileName = computed(() => {
  if (!projectStore.currentFile) return '';
  return getFileName(projectStore.currentFile);
});

// 获取文件名
function getFileName(path: string): string {
  const parts = path.split('/');
  return parts[parts.length - 1];
}

// 切换标签
function switchTab(path: string) {
  projectStore.switchToFile(path);
}

// 关闭标签
function closeTab(path: string) {
  const file = projectStore.openFiles.find(f => f.path === path);
  if (file?.isModified) {
    // 有未保存的修改，先保存
    saveFileByPath(path).then(() => {
      projectStore.closeFile(path);
    });
  } else {
    projectStore.closeFile(path);
  }
}

// 注册 DSL 语言
function registerDSLLanguage() {
  monaco.languages.register({ id: 'agent-dsl' });

  monaco.languages.setMonarchTokensProvider('agent-dsl', {
    tokenizer: {
      root: [
        [/^(Class|ID|Capability|DataScope|SubAgents):/, 'keyword'],
        [/^>.*$/, 'string'],
        [/^-\s*AgentRef:/, 'type'],
        [/\[seq:\s*\d+\]/, 'number'],
        [/\[seq:\s*\d+,\s*depends:.*?\]/, 'number'],
        [/#\s*类型:.*$/, 'comment'],
        [/[a-zA-Z_\u4e00-\u9fa5][a-zA-Z0-9_\u4e00-\u9fa5]*/, 'identifier'],
      ],
    },
  });

  monaco.editor.defineTheme('agent-dark', {
    base: 'vs-dark',
    inherit: true,
    rules: [
      { token: 'keyword', foreground: '06b6d4', fontStyle: 'bold' },
      { token: 'string', foreground: '10b981' },
      { token: 'type', foreground: 'ec4899' },
      { token: 'number', foreground: 'f59e0b' },
      { token: 'comment', foreground: '6b7280' },
      { token: 'identifier', foreground: 'e2e8f0' },
    ],
    colors: {
      'editor.background': '#0a0a1a',
      'editor.foreground': '#e2e8f0',
      'editor.lineHighlightBackground': '#1a1a2e',
      'editorCursor.foreground': '#06b6d4',
      'editor.selectionBackground': '#6366f140',
    },
  });
}

// 解析代码
async function parseCode(code: string) {
  if (isUpdatingFromGraph) return;
  // 只解析 DSL 文件
  if (!projectStore.currentFile?.endsWith('.dsl')) return;

  try {
    const { ast, errors } = await parseDSL(code);
    if (ast) {
      astStore.setAST(ast);
      // 同步更新项目级 AST
      projectStore.updateDslFileAST(projectStore.currentFile, ast);
    } else {
      // 解析失败时清空 AST
      astStore.reset();
      projectStore.updateDslFileAST(projectStore.currentFile, null);
    }
    astStore.setParseErrors(errors);

    // 设置编辑器错误标记
    updateErrorMarkers(errors);
  } catch (error) {
    console.error('Parse error:', error);
    // 异常时也清空 AST
    astStore.reset();
  }
}

// 更新编辑器错误标记
function updateErrorMarkers(errors: Array<{ line: number; column: number; message: string }>) {
  if (!editor) return;

  const model = editor.getModel();
  if (!model) return;

  if (errors.length === 0) {
    // 清除所有错误标记
    monaco.editor.setModelMarkers(model, 'dsl-parser', []);
    return;
  }

  // 转换错误为 Monaco 标记格式
  const markers: monaco.editor.IMarkerData[] = errors.map(error => {
    // 获取错误行的内容，用于计算结束列
    const lineContent = model.getLineContent(error.line) || '';
    const endColumn = Math.max(error.column + 10, lineContent.length + 1);

    // 提取简化的错误消息
    let message = error.message;
    // Lark 错误消息通常很长，提取关键部分
    const expectedMatch = message.match(/Expected one of:\s*\n([\s\S]*?)(?:\n\n|$)/);
    if (expectedMatch) {
      const expected = expectedMatch[1]
        .split('\n')
        .map(s => s.trim())
        .filter(s => s && !s.startsWith('*'))
        .slice(0, 5)
        .join(', ');
      message = `语法错误: 期望 ${expected}`;
    } else if (message.includes('Unexpected')) {
      const unexpectedMatch = message.match(/Unexpected\s+(\S+)/i);
      if (unexpectedMatch) {
        message = `语法错误: 意外的 ${unexpectedMatch[1]}`;
      }
    }

    return {
      startLineNumber: error.line,
      startColumn: error.column,
      endLineNumber: error.line,
      endColumn: endColumn,
      message: message,
      severity: monaco.MarkerSeverity.Error,
      source: 'DSL Parser',
    };
  });

  monaco.editor.setModelMarkers(model, 'dsl-parser', markers);
}

// 防抖解析
function debouncedParse(code: string) {
  if (parseTimeout) {
    clearTimeout(parseTimeout);
  }
  parseTimeout = window.setTimeout(() => {
    parseCode(code);
  }, 500);
}

// 保存文件
async function saveFile() {
  if (!projectStore.currentProject || !projectStore.currentFile || !editor) return;

  const content = editor.getValue();
  try {
    const result = await apiSaveFile(projectStore.currentProject, projectStore.currentFile, content);
    if (result.success) {
      originalContent.value = content;
      isModified.value = false;
      projectStore.markFileSaved(projectStore.currentFile, content);
    }
  } catch (error) {
    console.error('保存失败:', error);
  }
}

// 按路径保存文件
async function saveFileByPath(path: string) {
  if (!projectStore.currentProject) return;

  const file = projectStore.openFiles.find(f => f.path === path);
  if (!file) return;

  try {
    const result = await apiSaveFile(projectStore.currentProject, path, file.content);
    if (result.success) {
      projectStore.markFileSaved(path, file.content);
      if (path === projectStore.currentFile) {
        originalContent.value = file.content;
        isModified.value = false;
      }
    }
  } catch (error) {
    console.error('保存失败:', error);
  }
}

// 自动保存
function triggerAutoSave() {
  if (!autoSaveEnabled.value || !isModified.value) return;

  if (autoSaveTimeout) {
    clearTimeout(autoSaveTimeout);
  }

  autoSaveTimeout = window.setTimeout(() => {
    if (isModified.value) {
      saveFile();
    }
  }, AUTO_SAVE_DELAY);
}

// 键盘快捷键
function handleKeyDown(e: KeyboardEvent) {
  if ((e.ctrlKey || e.metaKey) && e.key === 's') {
    e.preventDefault();
    saveFile();
  }
}

onMounted(() => {
  if (!editorContainer.value) return;

  registerDSLLanguage();

  // 注册智能补全（传入获取外部智能体 ID 的函数）
  completionDisposable = registerDSLCompletion(() => {
    // 从 AST store 获取已解析的智能体 ID
    return astStore.agents.map(agent => agent.id);
  });

  editor = monaco.editor.create(editorContainer.value, {
    value: '',
    language: 'agent-dsl',
    theme: 'agent-dark',
    fontSize: 14,
    lineNumbers: 'on',
    minimap: { enabled: false },
    scrollBeyondLastLine: false,
    automaticLayout: true,
    tabSize: 2,
    wordWrap: 'on',
    padding: { top: 16, bottom: 16 },
  });

  // 监听内容变化
  editor.onDidChangeModelContent(() => {
    const code = editor?.getValue() || '';
    isModified.value = code !== originalContent.value;
    projectStore.updateCurrentFileContent(code);
    debouncedParse(code);
    // 触发自动保存
    triggerAutoSave();
  });

  // 监听光标位置变化，根据行号定位到对应的 Agent
  editor.onDidChangeCursorPosition((e) => {
    if (!projectStore.currentFile?.endsWith('.dsl')) return;

    // 当 NodeEditor 弹框打开时，不要改变 activeNodeId，避免弹框内容被重置
    if (uiStore.isNodeEditorOpen) return;

    const lineNumber = e.position.lineNumber;
    // 查找光标所在行对应的 Agent
    const agent = astStore.agents.find(a => {
      if (!a._range) return false;
      return lineNumber >= a._range.startLine && lineNumber <= a._range.endLine;
    });

    if (agent && agent.id !== astStore.activeNodeId) {
      astStore.setActiveNode(agent.id);
    }
  });

  // 添加键盘快捷键
  window.addEventListener('keydown', handleKeyDown);
});

onUnmounted(() => {
  if (parseTimeout) {
    clearTimeout(parseTimeout);
  }
  if (autoSaveTimeout) {
    clearTimeout(autoSaveTimeout);
  }
  completionDisposable?.dispose();
  window.removeEventListener('keydown', handleKeyDown);
  editor?.dispose();
});

// 监听当前文件变化（活动文件切换）
watch(
  () => projectStore.activeFileIndex,
  (newIndex, oldIndex) => {
    if (!editor || newIndex < 0) return;

    const file = projectStore.openFiles[newIndex];
    if (file) {
      originalContent.value = file.originalContent;
      isModified.value = file.isModified;

      // 设置语言
      const model = editor.getModel();
      if (model) {
        const lang = file.path.endsWith('.dsl') ? 'agent-dsl' : 'plaintext';
        monaco.editor.setModelLanguage(model, lang);
        monaco.editor.setModelMarkers(model, 'dsl-parser', []);
      }

      // 只在内容真正变化时才设置值（避免触发不必要的重绘）
      const currentValue = editor.getValue();
      if (currentValue !== file.content) {
        editor.setValue(file.content);
      }

      // 如果是 DSL 文件，更新当前 AST store（从已缓存的项目级 AST 中获取）
      if (file.path.endsWith('.dsl')) {
        // 检查该文件是否已经在 projectDslFiles 中解析过
        const cachedFile = projectStore.projectDslFiles.find(f => f.path === file.path);
        if (cachedFile && cachedFile.ast) {
          // 已缓存，直接使用缓存的 AST，不触发重新解析
          astStore.setAST(cachedFile.ast);
          astStore.setParseErrors([]);
        } else {
          // 未缓存，需要解析
          parseCode(file.content);
        }
      } else {
        astStore.reset();
      }
    }
  }
);

// 监听当前文件变化（兼容旧逻辑）
watch(
  () => projectStore.currentFile,
  (newFile) => {
    if (!editor) return;

    if (!newFile) {
      editor.setValue('');
      originalContent.value = '';
      isModified.value = false;
      const model = editor.getModel();
      if (model) {
        monaco.editor.setModelMarkers(model, 'dsl-parser', []);
      }
      astStore.reset();
    }
  }
);

// 监听 AST 变化，从图形同步到编辑器
watch(
  () => [astStore.agents, astStore.edges],
  async (newVal, oldVal) => {
    if (!editor || astStore.agents.length === 0) return;
    if (isUpdatingFromGraph) return;
    if (!projectStore.currentFile?.endsWith('.dsl')) return;

    // 检查是否是从图形编辑触发的变化
    if (astStore.isDirty) {
      isUpdatingFromGraph = true;
      try {
        const code = await generateDSL({
          agents: astStore.agents,
          edges: astStore.edges,
        });
        const currentCode = editor.getValue();
        if (code && code !== currentCode) {
          const position = editor.getPosition();
          editor.setValue(code);
          if (position) {
            editor.setPosition(position);
          }
          isModified.value = code !== originalContent.value;
        }
      } catch (error) {
        console.error('Generate error:', error);
      } finally {
        isUpdatingFromGraph = false;
      }
    }
  },
  { deep: true }
);

// 暴露方法给父组件
defineExpose({
  updateContent: (code: string) => {
    if (editor) {
      isUpdatingFromGraph = true;
      editor.setValue(code);
      isUpdatingFromGraph = false;
    }
  },
  getValue: () => editor?.getValue() || '',
  save: saveFile,
});
</script>

<style scoped>
.editor-wrapper {
  display: flex;
  flex-direction: column;
  height: 100%;
  background: #0a0a1a;
}

.editor-tabs {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 8px;
  min-height: 36px;
  background: rgba(255, 255, 255, 0.03);
  border-bottom: 1px solid rgba(255, 255, 255, 0.1);
}

.tabs-container {
  display: flex;
  align-items: center;
  gap: 2px;
  overflow-x: auto;
  flex: 1;
  padding: 4px 0;
}

.tabs-container::-webkit-scrollbar {
  height: 3px;
}

.tabs-container::-webkit-scrollbar-thumb {
  background: rgba(255, 255, 255, 0.2);
  border-radius: 2px;
}

.tab {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 6px 8px;
  font-size: 12px;
  color: #888;
  background: rgba(255, 255, 255, 0.03);
  border-radius: 4px 4px 0 0;
  cursor: pointer;
  transition: all 0.2s;
  white-space: nowrap;
  border: 1px solid transparent;
  border-bottom: none;
}

.tab:hover {
  background: rgba(255, 255, 255, 0.08);
  color: #bbb;
}

.tab.active {
  background: #0a0a1a;
  color: #fff;
  border-color: rgba(6, 182, 212, 0.3);
}

.tab-icon {
  color: #06b6d4;
  font-size: 10px;
}

.tab-name {
  max-width: 120px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.tab-modified {
  color: #f59e0b;
  font-size: 10px;
}

.tab-close {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 16px;
  height: 16px;
  font-size: 14px;
  color: #666;
  background: transparent;
  border: none;
  border-radius: 3px;
  cursor: pointer;
  transition: all 0.2s;
  margin-left: 2px;
}

.tab-close:hover {
  background: rgba(255, 255, 255, 0.15);
  color: #ff6b6b;
}

.tab-actions {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-left: 8px;
}

.auto-save-indicator {
  font-size: 11px;
  color: #10b981;
  opacity: 0.8;
}

.save-btn {
  padding: 4px 12px;
  font-size: 12px;
  background: rgba(6, 182, 212, 0.2);
  border: 1px solid rgba(6, 182, 212, 0.4);
  border-radius: 4px;
  color: #06b6d4;
  cursor: pointer;
  transition: all 0.2s;
}

.save-btn:hover:not(:disabled) {
  background: rgba(6, 182, 212, 0.3);
}

.save-btn:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}

.no-file-hint {
  display: flex;
  align-items: center;
  justify-content: center;
  height: 100%;
  color: #666;
  font-size: 14px;
}

.editor-container {
  flex: 1;
}

.editor-container.hidden {
  display: none;
}
</style>
