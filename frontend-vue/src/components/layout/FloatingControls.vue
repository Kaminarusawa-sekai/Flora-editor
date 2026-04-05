<template>
  <div class="floating-controls-wrapper">
    <div class="floating-controls-bar">
      <!-- 彩虹圆环 Logo -->
      <div class="logo-ring">
        <div class="ring-outer"></div>
        <div class="ring-inner">
          <span>A</span>
        </div>
      </div>

      <div class="divider"></div>

      <!-- 撤销 -->
      <button
        @click="handleUndo"
        :disabled="!astStore.canUndo"
        class="ctrl-btn"
        title="撤销 (Ctrl+Z)"
      >
        <span class="icon">↩</span>
        <span class="label">撤销</span>
      </button>

      <!-- 重做 -->
      <button
        @click="handleRedo"
        :disabled="!astStore.canRedo"
        class="ctrl-btn"
        title="重做 (Ctrl+Y)"
      >
        <span class="icon">↪</span>
        <span class="label">重做</span>
      </button>

      <div class="divider"></div>

      <!-- Neo4j 连接 -->
      <button
        @click="handleNeo4jToggle"
        :disabled="isConnecting"
        :class="['ctrl-btn', uiStore.neo4jConnected ? 'connected' : '']"
        :title="uiStore.neo4jConnected ? '断开 Neo4j' : '连接 Neo4j'"
      >
        <span v-if="isConnecting" class="spinner">⟳</span>
        <span v-else class="icon">🗄</span>
        <span class="label">{{ uiStore.neo4jConnected ? '已连接' : 'Neo4j' }}</span>
      </button>

      <!-- 导入 -->
      <button
        @click="uiStore.setImportWizardOpen(true)"
        class="ctrl-btn"
        title="导入"
      >
        <span class="icon">📥</span>
        <span class="label">导入</span>
      </button>

      <!-- 同步到 Neo4j -->
      <button
        @click="handleSyncToNeo4j"
        :disabled="!uiStore.neo4jConnected || isSyncing || !projectStore.currentProject"
        :class="['ctrl-btn', uiStore.neo4jConnected && projectStore.currentProject ? 'highlight' : '']"
        title="同步项目到 Neo4j"
      >
        <span v-if="isSyncing" class="spinner">⟳</span>
        <span v-else class="icon">💾</span>
        <span class="label">同步</span>
      </button>

      <!-- 运行 -->
      <button
        class="ctrl-btn"
        title="运行"
      >
        <span class="icon">▶</span>
        <span class="label">运行</span>
      </button>

      <!-- 当前项目显示 -->
      <div v-if="projectStore.currentProject" class="project-indicator">
        <span class="project-icon diamond-icon">◆</span>
        <span class="project-name">{{ projectStore.currentProject }}</span>
      </div>
    </div>

    <!-- 同步结果提示 -->
    <div v-if="syncMessage" class="sync-message" :class="syncSuccess ? 'success' : 'error'">
      {{ syncMessage }}
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, onUnmounted } from 'vue';
import { useUIStore } from '@/stores/uiStore';
import { useASTStore } from '@/stores/astStore';
import { useProjectStore } from '@/stores/projectStore';
import { connectNeo4j, disconnectNeo4j, syncProjectToNeo4j, getProjectTopology } from '@/services/api';

const uiStore = useUIStore();
const astStore = useASTStore();
const projectStore = useProjectStore();
const isConnecting = ref(false);
const isSyncing = ref(false);
const syncMessage = ref('');

// 撤销
function handleUndo() {
  astStore.undo();
}

// 重做
function handleRedo() {
  astStore.redo();
}

// 键盘快捷键处理
function handleKeydown(event: KeyboardEvent) {
  // Ctrl+Z 撤销
  if (event.ctrlKey && event.key === 'z' && !event.shiftKey) {
    event.preventDefault();
    handleUndo();
  }
  // Ctrl+Y 或 Ctrl+Shift+Z 重做
  if ((event.ctrlKey && event.key === 'y') || (event.ctrlKey && event.shiftKey && event.key === 'z')) {
    event.preventDefault();
    handleRedo();
  }
}

// 生命周期
onMounted(() => {
  window.addEventListener('keydown', handleKeydown);
});

onUnmounted(() => {
  window.removeEventListener('keydown', handleKeydown);
});

const syncSuccess = ref(false);

async function handleNeo4jToggle() {
  isConnecting.value = true;
  try {
    if (uiStore.neo4jConnected) {
      await disconnectNeo4j();
      uiStore.setNeo4jConnected(false);
    } else {
      const result = await connectNeo4j();
      uiStore.setNeo4jConnected(result.connected);
      if (result.connected && projectStore.currentProject) {
        // 加载当前项目的拓扑
        const ast = await getProjectTopology(projectStore.currentProject);
        if (ast && ast.agents.length > 0) {
          astStore.setAST(ast);
        }
      }
    }
  } catch (error) {
    console.error('Neo4j 操作失败:', error);
  } finally {
    isConnecting.value = false;
  }
}

