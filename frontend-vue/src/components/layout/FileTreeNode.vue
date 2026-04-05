<template>
  <div class="tree-node">
    <!-- 节点行 -->
    <div
      class="node-row"
      :class="{ active: isActive, directory: isDirectory }"
      :style="{ paddingLeft: `${depth * 16 + 8}px` }"
      @click="handleClick"
      @dblclick="handleDoubleClick"
      @contextmenu.prevent="showContextMenu"
    >
      <!-- 展开/折叠图标 -->
      <span v-if="isDirectory" class="expand-icon" @click.stop="toggleExpand">
        {{ isExpanded ? '▼' : '▶' }}
      </span>
      <span v-else class="expand-icon"></span>

      <!-- 文件/文件夹图标 -->
      <span class="node-icon" :class="nodeIcon">
        <!-- 文件夹关闭 -->
        <svg v-if="nodeIcon === 'folder'" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
          <path d="M3 7C3 5.89543 3.89543 5 5 5H9.58579C9.851 5 10.1054 5.10536 10.2929 5.29289L12 7H19C20.1046 7 21 7.89543 21 9V17C21 18.1046 20.1046 19 19 19H5C3.89543 19 3 18.1046 3 17V7Z" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>
        </svg>
        <!-- 文件夹打开 -->
        <svg v-else-if="nodeIcon === 'folder-open'" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
          <path d="M3 7C3 5.89543 3.89543 5 5 5H9.58579C9.851 5 10.1054 5.10536 10.2929 5.29289L12 7H19C20.1046 7 21 7.89543 21 9V10M3 7V17C3 18.1046 3.89543 19 5 19H19C20.1046 19 21 18.1046 21 17V10M3 7L5 10H21" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>
        </svg>
        <!-- DSL 文件 - 六边形 -->
        <svg v-else-if="nodeIcon === 'dsl'" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
          <path d="M12 2L21 7V17L12 22L3 17V7L12 2Z" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>
          <path d="M12 8L16 10.5V15.5L12 18L8 15.5V10.5L12 8Z" fill="currentColor" opacity="0.3"/>
          <circle cx="12" cy="12" r="2" fill="currentColor"/>
        </svg>
        <!-- 配置文件 -->
        <svg v-else-if="nodeIcon === 'config'" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
          <circle cx="12" cy="12" r="3" stroke="currentColor" stroke-width="1.5"/>
          <path d="M12 2V5M12 19V22M2 12H5M19 12H22M4.93 4.93L7.05 7.05M16.95 16.95L19.07 19.07M4.93 19.07L7.05 16.95M16.95 7.05L19.07 4.93" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>
        </svg>
        <!-- JSON 文件 -->
        <svg v-else-if="nodeIcon === 'json'" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
          <path d="M8 3H6C4.89543 3 4 3.89543 4 5V19C4 20.1046 4.89543 21 6 21H8M16 3H18C19.1046 3 20 3.89543 20 5V19C20 20.1046 19.1046 21 18 21H16" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>
          <circle cx="8" cy="12" r="1.5" fill="currentColor"/>
          <circle cx="16" cy="12" r="1.5" fill="currentColor"/>
          <path d="M10 12H14" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>
        </svg>
        <!-- Markdown 文件 -->
        <svg v-else-if="nodeIcon === 'markdown'" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
          <rect x="3" y="5" width="18" height="14" rx="2" stroke="currentColor" stroke-width="1.5"/>
          <path d="M7 15V9L10 12L13 9V15M17 12L15 9.5M17 12L15 14.5M17 12H15" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>
        </svg>
        <!-- 普通文件 -->
        <svg v-else viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
          <path d="M14 2H6C4.89543 2 4 2.89543 4 4V20C4 21.1046 4.89543 22 6 22H18C19.1046 22 20 21.1046 20 20V8L14 2Z" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>
          <path d="M14 2V8H20" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>
          <path d="M8 13H16M8 17H12" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>
        </svg>
      </span>

      <!-- 名称 -->
      <span class="node-name">{{ node.name }}</span>

      <!-- 操作按钮 (悬停显示) -->
      <span class="node-actions">
        <!-- 添加按钮（仅文件夹显示） -->
        <span v-if="isDirectory" class="action-btn add-btn" @click.stop="toggleAddMenu" title="新建">
          ➕
          <!-- 下拉菜单 -->
          <div v-if="showAddMenu" class="add-menu" @click.stop>
            <div class="add-menu-item" @click="emitCreateFile">📄 新建文件</div>
            <div class="add-menu-item" @click="emitCreateFolder">📁 新建文件夹</div>
          </div>
        </span>
        <span class="action-btn" @click.stop="emitRename" title="重命名">✏️</span>
        <span class="action-btn" @click.stop="emitDelete" title="删除">🗑️</span>
      </span>
    </div>

    <!-- 子节点 -->
    <div v-if="isDirectory && isExpanded" class="children">
      <FileTreeNode
        v-for="child in sortedChildren"
        :key="child.path"
        :node="child"
        :depth="depth + 1"
        @select="(n) => emit('select', n)"
        @delete="(p) => emit('delete', p)"
        @rename="(p) => emit('rename', p)"
        @create="(p, t) => emit('create', p, t)"
      />
      <div v-if="!sortedChildren.length" class="empty-folder" :style="{ paddingLeft: `${(depth + 1) * 16 + 8}px` }">
        <span style="opacity: 0.5; font-size: 12px;">空文件夹</span>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted } from 'vue';
