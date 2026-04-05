<template>
  <div class="file-tree">
    <!-- 项目选择器 -->
    <ProjectSelector />

    <!-- 工具栏 -->
    <div class="toolbar" v-if="projectStore.currentProject">
      <button class="tool-btn" @click="showCreateFileDialog" title="新建文件">
        <span>📄+</span>
      </button>
      <button class="tool-btn" @click="showCreateFolderDialog" title="新建文件夹">
        <span>📁+</span>
      </button>
      <button class="tool-btn" @click="refreshFileTree" title="刷新">
        <span>🔄</span>
      </button>
    </div>

    <!-- 文件树 -->
    <div class="tree-content" v-if="projectStore.currentProject">
      <FileTreeNode
        v-for="node in projectStore.fileTree"
        :key="node.path"
        :node="node"
        :depth="0"
        @select="handleFileSelect"
        @delete="handleFileDelete"
        @rename="handleFileRename"
        @create="handleCreateInFolder"
      />
      <div v-if="projectStore.fileTree.length === 0" class="empty-tree">
        <p>项目为空</p>
        <p class="hint">点击上方按钮创建文件</p>
      </div>
    </div>

    <!-- 无项目提示 -->
    <div v-else class="no-project">
      <p>请选择或创建项目</p>
    </div>

    <!-- 创建文件/文件夹对话框 -->
    <div v-if="showCreateDialog" class="dialog-overlay" @click.self="cancelCreate">
      <div class="dialog">
        <h3>{{ createType === 'file' ? '新建文件' : '新建文件夹' }}</h3>
        <p v-if="createParentPath" class="dialog-hint">在 <strong>{{ createParentPath }}</strong> 下创建</p>
        <input
          v-model="createName"
          type="text"
          :placeholder="createType === 'file' ? '文件名 (如: user.dsl)' : '文件夹名'"
          @keyup.enter="doCreate"
          ref="createInput"
        />
        <p v-if="createError" class="error">{{ createError }}</p>
        <div class="dialog-actions">
          <button class="btn-cancel" @click="cancelCreate">取消</button>
          <button class="btn-confirm" @click="doCreate" :disabled="!createName.trim()">创建</button>
        </div>
      </div>
    </div>

    <!-- 重命名对话框 -->
    <div v-if="showRenameDialog" class="dialog-overlay" @click.self="cancelRename">
      <div class="dialog">
        <h3>重命名</h3>
        <input
          v-model="renameName"
          type="text"
          placeholder="新名称"
          @keyup.enter="doRename"
          ref="renameInput"
        />
        <p v-if="renameError" class="error">{{ renameError }}</p>
        <div class="dialog-actions">
          <button class="btn-cancel" @click="cancelRename">取消</button>
          <button class="btn-confirm" @click="doRename" :disabled="!renameName.trim()">确定</button>
        </div>
      </div>
    </div>

    <!-- 删除确认对话框 -->
    <div v-if="showDeleteDialog" class="dialog-overlay" @click.self="cancelDelete">
      <div class="dialog">
        <h3>确认删除</h3>
        <p>确定要删除 <strong>{{ deletePath }}</strong> 吗？</p>
        <div class="dialog-actions">
          <button class="btn-cancel" @click="cancelDelete">取消</button>
          <button class="btn-danger" @click="doDelete">删除</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, nextTick } from 'vue';
import { useProjectStore, type FileNode } from '@/stores/projectStore';
import { useASTStore } from '@/stores/astStore';
import * as api from '@/services/api';
import ProjectSelector from './ProjectSelector.vue';
import FileTreeNode from './FileTreeNode.vue';

const projectStore = useProjectStore();
const astStore = useASTStore();

// 创建对话框
const showCreateDialog = ref(false);
const createType = ref<'file' | 'directory'>('file');
const createName = ref('');
const createError = ref('');
const createInput = ref<HTMLInputElement | null>(null);
const createParentPath = ref(''); // 父目录路径，空表示根目录

// 重命名对话框
const showRenameDialog = ref(false);
const renamePath = ref('');
const renameName = ref('');
const renameError = ref('');
const renameInput = ref<HTMLInputElement | null>(null);

