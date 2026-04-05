import { defineStore } from 'pinia';

type ViewMode = 'text' | 'global' | 'local';
type GraphViewMode = 'global' | 'local';
type ConflictResolution = 'keep_editor' | 'apply_graph' | 'cancel';

interface ConflictDialogState {
  isOpen: boolean;
  pendingGraphCode: string | null;
  onResolve: ((resolution: ConflictResolution) => void) | null;
}

interface UIState {
  viewMode: ViewMode;
  dataFlowViewMode: GraphViewMode;
  logicTreeViewMode: GraphViewMode;
  splitRatio: number;
  isGraphCollapsed: boolean;
  isEditorCollapsed: boolean;
  isImportWizardOpen: boolean;
  isNodeEditorOpen: boolean;
  isConnected: boolean;
  neo4jConnected: boolean;
  collapsedNodes: Set<string>;
  // 编辑器状态
  isDirty: boolean;
  savedContent: string;
  // 冲突对话框
  conflictDialog: ConflictDialogState;
}

export const useUIStore = defineStore('ui', {
  state: (): UIState => ({
    viewMode: 'local',
    dataFlowViewMode: 'global',
    logicTreeViewMode: 'global',
    splitRatio: 0.4,
    isGraphCollapsed: false,
    isEditorCollapsed: false,
    isImportWizardOpen: false,
    isNodeEditorOpen: false,
    isConnected: false,
    neo4jConnected: false,
    collapsedNodes: new Set<string>(),
    isDirty: false,
    savedContent: '',
    conflictDialog: {
      isOpen: false,
      pendingGraphCode: null,
      onResolve: null,
    },
  }),

  actions: {
    setViewMode(mode: ViewMode) {
      this.viewMode = mode;
    },

    setDataFlowViewMode(mode: GraphViewMode) {
      this.dataFlowViewMode = mode;
    },

    setLogicTreeViewMode(mode: GraphViewMode) {
      this.logicTreeViewMode = mode;
    },

    setSplitRatio(ratio: number) {
      this.splitRatio = ratio;
    },

    toggleGraphCollapsed() {
      this.isGraphCollapsed = !this.isGraphCollapsed;
    },

    toggleEditorCollapsed() {
      this.isEditorCollapsed = !this.isEditorCollapsed;
    },

    setImportWizardOpen(open: boolean) {
      this.isImportWizardOpen = open;
    },

    setNodeEditorOpen(open: boolean) {
      this.isNodeEditorOpen = open;
    },

    setConnected(connected: boolean) {
      this.isConnected = connected;
    },

    setNeo4jConnected(connected: boolean) {
      this.neo4jConnected = connected;
    },

    toggleNodeCollapsed(nodeId: string) {
      if (this.collapsedNodes.has(nodeId)) {
        this.collapsedNodes.delete(nodeId);
      } else {
        this.collapsedNodes.add(nodeId);
      }
    },

    isNodeCollapsed(nodeId: string): boolean {
      return this.collapsedNodes.has(nodeId);
    },

    // 编辑器状态
    setDirty(dirty: boolean) {
      this.isDirty = dirty;
    },

    setSavedContent(content: string) {
      this.savedContent = content;
    },

    markAsSaved(content: string) {
      this.isDirty = false;
      this.savedContent = content;
    },

    // 冲突对话框
    showConflictDialog(pendingCode: string, onResolve: (resolution: ConflictResolution) => void) {
      this.conflictDialog = {
        isOpen: true,
        pendingGraphCode: pendingCode,
        onResolve,
      };
    },

    hideConflictDialog() {
      this.conflictDialog = {
        isOpen: false,
        pendingGraphCode: null,
        onResolve: null,
      };
    },
  },
});