import { useProjectStore, type FileNode } from '@/stores/projectStore';

const props = defineProps<{
  node: FileNode;
  depth: number;
}>();

const emit = defineEmits<{
  (e: 'select', node: FileNode): void;
  (e: 'delete', path: string): void;
  (e: 'rename', path: string): void;
  (e: 'create', parentPath: string, type: 'file' | 'directory'): void;
}>();

const projectStore = useProjectStore();

const isExpanded = ref(true);
const showAddMenu = ref(false);

// 点击外部关闭菜单
function handleClickOutside(event: MouseEvent) {
  showAddMenu.value = false;
}

onMounted(() => {
  document.addEventListener('click', handleClickOutside);
});

onUnmounted(() => {
  document.removeEventListener('click', handleClickOutside);
});

// 计算属性
const isDirectory = computed(() => props.node.type === 'directory');
const isActive = computed(() => projectStore.currentFile === props.node.path);

// 排序后的子节点（文件夹在前，文件在后，同类型按名称排序）
const sortedChildren = computed(() => {
  const children = props.node.children || [];
  return [...children].sort((a, b) => {
    // 文件夹优先
    if (a.type !== b.type) {
      return a.type === 'directory' ? -1 : 1;
    }
    // 同类型按名称排序
    return a.name.localeCompare(b.name);
  });
});

const nodeIcon = computed(() => {
  if (isDirectory.value) {
    // 文件夹图标 - 科技感六边形
    return isExpanded.value ? 'folder-open' : 'folder';
  }
  // 根据文件扩展名返回不同图标
  const name = props.node.name.toLowerCase();
  if (name.endsWith('.dsl')) return 'dsl';
  if (name.endsWith('.yaml') || name.endsWith('.yml')) return 'config';
  if (name.endsWith('.json')) return 'json';
  if (name.endsWith('.md')) return 'markdown';
  return 'file';
});

// 切换展开状态
function toggleExpand() {
  if (isDirectory.value) {
    isExpanded.value = !isExpanded.value;
  }
}

// 单击处理
function handleClick() {
  if (isDirectory.value) {
    toggleExpand();
  } else {
    emit('select', props.node);
  }
}

// 双击处理
function handleDoubleClick() {
  if (!isDirectory.value) {
    emit('select', props.node);
  }
}

// 显示右键菜单 (暂时用 emit 代替)
function showContextMenu(event: MouseEvent) {
  // 可以扩展为真正的右键菜单
}

// 触发重命名
function emitRename() {
  emit('rename', props.node.path);
}