// 删除对话框
const showDeleteDialog = ref(false);
const deletePath = ref('');

// 刷新文件树
async function refreshFileTree() {
  if (!projectStore.currentProject) return;
  try {
    const tree = await api.getFileTree(projectStore.currentProject);
    projectStore.setFileTree(tree);
  } catch (error: any) {
    console.error('刷新文件树失败:', error);
  }
}

// 显示创建文件对话框
function showCreateFileDialog() {
  createType.value = 'file';
  createName.value = '';
  createError.value = '';
  createParentPath.value = '';
  showCreateDialog.value = true;
  nextTick(() => createInput.value?.focus());
}

// 显示创建文件夹对话框
function showCreateFolderDialog() {
  createType.value = 'directory';
  createName.value = '';
  createError.value = '';
  createParentPath.value = '';
  showCreateDialog.value = true;
  nextTick(() => createInput.value?.focus());
}

// 处理在文件夹内创建（从 FileTreeNode 触发）
function handleCreateInFolder(parentPath: string, type: 'file' | 'directory') {
  createType.value = type;
  createName.value = '';
  createError.value = '';
  createParentPath.value = parentPath;
  showCreateDialog.value = true;
  nextTick(() => createInput.value?.focus());
}

// 取消创建
function cancelCreate() {
  showCreateDialog.value = false;
}

// 执行创建
async function doCreate() {
  const name = createName.value.trim();
  if (!name || !projectStore.currentProject) return;

  // 构建完整路径
  const fullPath = createParentPath.value
    ? `${createParentPath.value}/${name}`
    : name;

  try {
    const result = await api.createFile(
      projectStore.currentProject,
      fullPath,
      createType.value,
      createType.value === 'file' ? '' : undefined
    );
    if (result.success) {
      showCreateDialog.value = false;
      await refreshFileTree();
    } else {
      createError.value = result.message || '创建失败';
    }
  } catch (error: any) {
    createError.value = error.response?.data?.message || error.message || '创建失败';
  }
}

// 处理文件选择
async function handleFileSelect(node: FileNode) {
  if (node.type === 'file' && projectStore.currentProject) {
    try {
      const { content } = await api.readFile(projectStore.currentProject, node.path);
      // 使用新的 openFile 方法（支持多标签）
      projectStore.openFile(node.path, content);

      // 如果是 DSL 文件，解析并更新 AST
      if (node.name.endsWith('.dsl')) {
        const { ast, errors } = await api.parseDSL(content);
        if (ast) {
          astStore.setAST(ast);
        }
        astStore.setParseErrors(errors);
      }
    } catch (error: any) {
      console.error('读取文件失败:', error);
    }
  }
}

// 处理文件删除
function handleFileDelete(path: string) {
  deletePath.value = path;
  showDeleteDialog.value = true;
}

// 取消删除
function cancelDelete() {
  showDeleteDialog.value = false;
  deletePath.value = '';
}

// 执行删除
async function doDelete() {
  if (!deletePath.value || !projectStore.currentProject) return;

  try {
    const result = await api.deleteFile(projectStore.currentProject, deletePath.value);
    if (result.success) {
      // 如果删除的文件已打开，关闭标签
      projectStore.closeFile(deletePath.value);
      // 如果删除的是当前文件，清空 AST
      if (projectStore.currentFile === deletePath.value || !projectStore.currentFile) {
        astStore.reset();
      }
      await refreshFileTree();
    }
  } catch (error: any) {
    console.error('删除失败:', error);
  } finally {
    showDeleteDialog.value = false;
    deletePath.value = '';
  }
}

// 处理重命名
function handleFileRename(path: string) {
  renamePath.value = path;
  // 提取文件名
  const parts = path.split('/');
  renameName.value = parts[parts.length - 1];
  renameError.value = '';
  showRenameDialog.value = true;
  nextTick(() => renameInput.value?.focus());
}

// 取消重命名
function cancelRename() {
  showRenameDialog.value = false;
  renamePath.value = '';
  renameName.value = '';
}

