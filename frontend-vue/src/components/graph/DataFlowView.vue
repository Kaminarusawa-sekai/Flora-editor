<template>
  <div ref="containerRef" class="w-full h-full" />
</template>

<script setup lang="ts">
import { ref, onMounted, onUnmounted, watch, computed } from 'vue';
import { Graph } from '@antv/x6';
import { useASTStore } from '@/stores/astStore';
import { useUIStore } from '@/stores/uiStore';
import { useProjectStore } from '@/stores/projectStore';
import type { AgentNode, AgentEdge } from '@/types/agent';
import * as api from '@/services/api';

const containerRef = ref<HTMLDivElement>();
const astStore = useASTStore();
const uiStore = useUIStore();
const projectStore = useProjectStore();

let graph: Graph | null = null;
let isNodeMoving = false; // 防止拖动时触发重绘
let updateTimeout: number | null = null; // 防抖定时器

// 霓虹颜色配置 - 胶囊节点
const neonColors = [
  { fill: 'rgba(0, 247, 255, 0.1)', stroke: '#00f7ff', glow: 'rgba(0, 247, 255, 0.6)' },      // cyan
  { fill: 'rgba(255, 157, 0, 0.1)', stroke: '#ff9d00', glow: 'rgba(255, 157, 0, 0.6)' },      // orange
  { fill: 'rgba(213, 0, 249, 0.1)', stroke: '#d500f9', glow: 'rgba(213, 0, 249, 0.6)' },      // purple
  { fill: 'rgba(0, 255, 136, 0.1)', stroke: '#00ff88', glow: 'rgba(0, 255, 136, 0.6)' },      // green
  { fill: 'rgba(255, 42, 109, 0.1)', stroke: '#ff2a6d', glow: 'rgba(255, 42, 109, 0.6)' },    // red
  { fill: 'rgba(0, 102, 255, 0.1)', stroke: '#0066ff', glow: 'rgba(0, 102, 255, 0.6)' },      // blue
];

// 共享节点颜色（多父引用）
const sharedNodeColor = { fill: 'rgba(255, 215, 0, 0.15)', stroke: '#ffd700', glow: 'rgba(255, 215, 0, 0.6)' };

// 计算局部视图的节点和边
const localViewData = computed(() => {
  const { agents, edges, activeNodeId } = astStore;
  if (!activeNodeId) return { agents: [], edges: [] };

  const activeAgent = agents.find(a => a.id === activeNodeId);
  if (!activeAgent) return { agents: [], edges: [] };

  // 获取直接子节点
  const childIds = new Set(
    edges.filter(e => e.source === activeNodeId && e.type === 'compose').map(e => e.target)
  );

  // 获取直接父节点
  const parentIds = new Set(
    edges.filter(e => e.target === activeNodeId && e.type === 'compose').map(e => e.source)
  );

  // 包含的节点：当前节点 + 直接子节点 + 直接父节点
  const includedIds = new Set([activeNodeId, ...childIds, ...parentIds]);
  const localAgents = agents.filter(a => includedIds.has(a.id));

  // 包含的边：父→子 的 compose 边 + 子之间的 depend 边
  const localEdges = edges.filter(e =>
    (includedIds.has(e.source) && includedIds.has(e.target) && e.type === 'compose') ||
    (childIds.has(e.source) && childIds.has(e.target) && e.type === 'depend')
  );

  return { agents: localAgents, edges: localEdges };
});

// 检测共享节点（被多个父节点引用）
function getSharedNodes(agents: AgentNode[], edges: AgentEdge[]): Set<string> {
  const parentCount = new Map<string, number>();
  edges.forEach(e => {
    if (e.type === 'compose') {
      parentCount.set(e.target, (parentCount.get(e.target) || 0) + 1);
    }
  });
  return new Set([...parentCount.entries()].filter(([_, count]) => count > 1).map(([id]) => id));
}

