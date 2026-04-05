<template>
  <div class="project-selector">
    <!-- 当前项目显示 -->
    <div class="current-project" @click="toggleDropdown">
      <span class="project-icon diamond-icon">◆</span>
      <span class="project-name">{{ currentProject || '选择项目' }}</span>
      <span class="dropdown-arrow" :class="{ open: isOpen }">▼</span>
    </div>

    <!-- 下拉菜单 -->
    <div v-if="isOpen" class="dropdown-menu">
      <!-- 项目列表 -->
      <div class="project-list">
        <div
          v-for="project in projects"
          :key="project.name"
          class="project-item"
          :class="{ active: project.name === currentProject }"
          @click="selectProject(project.name)"
        >
          <span class="item-icon diamond-icon">◆</span>
          <span class="item-name">{{ project.name }}</span>
          <span
            class="item-delete"
            @click.stop="confirmDeleteProject(project.name)"
            title="删除项目"
          >🗑</span>
        </div>

        <div v-if="projects.length === 0" class="no-projects">
          暂无项目
        </div>
      </div>

      <!-- 分隔线 -->
      <div class="divider"></div>

      <!-- 新建项目 -->
      <div class="new-project" @click="showCreateDialog">
        <span class="item-icon">➕</span>
        <span>新建项目</span>
      </div>
    </div>

    <!-- 新建项目对话框 -->
    <div v-if="showCreate" class="dialog-overlay" @click.self="cancelCreate">
      <div class="dialog">
        <h3>新建项目</h3>
        <input
          v-model="newProjectName"
          type="text"
          placeholder="输入项目名称"
          @keyup.enter="createProject"
          ref="nameInput"
        />
        <p class="hint">只允许字母、数字、下划线和中划线</p>
        <p v-if="createError" class="error">{{ createError }}</p>
        <div class="dialog-actions">
          <button class="btn-cancel" @click="cancelCreate">取消</button>
          <button class="btn-confirm" @click="createProject" :disabled="!isValidName">创建</button>
        </div>
      </div>
    </div>

    <!-- 删除确认对话框 -->
    <div v-if="showDeleteConfirm" class="dialog-overlay" @click.self="cancelDelete">
      <div class="dialog">
        <h3>确认删除</h3>
        <p>确定要删除项目 <strong>{{ projectToDelete }}</strong> 吗？</p>
        <p class="warning">此操作将删除项目中的所有文件，且无法恢复！</p>
        <div class="dialog-actions">
          <button class="btn-cancel" @click="cancelDelete">取消</button>
          <button class="btn-danger" @click="doDeleteProject">删除</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted, nextTick } from 'vue';
import { useProjectStore } from '@/stores/projectStore';
import * as api from '@/services/api';

const projectStore = useProjectStore();

const isOpen = ref(false);
const showCreate = ref(false);
const showDeleteConfirm = ref(false);
const newProjectName = ref('');
const createError = ref('');
const projectToDelete = ref('');
const nameInput = ref<HTMLInputElement | null>(null);

// 计算属性
const currentProject = computed(() => projectStore.currentProject);
const projects = computed(() => projectStore.projects);

const isValidName = computed(() => {
  const name = newProjectName.value.trim();
  return name.length > 0 && name.length <= 50 && /^[a-zA-Z0-9_\-]+$/.test(name);
});

// 切换下拉菜单
function toggleDropdown() {
  isOpen.value = !isOpen.value;
}

// 点击外部关闭
function handleClickOutside(event: MouseEvent) {
  const target = event.target as HTMLElement;
  if (!target.closest('.project-selector')) {
    isOpen.value = false;
  }
}

// 选择项目
async function selectProject(name: string) {
  isOpen.value = false;
  if (name === currentProject.value) return;

  projectStore.setLoading(true);
  try {
    projectStore.setCurrentProject(name);
    // 加载文件树
    const tree = await api.getFileTree(name);
    projectStore.setFileTree(tree);

    // 加载所有 DSL 文件的 AST
    await loadProjectDslAST(name);
  } catch (error: any) {
    projectStore.setError(error.message || '加载项目失败');
  } finally {
    projectStore.setLoading(false);
  }
}

// 加载项目所有 DSL 文件的 AST
async function loadProjectDslAST(projectName: string) {
  try {
    const { files, mergedAST } = await api.getProjectAllDslAST(projectName);
    const dslFiles = files.map(f => ({
      path: f.path,
      ast: f.ast,
      agents: f.ast?.agents || [],
      edges: f.ast?.edges || [],
    }));
    projectStore.setProjectDslFiles(dslFiles);
  } catch (error) {
    console.error('加载项目 DSL 文件失败:', error);
    projectStore.clearProjectAST();
  }
}

// 显示创建对话框
function showCreateDialog() {
  isOpen.value = false;
  showCreate.value = true;
  newProjectName.value = '';
  createError.value = '';
  nextTick(() => {
    nameInput.value?.focus();
  });
}

