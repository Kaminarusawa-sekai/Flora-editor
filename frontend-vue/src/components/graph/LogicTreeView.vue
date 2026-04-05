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

const containerRef = ref<HTMLDivElement>();
const astStore = useASTStore();
const uiStore = useUIStore();
const projectStore = useProjectStore();

let graph: Graph | null = null;
let isNodeMoving = false; // 防止拖动时触发重绘
let updateTimeout: number | null = null; // 防抖定时器

// 霓虹颜色配置 - 六边形节点
const hexColors = [
  { fill: 'rgba(213, 0, 249, 0.15)', stroke: '#d500f9', glow: 'rgba(213, 0, 249, 0.6)' },      // purple
  { fill: 'rgba(255, 157, 0, 0.15)', stroke: '#ff9d00', glow: 'rgba(255, 157, 0, 0.6)' },      // orange
  { fill: 'rgba(0, 247, 255, 0.15)', stroke: '#00f7ff', glow: 'rgba(0, 247, 255, 0.6)' },      // cyan
  { fill: 'rgba(0, 255, 136, 0.15)', stroke: '#00ff88', glow: 'rgba(0, 255, 136, 0.6)' },      // green
  { fill: 'rgba(0, 102, 255, 0.15)', stroke: '#0066ff', glow: 'rgba(0, 102, 255, 0.6)' },      // blue
];

// 红色特殊节点（用于 SEQ 标记）
const redColor = { fill: 'rgba(255, 42, 109, 0.2)', stroke: '#ff2a6d', glow: 'rgba(255, 42, 109, 0.6)' };

// 共享节点颜色（多父引用）
const sharedNodeColor = { fill: 'rgba(255, 215, 0, 0.2)', stroke: '#ffd700', glow: 'rgba(255, 215, 0, 0.6)' };

// 图标映射
const icons: Record<string, string> = {
  'user': '👤',
  'data': '📊',
  'process': '⚙️',
  'marketing': '📢',
  'segmentation': '🎯',
  'fission': '🔗',
  'default': '◆',
};

function getIcon(className: string): string {
  const lower = className.toLowerCase();
  for (const [key, icon] of Object.entries(icons)) {
    if (lower.includes(key)) return icon;
  }
  return icons['default'];
}