function initGraph() {
  if (!containerRef.value) return;

  graph = new Graph({
    container: containerRef.value,
    autoResize: true,
    background: { color: 'transparent' },
    grid: false,
    panning: { enabled: true },
    mousewheel: { enabled: true, zoomAtMousePosition: true, minScale: 0.5, maxScale: 2 },
    interacting: { nodeMovable: true },
    // 启用连线功能
    connecting: {
      router: 'normal',
      connector: 'smooth',
      anchor: 'center',
      connectionPoint: 'anchor',
      allowBlank: false,
      allowLoop: false,
      allowNode: false,
      allowEdge: false,
      allowPort: true,
      highlight: true,
      snap: {
        radius: 30,
      },
      createEdge() {
        return graph!.createEdge({
          attrs: {
            line: {
              stroke: '#00f7ff',
              strokeWidth: 2,
              targetMarker: null,
              strokeDasharray: '5 5',
              filter: 'drop-shadow(0 0 4px rgba(0, 247, 255, 0.6))',
            },
          },
          connector: { name: 'smooth' },
        });
      },
      validateConnection({ sourcePort, targetPort, sourceMagnet, targetMagnet, sourceCell, targetCell }) {
        // 不允许自连接
        if (sourceCell && targetCell && sourceCell.id === targetCell.id) {
          return false;
        }
        // 使用端口 ID 或 magnet 的父元素类名判断
        if (sourcePort && targetPort) {
          return sourcePort.includes('-right') && targetPort.includes('-left');
        }
        // 备用：通过 magnet 的父元素类名判断
        if (sourceMagnet && targetMagnet) {
          const sourceGroup = sourceMagnet.closest('.x6-port')?.classList.contains('x6-port-right');
          const targetGroup = targetMagnet.closest('.x6-port')?.classList.contains('x6-port-left');
          return sourceGroup && targetGroup;
        }
        return false;
      },
    },
    highlighting: {
      magnetAvailable: {
        name: 'stroke',
        args: {
          attrs: {
            fill: '#00f7ff',
            stroke: '#00f7ff',
            strokeWidth: 4,
          },
        },
      },
      magnetAdsorbed: {
        name: 'stroke',
        args: {
          attrs: {
            fill: '#00ff88',
            stroke: '#00ff88',
            strokeWidth: 4,
          },
        },
      },
    },
  });

  graph.on('node:click', async ({ node }) => {
    astStore.setActiveNode(node.id);
    uiStore.setNodeEditorOpen(true);

    // 查找节点所属的文件并打开（仅当不是当前文件时）
    const sourceFile = projectStore.getAgentSourceFile(node.id);
    if (sourceFile && projectStore.currentProject && sourceFile !== projectStore.currentFile) {
      try {
        const { content } = await api.readFile(projectStore.currentProject, sourceFile);
        projectStore.openFile(sourceFile, content);
      } catch (error) {
        console.error('打开文件失败:', error);
      }
    }
  });

  graph.on('node:dblclick', ({ node }) => {
    uiStore.toggleNodeCollapsed(node.id);
    updateGraph();
  });

  // 节点拖动结束事件 - 将节点置于顶层，解决点击穿透问题
  graph.on('node:moved', ({ node }) => {
    node.toFront();
    isNodeMoving = false;
  });

  // 节点拖动开始事件 - 防止重绘
  graph.on('node:move', () => {
    isNodeMoving = true;
  });

  graph.on('blank:click', () => {
    astStore.setActiveNode(null);
    uiStore.setNodeEditorOpen(false);
  });

  // 监听连线完成事件
  graph.on('edge:connected', ({ edge, isNew }) => {
    if (isNew) {
      const sourceCell = edge.getSourceCell();
      const targetCell = edge.getTargetCell();

      if (sourceCell && targetCell) {
        const sourceId = sourceCell.id;
        const targetId = targetCell.id;

        // 检查是否已存在相同的关系
        const existingEdge = astStore.edges.find(
          e => e.source === sourceId && e.target === targetId && e.type === 'compose'
        );

        if (!existingEdge) {
          // 计算新的序号（当前最大序号 + 1）
          const existingConfigs = astStore.getSubAgentConfigs(sourceId);
          const maxSeq = existingConfigs.reduce((max, c) => Math.max(max, c.sequence), 0);

          // 添加子智能体关系
          astStore.addSubAgent(sourceId, {
            agentId: targetId,
            sequence: maxSeq + 1,
            dependsOn: [],
          });

          // 更新边的样式为实线
          edge.attr('line/strokeDasharray', 'none');

          // 获取源节点的颜色
          const sourceIndex = astStore.agents.findIndex(a => a.id === sourceId);
          const color = neonColors[sourceIndex % neonColors.length];
          edge.attr('line/stroke', color.stroke);
          edge.attr('line/filter', `drop-shadow(0 0 4px ${color.glow})`);
        } else {
          // 如果已存在，移除这条边
          graph!.removeEdge(edge);
        }
      }
    }
  });
}