// 取消创建
function cancelCreate() {
  showCreate.value = false;
  newProjectName.value = '';
  createError.value = '';
}

// 创建项目
async function createProject() {
  if (!isValidName.value) return;

  const name = newProjectName.value.trim();
  try {
    const result = await api.createProject(name);
    if (result.success && result.project) {
      projectStore.addProject(result.project);
      showCreate.value = false;
      // 自动切换到新项目
      await selectProject(name);
    } else {
      createError.value = result.message || '创建失败';
    }
  } catch (error: any) {
    createError.value = error.response?.data?.message || error.message || '创建失败';
  }
}

// 确认删除项目
function confirmDeleteProject(name: string) {
  projectToDelete.value = name;
  showDeleteConfirm.value = true;
  isOpen.value = false;
}

// 取消删除
function cancelDelete() {
  showDeleteConfirm.value = false;
  projectToDelete.value = '';
}

// 执行删除
async function doDeleteProject() {
  const name = projectToDelete.value;
  try {
    const result = await api.deleteProject(name);
    if (result.success) {
      projectStore.removeProject(name);
      // 如果删除的是当前项目，切换到第一个项目
      if (projects.value.length > 0 && !currentProject.value) {
        await selectProject(projects.value[0].name);
      }
    }
  } catch (error: any) {
    console.error('删除项目失败:', error);
  } finally {
    showDeleteConfirm.value = false;
    projectToDelete.value = '';
  }
}

// 加载项目列表
async function loadProjects() {
  projectStore.setLoading(true);
  try {
    const projectList = await api.getProjects();
    projectStore.setProjects(projectList);

    // 如果有项目，自动选择第一个
    if (projectList.length > 0 && !currentProject.value) {
      await selectProject(projectList[0].name);
    }
  } catch (error: any) {
    projectStore.setError(error.message || '加载项目列表失败');
  } finally {
    projectStore.setLoading(false);
  }
}

// 生命周期
onMounted(() => {
  document.addEventListener('click', handleClickOutside);
  loadProjects();
});

onUnmounted(() => {
  document.removeEventListener('click', handleClickOutside);
});
</script>

<style scoped>
.project-selector {
  position: relative;
  user-select: none;
}

.current-project {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 12px;
  background: rgba(255, 255, 255, 0.05);
  border: 1px solid rgba(255, 255, 255, 0.1);
  border-radius: 6px;
  cursor: pointer;
  transition: all 0.2s;
}

.current-project:hover {
  background: rgba(255, 255, 255, 0.1);
  border-color: rgba(6, 182, 212, 0.5);
}

.project-icon {
  font-size: 16px;
}

.diamond-icon {
  color: #ff9d00;
  text-shadow: 0 0 8px rgba(255, 157, 0, 0.6);
}

.project-name {
  flex: 1;
  font-size: 14px;
  color: #e0e0e0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.dropdown-arrow {
  font-size: 10px;
  color: #888;
  transition: transform 0.2s;
}

.dropdown-arrow.open {
  transform: rotate(180deg);
}

.dropdown-menu {
  position: absolute;
  top: 100%;
  left: 0;
  right: 0;
  margin-top: 4px;
  background: rgba(20, 20, 35, 0.98);
  border: 1px solid rgba(255, 255, 255, 0.15);
  border-radius: 8px;
  box-shadow: 0 8px 32px rgba(0, 0, 0, 0.5);
  z-index: 1000;
  overflow: hidden;
}

.project-list {
  max-height: 200px;
  overflow-y: auto;
}

.project-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 12px;
  cursor: pointer;
  transition: background 0.2s;
}

.project-item:hover {
  background: rgba(255, 255, 255, 0.08);
}

.project-item.active {
  background: rgba(6, 182, 212, 0.15);
}

.item-icon {
  font-size: 14px;
}

.item-name {
  flex: 1;
  font-size: 13px;
  color: #d0d0d0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.item-delete {
  font-size: 12px;
  opacity: 0;
  transition: opacity 0.2s;
  padding: 4px;
}

.project-item:hover .item-delete {
  opacity: 0.6;
}

.item-delete:hover {
  opacity: 1 !important;
}

.no-projects {
  padding: 20px;
  text-align: center;
  color: #666;
  font-size: 13px;
}

.divider {
  height: 1px;
  background: rgba(255, 255, 255, 0.1);
  margin: 4px 0;
}

.new-project {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 12px;
  cursor: pointer;
  color: #06b6d4;
  font-size: 13px;
  transition: background 0.2s;
}

.new-project:hover {
  background: rgba(6, 182, 212, 0.1);
}

/* 对话框 */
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

.dialog .hint {
  margin: 8px 0 0 0;
  font-size: 12px;
  color: #666;
}

.dialog .error {
  margin: 8px 0 0 0;
  font-size: 12px;
  color: #ef4444;
}

.dialog .warning {
  margin: 8px 0 0 0;
  font-size: 13px;
  color: #f59e0b;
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