// 触发删除
function emitDelete() {
  emit('delete', props.node.path);
}

// 切换添加菜单
function toggleAddMenu() {
  showAddMenu.value = !showAddMenu.value;
}

// 触发创建文件
function emitCreateFile() {
  showAddMenu.value = false;
  emit('create', props.node.path, 'file');
}

// 触发创建文件夹
function emitCreateFolder() {
  showAddMenu.value = false;
  emit('create', props.node.path, 'directory');
}
</script>

<style scoped>
.tree-node {
  user-select: none;
}

.node-row {
  display: flex;
  align-items: center;
  gap: 4px;
  padding: 4px 8px;
  cursor: pointer;
  border-radius: 4px;
  transition: background 0.15s;
}

.node-row:hover {
  background: rgba(255, 255, 255, 0.08);
}

.node-row.active {
  background: rgba(6, 182, 212, 0.2);
}

.expand-icon {
  width: 16px;
  font-size: 10px;
  color: #888;
  text-align: center;
  flex-shrink: 0;
}

.node-icon {
  width: 16px;
  height: 16px;
  flex-shrink: 0;
  display: flex;
  align-items: center;
  justify-content: center;
}

.node-icon svg {
  width: 16px;
  height: 16px;
  transition: all 0.2s ease;
}

/* 文件夹图标 - 青色 */
.node-icon.folder svg,
.node-icon.folder-open svg {
  color: #22d3ee;
  filter: drop-shadow(0 0 3px rgba(34, 211, 238, 0.4));
}

.node-icon.folder-open svg {
  color: #67e8f9;
}

/* DSL 文件 - 品红/紫色渐变感 */
.node-icon.dsl svg {
  color: #c084fc;
  filter: drop-shadow(0 0 4px rgba(192, 132, 252, 0.5));
}

/* 配置文件 - 橙色 */
.node-icon.config svg {
  color: #fb923c;
  filter: drop-shadow(0 0 3px rgba(251, 146, 60, 0.4));
}

/* JSON 文件 - 黄色 */
.node-icon.json svg {
  color: #fbbf24;
  filter: drop-shadow(0 0 3px rgba(251, 191, 36, 0.4));
}

/* Markdown 文件 - 绿色 */
.node-icon.markdown svg {
  color: #4ade80;
  filter: drop-shadow(0 0 3px rgba(74, 222, 128, 0.4));
}

/* 普通文件 - 灰蓝色 */
.node-icon.file svg {
  color: #94a3b8;
}

/* 悬停效果 */
.node-row:hover .node-icon svg {
  filter: drop-shadow(0 0 6px currentColor);
  transform: scale(1.1);
}

.node-name {
  flex: 1;
  font-size: 13px;
  color: #d0d0d0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.node-row.active .node-name {
  color: #fff;
}

.node-actions {
  display: flex;
  gap: 4px;
  opacity: 0;
  transition: opacity 0.15s;
}

.node-row:hover .node-actions {
  opacity: 1;
}

.action-btn {
  font-size: 12px;
  padding: 2px 4px;
  border-radius: 3px;
  cursor: pointer;
  transition: background 0.15s;
}

.action-btn:hover {
  background: rgba(255, 255, 255, 0.15);
}

.add-btn {
  position: relative;
}

.add-menu {
  position: absolute;
  top: 100%;
  right: 0;
  background: rgba(30, 30, 50, 0.98);
  border: 1px solid rgba(255, 255, 255, 0.15);
  border-radius: 6px;
  padding: 4px 0;
  min-width: 120px;
  z-index: 1000;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.3);
}

.add-menu-item {
  padding: 6px 12px;
  font-size: 12px;
  color: #d0d0d0;
  cursor: pointer;
  white-space: nowrap;
  transition: background 0.15s;
}

.add-menu-item:hover {
  background: rgba(6, 182, 212, 0.2);
  color: #fff;
}

.children {
  /* 子节点容器 */
}

.empty-folder {
  padding: 4px 8px;
  color: #666;
}
</style>