function updateGraph() {
  if (!graph || !containerRef.value) return;

  // 如果正在拖动节点，跳过重绘
  if (isNodeMoving) return;

  // 彻底清除所有节点和边
  graph.clearCells();

  // 额外确保 DOM 同步（解决 X6 可能的缓存问题）
  const svgContent = containerRef.value.querySelector('.x6-graph-svg-viewport');
  if (svgContent) {
    const oldNodes = svgContent.querySelectorAll('.x6-cell');
    oldNodes.forEach(node => node.remove());
  }

  // 使用项目级 AST（显示所有 DSL 文件的节点）
  const allAgents = projectStore.projectAgents.length > 0
    ? projectStore.projectAgents
    : astStore.agents;
  const allEdges = projectStore.projectEdges.length > 0
    ? projectStore.projectEdges
    : astStore.edges;
  const activeNodeId = astStore.activeNodeId;

  let agents: AgentNode[] = allAgents;
  let edges: AgentEdge[] = allEdges;

  const containerWidth = containerRef.value.clientWidth || 600;
  const containerHeight = containerRef.value.clientHeight || 300;

  if (agents.length === 0) return;

  // 检测共享节点
  const sharedNodes = getSharedNodes(allAgents, allEdges);

  // 计算节点位置 - 水平流式布局
  const nodeWidth = 90;
  const nodeHeight = 36;
  const gapX = 100;
  const gapY = 70;

  // 简单的层级布局
  const levels: string[][] = [];
  const nodeLevel = new Map<string, number>();
  const childrenMap = new Map<string, string[]>();

  agents.forEach(a => childrenMap.set(a.id, []));
  edges.forEach(e => {
    if (e.type === 'compose') {
      const children = childrenMap.get(e.source) || [];
      if (!children.includes(e.target)) {
        children.push(e.target);
        childrenMap.set(e.source, children);
      }
    }
  });

  // 找根节点（没有父节点的节点）
  const hasParent = new Set(edges.filter(e => e.type === 'compose').map(e => e.target));
  let roots = agents.filter(a => !hasParent.has(a.id));

  // 如果没有根节点（存在循环依赖），选择第一个节点作为起点
  if (roots.length === 0 && agents.length > 0) {
    roots = [agents[0]];
  }

  // BFS 分层
  const queue = roots.map(r => ({ id: r.id, level: 0 }));
  const visited = new Set<string>();

  while (queue.length > 0) {
    const item = queue.shift()!;
    if (visited.has(item.id)) continue;
    visited.add(item.id);

    if (!levels[item.level]) levels[item.level] = [];
    levels[item.level].push(item.id);
    nodeLevel.set(item.id, item.level);

    // 检查节点是否折叠
    if (!uiStore.collapsedNodes.has(item.id)) {
      const children = childrenMap.get(item.id) || [];
      children.forEach(childId => {
        if (!visited.has(childId)) {
          queue.push({ id: childId, level: item.level + 1 });
        }
      });
    }
  }

  // 处理孤立节点
  agents.forEach(a => {
    if (!visited.has(a.id)) {
      if (!levels[0]) levels[0] = [];
      levels[0].push(a.id);
      nodeLevel.set(a.id, 0);
    }
  });

  // 计算位置
  const positions = new Map<string, { x: number; y: number }>();
  const startX = 80;
  const startY = containerHeight / 2;

  levels.forEach((levelNodes, levelIndex) => {
    const totalHeight = (levelNodes.length - 1) * gapY;
    const levelStartY = startY - totalHeight / 2;

    levelNodes.forEach((nodeId, nodeIndex) => {
      positions.set(nodeId, {
        x: startX + levelIndex * (nodeWidth + gapX),
        y: levelStartY + nodeIndex * gapY,
      });
    });
  });

  // 创建节点 - 胶囊形状
  agents.forEach((agent, index) => {
    if (!visited.has(agent.id)) return; // 跳过被折叠隐藏的节点

    const pos = positions.get(agent.id) || { x: 100, y: 100 };
    const isShared = sharedNodes.has(agent.id);
    const color = isShared ? sharedNodeColor : neonColors[index % neonColors.length];
    const isActive = agent.id === activeNodeId;
    const isCollapsed = uiStore.collapsedNodes.has(agent.id);
    const hasChildren = (childrenMap.get(agent.id) || []).length > 0;

    graph!.addNode({
      id: agent.id,
      x: pos.x - nodeWidth / 2,
      y: pos.y - nodeHeight / 2,
      width: nodeWidth,
      height: nodeHeight,
      shape: 'rect',
      attrs: {
        body: {
          rx: 18,
          ry: 18,
          fill: color.fill,
          stroke: color.stroke,
          strokeWidth: isActive ? 2.5 : 1.5,
          filter: isActive
            ? `drop-shadow(0 0 15px ${color.glow})`
            : `drop-shadow(0 0 8px ${color.glow})`,
        },
        label: {
          text: '',
        },
      },
      markup: [
        { tagName: 'rect', selector: 'body' },
        { tagName: 'circle', selector: 'icon' },
        { tagName: 'text', selector: 'collapseIcon' },
      ],
      ports: {
        groups: {
          left: {
            position: 'left',
            attrs: {
              circle: {
                r: 6,
                magnet: true,
                stroke: color.stroke,
                strokeWidth: 2,
                fill: 'rgba(8, 10, 20, 0.8)',
                style: { cursor: 'crosshair' },
              },
            },
          },
          right: {
            position: 'right',
            attrs: {
              circle: {
                r: 6,
                magnet: true,
                stroke: color.stroke,
                strokeWidth: 2,
                fill: 'rgba(8, 10, 20, 0.8)',
                style: { cursor: 'crosshair' },
              },
            },
          },
        },
        items: [
          { id: `${agent.id}-left`, group: 'left' },
          { id: `${agent.id}-right`, group: 'right' },
        ],
      },
    });

    // 添加中心发光圆点
    const node = graph!.getCellById(agent.id);
    if (node) {
      node.attr('icon', {
        r: 6,
        cx: nodeWidth / 2,
        cy: nodeHeight / 2,
        fill: color.stroke,
        filter: `drop-shadow(0 0 6px ${color.stroke})`,
      });

      // 如果有子节点，显示折叠/展开图标
      if (hasChildren) {
        node.attr('collapseIcon', {
          text: isCollapsed ? '+' : '−',
          x: nodeWidth - 10,
          y: 12,
          fontSize: 14,
          fontWeight: 'bold',
          fill: color.stroke,
          cursor: 'pointer',
        });
      }
    }
  });

  // 创建边 - 发光曲线（只显示可见节点之间的边）
  edges.forEach(edge => {
    if (!visited.has(edge.source) || !visited.has(edge.target)) return;

    const sourceAgent = agents.find(a => a.id === edge.source);
    const targetAgent = agents.find(a => a.id === edge.target);
    if (!sourceAgent || !targetAgent) return;

    const sourceIndex = agents.indexOf(sourceAgent);
    const isShared = sharedNodes.has(edge.target);
    const color = isShared ? sharedNodeColor : neonColors[sourceIndex % neonColors.length];

    graph!.addEdge({
      source: { cell: edge.source, port: `${edge.source}-right` },
      target: { cell: edge.target, port: `${edge.target}-left` },
      attrs: {
        line: {
          stroke: color.stroke,
          strokeWidth: 2,
          targetMarker: null,
          strokeDasharray: edge.type === 'depend' ? '5 5' : 'none',
          filter: `drop-shadow(0 0 4px ${color.glow})`,
        },
      },
      connector: { name: 'smooth' },
    });
  });

  // 居中
  setTimeout(() => {
    graph?.centerContent();
  }, 50);
}