// 计算当前选中节点的 SubAgents 视图
const localViewData = computed(() => {
  const activeNodeId = astStore.activeNodeId;

  // 使用项目级 AST
  const allAgents = projectStore.projectAgents.length > 0
    ? projectStore.projectAgents
    : astStore.agents;
  const allEdges = projectStore.projectEdges.length > 0
    ? projectStore.projectEdges
    : astStore.edges;

  if (!activeNodeId) {
    // 没有选中节点时，显示空或提示
    return { agents: [], edges: [], activeAgent: null };
  }

  const activeAgent = allAgents.find(a => a.id === activeNodeId);
  if (!activeAgent) {
    return { agents: [], edges: [], activeAgent: null };
  }

  // 获取直接子节点（SubAgents）
  const childIds = new Set(
    allEdges.filter(e => e.source === activeNodeId && e.type === 'compose').map(e => e.target)
  );

  // 包含的节点：当前节点 + 直接子节点
  const includedIds = new Set([activeNodeId, ...childIds]);
  const localAgents = allAgents.filter(a => includedIds.has(a.id));

  // 包含的边：当前节点→子节点 的 compose 边 + 子之间的 depend 边
  const localEdges = allEdges.filter(e =>
    (e.source === activeNodeId && childIds.has(e.target) && e.type === 'compose') ||
    (childIds.has(e.source) && childIds.has(e.target) && e.type === 'depend')
  );

  return { agents: localAgents, edges: localEdges, activeAgent };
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
      router: { name: 'er', args: { direction: 'V' } },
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
              stroke: '#d500f9',
              strokeWidth: 2,
              targetMarker: null,
              strokeDasharray: '5 5',
              filter: 'drop-shadow(0 0 4px rgba(213, 0, 249, 0.6))',
            },
          },
          connector: { name: 'smooth' },
          router: { name: 'er', args: { direction: 'V' } },
        });
      },
      validateConnection({ sourcePort, targetPort, sourceMagnet, targetMagnet, sourceCell, targetCell }) {
        // 不允许自连接
        if (sourceCell && targetCell && sourceCell.id === targetCell.id) {
          return false;
        }
        // 使用端口 ID 或 magnet 的父元素类名判断
        if (sourcePort && targetPort) {
          return sourcePort.includes('-bottom') && targetPort.includes('-top');
        }
        // 备用：通过 magnet 的父元素类名判断
        if (sourceMagnet && targetMagnet) {
          const sourceGroup = sourceMagnet.closest('.x6-port')?.classList.contains('x6-port-bottom');
          const targetGroup = targetMagnet.closest('.x6-port')?.classList.contains('x6-port-top');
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
            fill: '#d500f9',
            stroke: '#d500f9',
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

  graph.on('node:click', ({ node }) => {
    astStore.setActiveNode(node.id);
    uiStore.setNodeEditorOpen(true);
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
          const color = hexColors[sourceIndex % hexColors.length];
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

  // 始终使用局部视图 - 显示当前选中节点的 SubAgents
  const local = localViewData.value;
  const agents = local.agents;
  const edges = local.edges;
  const activeNodeId = astStore.activeNodeId;

  // 使用项目级 AST 检测共享节点
  const allAgents = projectStore.projectAgents.length > 0
    ? projectStore.projectAgents
    : astStore.agents;
  const allEdges = projectStore.projectEdges.length > 0
    ? projectStore.projectEdges
    : astStore.edges;

  const containerWidth = containerRef.value.clientWidth || 600;
  const containerHeight = containerRef.value.clientHeight || 300;

  if (agents.length === 0) {
    // 没有选中节点时显示提示
    return;
  }

  // 检测共享节点
  const sharedNodes = getSharedNodes(allAgents, allEdges);

  // 树形布局计算
  const nodeSize = 50;
  const gapX = 90;
  const gapY = 80;

  // 构建树结构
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

  // 找根节点
  const hasParent = new Set(edges.filter(e => e.type === 'compose').map(e => e.target));
  const roots = agents.filter(a => !hasParent.has(a.id));

  // 计算子树宽度（考虑折叠状态）
  const subtreeWidth = new Map<string, number>();
  const visibleNodes = new Set<string>();

  const calculateWidth = (nodeId: string): number => {
    visibleNodes.add(nodeId);
    const isCollapsed = uiStore.collapsedNodes.has(nodeId);
    const children = childrenMap.get(nodeId) || [];

    if (children.length === 0 || isCollapsed) {
      subtreeWidth.set(nodeId, 1);
      return 1;
    }

    const width = children.reduce((sum, childId) => sum + calculateWidth(childId), 0);
    subtreeWidth.set(nodeId, width);
    return width;
  };
  roots.forEach(r => calculateWidth(r.id));

  // 计算位置 - 自上而下树形布局
  const positions = new Map<string, { x: number; y: number }>();
  const positionNode = (nodeId: string, x: number, y: number, availableWidth: number) => {
    positions.set(nodeId, { x, y });

    const isCollapsed = uiStore.collapsedNodes.has(nodeId);
    const children = childrenMap.get(nodeId) || [];
    if (children.length === 0 || isCollapsed) return;

    let currentX = x - (availableWidth * gapX) / 2;
    children.forEach(childId => {
      const childWidth = subtreeWidth.get(childId) || 1;
      const childX = currentX + (childWidth * gapX) / 2;
      positionNode(childId, childX, y + gapY, childWidth);
      currentX += childWidth * gapX;
    });
  };

  // 计算总宽度并居中
  const totalWidth = roots.reduce((sum, r) => sum + (subtreeWidth.get(r.id) || 1), 0);
  let startX = containerWidth / 2 - (totalWidth * gapX) / 2 + gapX / 2;

  roots.forEach(root => {
    const width = subtreeWidth.get(root.id) || 1;
    positionNode(root.id, startX + (width * gapX) / 2 - gapX / 2, 50, width);
    startX += width * gapX;
  });

  // 处理孤立节点
  let orphanX = 50;
  agents.forEach(a => {
    if (!positions.has(a.id)) {
      positions.set(a.id, { x: orphanX, y: containerHeight - 60 });
      visibleNodes.add(a.id);
      orphanX += 70;
    }
  });

  // 创建节点 - 菱形/六边形风格
  agents.forEach((agent, index) => {
    if (!visibleNodes.has(agent.id)) return; // 跳过被折叠隐藏的节点

    const pos = positions.get(agent.id) || { x: 100, y: 100 };
    const isActive = agent.id === activeNodeId;
    const isShared = sharedNodes.has(agent.id);
    const color = isShared ? sharedNodeColor : hexColors[index % hexColors.length];
    const icon = getIcon(agent.class || '');
    const isCollapsed = uiStore.collapsedNodes.has(agent.id);
    const hasChildren = (childrenMap.get(agent.id) || []).length > 0;

    // 使用菱形（旋转的正方形）
    graph!.addNode({
      id: agent.id,
      x: pos.x - nodeSize / 2,
      y: pos.y - nodeSize / 2,
      width: nodeSize,
      height: nodeSize,
      shape: 'rect',
      angle: 45,
      attrs: {
        body: {
          rx: 8,
          ry: 8,
          fill: color.fill,
          stroke: color.stroke,
          strokeWidth: isActive ? 2.5 : 1.5,
          filter: isActive
            ? `drop-shadow(0 0 20px ${color.glow})`
            : `drop-shadow(0 0 10px ${color.glow})`,
        },
        label: {
          text: hasChildren ? (isCollapsed ? '+' : '−') : icon,
          fontSize: hasChildren ? 22 : 18,
          fill: color.stroke,
          textAnchor: 'middle',
          textVerticalAnchor: 'middle',
          transform: 'rotate(-45)',
          fontWeight: hasChildren ? 'bold' : 'normal',
        },
      },
      ports: {
        groups: {
          top: {
            position: { name: 'absolute', args: { x: nodeSize / 2, y: 0 } },
            attrs: {
              circle: {
                r: 5,
                magnet: true,
                stroke: color.stroke,
                strokeWidth: 2,
                fill: 'rgba(8, 10, 20, 0.8)',
                style: { cursor: 'crosshair' },
              },
            },
          },
          bottom: {
            position: { name: 'absolute', args: { x: nodeSize / 2, y: nodeSize } },
            attrs: {
              circle: {
                r: 5,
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
          { id: `${agent.id}-top`, group: 'top' },
          { id: `${agent.id}-bottom`, group: 'bottom' },
        ],
      },
    });
  });

  // 创建边 - 发光直线（只显示可见节点之间的边）
  edges.forEach(edge => {
    if (!visibleNodes.has(edge.source) || !visibleNodes.has(edge.target)) return;

    const sourceAgent = agents.find(a => a.id === edge.source);
    const targetAgent = agents.find(a => a.id === edge.target);
    if (!sourceAgent || !targetAgent) return;

    const sourceIndex = agents.indexOf(sourceAgent);
    const isShared = sharedNodes.has(edge.target);
    const color = isShared ? sharedNodeColor : hexColors[sourceIndex % hexColors.length];

    graph!.addEdge({
      source: { cell: edge.source, port: `${edge.source}-bottom` },
      target: { cell: edge.target, port: `${edge.target}-top` },
      attrs: {
        line: {
          stroke: color.stroke,
          strokeWidth: 2,
          targetMarker: null,
          filter: `drop-shadow(0 0 4px ${color.glow})`,
        },
      },
      connector: { name: 'smooth' },
      router: { name: 'er', args: { direction: 'V' } },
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
    activeNodeId: astStore.activeNodeId,
    collapsedSize: uiStore.collapsedNodes.size,
    // 只监听项目级 AST（LOGIC TREE 显示的是项目级数据）
    projectAgents: projectStore.projectAgents,
    projectEdges: projectStore.projectEdges,
  }),
  () => debouncedUpdateGraph(),
  { deep: true, immediate: true }
);
</script>