async function handleSyncToNeo4j() {
  if (!uiStore.neo4jConnected || !projectStore.currentProject) return;

  isSyncing.value = true;
  syncMessage.value = '';

  try {
    const result = await syncProjectToNeo4j(projectStore.currentProject);
    syncSuccess.value = result.success;
    syncMessage.value = result.message || (result.success ? '同步成功' : '同步失败');

    // 3秒后清除消息
    setTimeout(() => {
      syncMessage.value = '';
    }, 3000);
  } catch (error: any) {
    syncSuccess.value = false;
    syncMessage.value = error.message || '同步失败';
    setTimeout(() => {
      syncMessage.value = '';
    }, 3000);
  } finally {
    isSyncing.value = false;
  }
}
</script>

<style scoped>
.floating-controls-wrapper {
  position: fixed;
  bottom: 20px;
  left: 50%;
  transform: translateX(-50%);
  z-index: 100;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
}

.floating-controls-bar {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 12px;
  background: var(--glass-bg);
  backdrop-filter: blur(25px) saturate(120%);
  -webkit-backdrop-filter: blur(25px) saturate(120%);
  border-radius: 50px;
  border: 1px solid var(--glass-border);
  box-shadow:
    0 10px 40px rgba(0, 0, 0, 0.4),
    inset 0 1px 1px var(--glass-highlight);
  padding: 10px 20px;
}

/* Logo 彩虹圆环 */
.logo-ring {
  position: relative;
  width: 36px;
  height: 36px;
}

.ring-outer {
  position: absolute;
  inset: 0;
  border-radius: 50%;
  background: conic-gradient(
    from 0deg,
    var(--neon-cyan),
    var(--neon-purple),
    var(--neon-orange),
    var(--neon-green),
    var(--neon-red),
    var(--neon-blue),
    var(--neon-cyan)
  );
  animation: spin 4s linear infinite;
}

.ring-inner {
  position: absolute;
  inset: 3px;
  border-radius: 50%;
  background: #1a1a2e;
  display: flex;
  align-items: center;
  justify-content: center;
}

.ring-inner span {
  color: white;
  font-weight: bold;
  font-size: 14px;
}

@keyframes spin {
  from { transform: rotate(0deg); }
  to { transform: rotate(360deg); }
}

/* 分隔线 */
.divider {
  width: 1px;
  height: 24px;
  background: rgba(255, 255, 255, 0.15);
}

/* 控制按钮 */
.ctrl-btn {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 6px;
  padding: 8px 14px;
  border-radius: 20px;
  border: none;
  background: transparent;
  color: var(--text-dim);
  font-size: 12px;
  cursor: pointer;
  transition: all 0.2s;
  white-space: nowrap;
}

.ctrl-btn:hover {
  color: var(--text-white);
  background: rgba(255, 255, 255, 0.08);
}

.ctrl-btn:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}

.ctrl-btn.connected {
  color: var(--neon-green);
  background: rgba(0, 255, 136, 0.1);
  border: 1px solid rgba(0, 255, 136, 0.3);
}

.ctrl-btn.highlight {
  color: var(--neon-cyan);
  background: rgba(0, 247, 255, 0.1);
  border: 1px solid rgba(0, 247, 255, 0.3);
}

.ctrl-btn .icon {
  font-size: 14px;
}

.ctrl-btn .label {
  font-size: 12px;
}

.ctrl-btn .spinner {
  font-size: 14px;
  animation: spin 1s linear infinite;
}

/* 项目指示器 */
.project-indicator {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 6px 12px;
  background: rgba(255, 255, 255, 0.05);
  border-radius: 15px;
  font-size: 12px;
  color: #888;
}

.project-icon {
  font-size: 12px;
}

.diamond-icon {
  color: #ff9d00;
  text-shadow: 0 0 8px rgba(255, 157, 0, 0.6);
}

.project-name {
  max-width: 100px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

/* 同步消息 */
.sync-message {
  padding: 8px 16px;
  border-radius: 20px;
  font-size: 12px;
  animation: fadeIn 0.3s ease;
}

.sync-message.success {
  background: rgba(0, 255, 136, 0.2);
  color: #00ff88;
  border: 1px solid rgba(0, 255, 136, 0.3);
}

.sync-message.error {
  background: rgba(255, 68, 68, 0.2);
  color: #ff4444;
  border: 1px solid rgba(255, 68, 68, 0.3);
}

@keyframes fadeIn {
  from { opacity: 0; transform: translateY(10px); }
  to { opacity: 1; transform: translateY(0); }
}
</style>