// 调整图形大小以适应容器
function resizeGraph() {
  if (!graph || !containerRef.value) return;
  const width = containerRef.value.clientWidth;
  const height = containerRef.value.clientHeight;
  if (width > 0 && height > 0) {
    graph.resize(width, height);
    graph.centerContent();
  }
}

let resizeObserver: ResizeObserver | null = null;

onMounted(() => {
  initGraph();
  // 不在这里调用 updateGraph，由 watch 的 immediate: true 触发

  // 监听容器大小变化
  if (containerRef.value) {
    resizeObserver = new ResizeObserver(() => {
      resizeGraph();
    });
    resizeObserver.observe(containerRef.value);
  }
});

onUnmounted(() => {
  if (updateTimeout) {
    clearTimeout(updateTimeout);
  }
  resizeObserver?.disconnect();
  graph?.dispose();
});

// 防抖更新函数
function debouncedUpdateGraph() {
  if (updateTimeout) {
    clearTimeout(updateTimeout);
  }
  updateTimeout = window.setTimeout(() => {
    updateGraph();
  }, 50);
}

watch(
  () => ({
    collapsedSize: uiStore.collapsedNodes.size,
    // 只监听项目级 AST（DATA FLOW 显示的是项目级数据）
    projectAgents: projectStore.projectAgents,
    projectEdges: projectStore.projectEdges,
  }),
  () => debouncedUpdateGraph(),
  { deep: true, immediate: true }
);
</script>