// 执行重命名
async function doRename() {
  const newName = renameName.value.trim();
  if (!newName || !renamePath.value || !projectStore.currentProject) return;

  // 构建新路径
  const parts = renamePath.value.split('/');
  parts[parts.length - 1] = newName;
  const newPath = parts.join('/');

  try {
    const result = await api.renameFile(projectStore.currentProject, renamePath.value, newPath);
    if (result.success) {
      // 如果重命名的是当前文件，更新路径
      if (projectStore.currentFile === renamePath.value) {
        projectStore.setCurrentFile(newPath, projectStore.currentFileContent);
      }
      await refreshFileTree();
      showRenameDialog.value = false;
    } else {
      renameError.value = result.message || '重命名失败';
    }
  } catch (error: any) {
    renameError.value = error.response?.data?.message || error.message || '重命名失败';
  }
}
</script>

<style scoped>
.file-tree {
  display: flex;
  flex-direction: column;
  height: 100%;
  padding: 8px;
}

.toolbar {
  display: flex;
  gap: 4px;
  padding: 8px 0;
  border-bottom: 1px solid rgba(255, 255, 255, 0.1);
  margin-bottom: 8px;
}

.tool-btn {
  padding: 4px 8px;
  background: rgba(255, 255, 255, 0.05);
  border: 1px solid rgba(255, 255, 255, 0.1);
  border-radius: 4px;
  cursor: pointer;
  font-size: 12px;
  transition: all 0.2s;
}

.tool-btn:hover {
  background: rgba(255, 255, 255, 0.1);
  border-color: rgba(6, 182, 212, 0.5);
}

.tree-content {
  flex: 1;
  overflow-y: auto;
}

.empty-tree {
  padding: 20px;
  text-align: center;
  color: #666;
}

.empty-tree p {
  margin: 4px 0;
}

.empty-tree .hint {
  font-size: 12px;
  color: #555;
}

.no-project {
  padding: 20px;
  text-align: center;
  color: #666;
}

/* 对话框样式 */
.dialog-overlay {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(0, 0, 0, 0.7);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 2000;
}

.dialog {
  background: rgba(25, 25, 45, 0.98);
  border: 1px solid rgba(255, 255, 255, 0.15);
  border-radius: 12px;
  padding: 24px;
  min-width: 320px;
  max-width: 400px;
}

.dialog h3 {
  margin: 0 0 16px 0;
  font-size: 18px;
  color: #fff;
}

.dialog-hint {
  margin: -8px 0 12px 0;
  font-size: 12px;
  color: #888;
}

.dialog-hint strong {
  color: #06b6d4;
}

.dialog input {
  width: 100%;
  padding: 10px 12px;
  background: rgba(0, 0, 0, 0.3);
  border: 1px solid rgba(255, 255, 255, 0.2);
  border-radius: 6px;
  color: #fff;
  font-size: 14px;
  outline: none;
  box-sizing: border-box;
}

.dialog input:focus {
  border-color: #06b6d4;
}

.dialog .error {
  margin: 8px 0 0 0;
  font-size: 12px;
  color: #ef4444;
}

.dialog p {
  margin: 0 0 8px 0;
  color: #ccc;
  font-size: 14px;
}

.dialog-actions {
  display: flex;
  justify-content: flex-end;
  gap: 12px;
  margin-top: 20px;
}

.dialog-actions button {
  padding: 8px 16px;
  border-radius: 6px;
  font-size: 14px;
  cursor: pointer;
  transition: all 0.2s;
}

.btn-cancel {
  background: transparent;
  border: 1px solid rgba(255, 255, 255, 0.2);
  color: #aaa;
}

.btn-cancel:hover {
  background: rgba(255, 255, 255, 0.1);
}

.btn-confirm {
  background: #06b6d4;
  border: none;
  color: #fff;
}

.btn-confirm:hover:not(:disabled) {
  background: #0891b2;
}

.btn-confirm:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.btn-danger {
  background: #ef4444;
  border: none;
  color: #fff;
}

.btn-danger:hover {
  background: #dc2626;
}
</style>
