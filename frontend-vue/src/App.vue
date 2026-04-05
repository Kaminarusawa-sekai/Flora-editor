<template>
  <div class="app-root">
    <!-- 背景层 -->
    <div class="app-background"></div>

    <!-- 主内容区 - 可拖拽分栏 -->
    <Splitpanes class="main-splitpanes" @resize="onResize">
      <!-- 左侧：文件目录栏 -->
      <Pane :size="leftPaneSize" :min-size="10" :max-size="30">
        <section class="glass-panel file-tree-panel">
          <div class="panel-header">
            <span class="traffic-lights">
              <span class="light red"></span>
              <span class="light yellow"></span>
              <span class="light green"></span>
            </span>
            <span>EXPLORER</span>
          </div>
          <div class="panel-content">
            <FileTree />
          </div>
        </section>
      </Pane>

      <!-- 中间：代码编辑器 -->
      <Pane :size="centerPaneSize" :min-size="30">
        <section class="glass-panel code-editor-panel">
          <div class="panel-content editor-content">
            <MonacoEditor />
          </div>
          <div class="editor-footer">
            <span class="editor-footer-item" :class="{ success: astStore.parseErrors.length === 0, error: astStore.parseErrors.length > 0 }">
              <span>{{ astStore.parseErrors.length === 0 ? '✓' : '✗' }}</span>
              <span>{{ astStore.parseErrors.length === 0 ? '解析成功' : '解析错误' }}</span>
            </span>
            <span class="editor-footer-item">
              <span>节点: {{ astStore.agents.length }}</span>
            </span>
            <span class="editor-footer-item">
              <span>关系: {{ astStore.edges.length }}</span>
            </span>
            <span class="editor-footer-item">
              <span>DSL</span>
            </span>
            <span class="editor-footer-item">
              <span>UTF-8</span>
            </span>
          </div>
        </section>
      </Pane>

      <!-- 右侧：双图视图 -->
      <Pane :size="rightPaneSize" :min-size="20" :max-size="50">
        <Splitpanes horizontal class="right-splitpanes">
          <!-- DATA FLOW 面板 -->
          <Pane :size="50">
            <section class="glass-panel node-panel">
              <div class="panel-header">
                <span>DATA FLOW</span>
                <span class="dot-indicator" :class="{ active: astStore.agents.length > 0 }"></span>
              </div>
              <div class="panel-content node-canvas">
                <DataFlowView />
              </div>
            </section>
          </Pane>

          <!-- LOGIC TREE 面板 -->
          <Pane :size="50">
            <section class="glass-panel node-panel">
              <div class="panel-header">
                <span>LOGIC TREE</span>
                <span class="dot-indicator" :class="{ active: astStore.agents.length > 0 }"></span>
              </div>
              <div class="panel-content node-canvas">
                <LogicTreeView />
              </div>
            </section>
          </Pane>
        </Splitpanes>
      </Pane>
    </Splitpanes>

    <!-- 底部浮动控制 -->
    <FloatingControls />

    <!-- 节点编辑浮层 -->
    <NodeEditor v-if="uiStore.isNodeEditorOpen" />

    <!-- AI 导入向导 -->
    <ImportWizard v-if="uiStore.isImportWizardOpen" />

    <!-- 冲突对话框 -->
    <ConflictDialog />
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue';
import { Splitpanes, Pane } from 'splitpanes';
import 'splitpanes/dist/splitpanes.css';
import { useASTStore } from '@/stores/astStore';
import { useUIStore } from '@/stores/uiStore';
import FileTree from '@/components/layout/FileTree.vue';
import MonacoEditor from '@/components/editor/MonacoEditor.vue';
import DataFlowView from '@/components/graph/DataFlowView.vue';
import LogicTreeView from '@/components/graph/LogicTreeView.vue';
import FloatingControls from '@/components/layout/FloatingControls.vue';
import NodeEditor from '@/components/panel/NodeEditor.vue';
import ImportWizard from '@/components/panel/ImportWizard.vue';
import ConflictDialog from '@/components/panel/ConflictDialog.vue';

const astStore = useASTStore();
const uiStore = useUIStore();

// 分栏尺寸（百分比）
const leftPaneSize = ref(15);
const centerPaneSize = ref(55);
const rightPaneSize = ref(30);

function onResize(event: { size: number }[]) {
  if (event.length === 3) {
    leftPaneSize.value = event[0].size;
    centerPaneSize.value = event[1].size;
    rightPaneSize.value = event[2].size;
  }
}
</script>

<style scoped>
.app-root {
  width: 100vw;
  height: 100vh;
  overflow: hidden;
  position: relative;
}

.main-splitpanes {
  width: 100%;
  height: calc(100vh - 70px);
}

.right-splitpanes {
  height: 100%;
}

.glass-panel {
  width: 100%;
  height: 100%;
}

</style>

<style>
/* Splitpanes 全局样式覆盖 */
.splitpanes {
  background: transparent;
}

.splitpanes__pane {
  background: transparent;
  padding: 0 !important;
}

.splitpanes__splitter {
  background: rgba(255, 255, 255, 0.05) !important;
  border: none !important;
  position: relative;
  z-index: 10;
  transition: background 0.2s;
}

.splitpanes--vertical > .splitpanes__splitter {
  width: 1px !important;
  cursor: col-resize;
}

.splitpanes--horizontal > .splitpanes__splitter {
  height: 1px !important;
  cursor: row-resize;
}

.splitpanes__splitter:hover {
  background: var(--neon-cyan) !important;
  box-shadow: 0 0 6px var(--neon-cyan-glow);
}
</style>
