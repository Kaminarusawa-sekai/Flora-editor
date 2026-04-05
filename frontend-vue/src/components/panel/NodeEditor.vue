<template>
  <Teleport to="body">
    <div
      class="fixed inset-0 bg-black/60 flex items-center justify-center z-50"
      @click="handleClose"
    >
      <div
        class="node-editor-modal"
        @click.stop
      >
        <!-- 头部 -->
        <div class="modal-header">
          <span class="traffic-lights">
            <span class="light red"></span>
            <span class="light yellow"></span>
            <span class="light green"></span>
          </span>
          <h3>编辑智能体</h3>
          <div class="header-spacer"></div>
          <button @click="handleClose" class="close-btn">✕</button>
        </div>

        <!-- 内容 -->
        <div v-if="agent" class="modal-content">
          <!-- 基础信息 -->
          <div class="section">
            <h4 class="section-title">
              <span class="dot cyan"></span>
              基础信息
            </h4>
            <div class="form-grid">
              <div class="form-item">
                <label>Class</label>
                <input
                  v-model="formData.class"
                  type="text"
                  class="input-field"
                />
              </div>
              <div class="form-item">
                <label>ID <span class="label-hint">(只读)</span></label>
                <input
                  :value="formData.id"
                  type="text"
                  disabled
                  class="input-field disabled"
                />
              </div>
            </div>
          </div>

          <!-- 能力 -->
          <div class="section">
            <h4 class="section-title">
              <span class="dot green"></span>
              Capability
            </h4>
            <div class="list-items">
              <div
                v-for="(cap, index) in formData.capability"
                :key="index"
                class="list-item"
              >
                <input
                  v-model="formData.capability[index]"
                  type="text"
                  class="input-field flex-1"
                />
                <button @click="removeCapability(index)" class="remove-btn">🗑</button>
              </div>
              <button @click="addCapability" class="add-btn">
                <span>+</span> 添加能力
              </button>
            </div>
          </div>

          <!-- 数据作用域 -->
          <div class="section">
            <h4 class="section-title">
              <span class="dot orange"></span>
              DataScope
            </h4>
            <div class="list-items">
              <div
                v-for="(field, index) in formData.dataScope"
                :key="index"
                class="list-item"
              >
                <input
                  v-model="field.field"
                  type="text"
                  placeholder="字段名"
                  class="input-field flex-1"
                />
                <input
                  v-model="field.type"
                  type="text"
                  placeholder="类型"
                  class="input-field type-input"
                />
                <button @click="removeDataField(index)" class="remove-btn">🗑</button>
              </div>
              <button @click="addDataField" class="add-btn">
                <span>+</span> 添加字段
              </button>
            </div>
          </div>

          <!-- 子智能体配置 -->
          <div class="section">
            <h4 class="section-title">
              <span class="dot purple"></span>
              SubAgents
            </h4>
            <div class="list-items">
              <div
                v-for="(config, index) in formData.subAgentConfigs"
                :key="index"
                class="sub-agent-item"
              >
                <div class="sub-agent-header">
                  <span class="sub-agent-name">{{ config.agentId }}</span>
                  <button @click="removeSubAgent(index)" class="remove-btn small">🗑</button>
                </div>
                <div class="sub-agent-fields">
                  <div class="form-item small">
                    <label>执行顺序</label>
                    <input
                      v-model.number="config.sequence"
                      type="number"
                      min="0"
                      class="input-field"
                    />
                  </div>
                  <div class="form-item small">
                    <label>依赖</label>
                    <input
                      :value="config.dependsOn.join(', ')"
                      @input="updateDependsOn(index, ($event.target as HTMLInputElement).value)"
                      type="text"
                      placeholder="逗号分隔"
                      class="input-field"
                    />
                  </div>
                </div>
              </div>
              <div v-if="formData.subAgentConfigs.length === 0" class="empty-hint">
                暂无子智能体
              </div>
            </div>
          </div>
        </div>

        <!-- 底部 -->
        <div class="modal-footer">
          <button @click="handleDelete" class="btn btn-danger">
            <span>🗑</span> 删除
          </button>
          <div class="footer-spacer"></div>
          <button @click="handleClose" class="btn btn-secondary">取消</button>
          <button @click="handleSave" class="btn btn-primary">保存</button>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup lang="ts">
import { ref, computed, watch } from 'vue';
import { useASTStore } from '@/stores/astStore';
import { useUIStore } from '@/stores/uiStore';
import type { AgentNode, DataField, SubAgentConfig } from '@/types/agent';

const astStore = useASTStore();
const uiStore = useUIStore();

const agent = computed(() => astStore.activeAgent);

const formData = ref<{
  id: string;
  class: string;
  capability: string[];
  dataScope: DataField[];
  subAgentConfigs: SubAgentConfig[];
}>({
  id: '',
  class: '',
  capability: [],
  dataScope: [],
  subAgentConfigs: [],
});

watch(
  agent,
  (newAgent) => {
    if (newAgent) {
      formData.value = {
        id: newAgent.id,
        class: newAgent.class,
        capability: [...newAgent.capability],
        dataScope: newAgent.dataScope.map(d => ({ ...d })),
        subAgentConfigs: newAgent.subAgentConfigs.map(c => ({
          agentId: c.agentId,
          sequence: c.sequence,
          dependsOn: [...c.dependsOn],
        })),
      };
    }
  },
  { immediate: true }
);

function addCapability() {
  formData.value.capability.push('');
}

function removeCapability(index: number) {
  formData.value.capability.splice(index, 1);
}

function addDataField() {
  formData.value.dataScope.push({ field: '', type: 'String' });
}

function removeDataField(index: number) {
  formData.value.dataScope.splice(index, 1);
}

function removeSubAgent(index: number) {
  formData.value.subAgentConfigs.splice(index, 1);
}

function updateDependsOn(index: number, value: string) {
  formData.value.subAgentConfigs[index].dependsOn = value
    .split(',')
    .map(s => s.trim())
    .filter(s => s);
}

function handleSave() {
  if (!agent.value) return;

  astStore.updateAgent(agent.value.id, {
    class: formData.value.class,
    capability: formData.value.capability.filter(c => c.trim()),
    dataScope: formData.value.dataScope.filter(d => d.field.trim()),
    subAgentConfigs: formData.value.subAgentConfigs,
  });

  handleClose();
}

function handleDelete() {
  if (!agent.value) return;
  if (confirm(`确定要删除智能体 "${agent.value.class}" 吗？`)) {
    astStore.removeAgent(agent.value.id);
    handleClose();
  }
}

function handleClose() {
  uiStore.setNodeEditorOpen(false);
  astStore.setActiveNode(null);
}
</script>

<style scoped>
.node-editor-modal {
  background: var(--glass-bg);
  backdrop-filter: blur(25px) saturate(120%);
  border-radius: 16px;
  border: 1px solid var(--glass-border);
  box-shadow:
    0 25px 50px rgba(0, 0, 0, 0.5),
    0 0 40px rgba(0, 247, 255, 0.1),
    inset 0 1px 1px var(--glass-highlight);
  width: 480px;
  max-height: 85vh;
  overflow: hidden;
  display: flex;
  flex-direction: column;
}

.modal-header {
  padding: 12px 16px;
  display: flex;
  align-items: center;
  gap: 12px;
  border-bottom: 1px solid var(--glass-border);
  background: rgba(0, 0, 0, 0.2);
}

.modal-header h3 {
  font-size: 13px;
  font-weight: 600;
  color: var(--text-white);
  letter-spacing: 0.5px;
}

.header-spacer {
  flex: 1;
}

.close-btn {
  background: none;
  border: none;
  color: var(--text-dim);
  cursor: pointer;
  font-size: 14px;
  padding: 4px 8px;
  transition: color 0.2s;
}

.close-btn:hover {
  color: var(--text-white);
}

.modal-content {
  flex: 1;
  overflow-y: auto;
  padding: 16px;
}

.section {
  margin-bottom: 20px;
}

.section-title {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 12px;
  font-weight: 600;
  color: var(--text-dim);
  margin-bottom: 12px;
  text-transform: uppercase;
  letter-spacing: 1px;
}

.dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
}

.dot.cyan { background: var(--neon-cyan); box-shadow: 0 0 6px var(--neon-cyan); }
.dot.green { background: var(--neon-green); box-shadow: 0 0 6px var(--neon-green); }
.dot.orange { background: var(--neon-orange); box-shadow: 0 0 6px var(--neon-orange); }
.dot.purple { background: var(--neon-purple); box-shadow: 0 0 6px var(--neon-purple); }

.form-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}

.form-item {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.form-item.small {
  flex: 1;
}

.form-item label {
  font-size: 11px;
  color: var(--text-dim);
  text-transform: uppercase;
  letter-spacing: 0.5px;
}

.label-hint {
  opacity: 0.6;
  font-size: 10px;
}

.input-field {
  background: rgba(0, 0, 0, 0.3);
  border: 1px solid var(--glass-border);
  border-radius: 6px;
  padding: 8px 12px;
  color: var(--text-white);
  font-size: 13px;
  transition: all 0.2s;
}

.input-field:focus {
  outline: none;
  border-color: var(--neon-cyan);
  box-shadow: 0 0 0 2px rgba(0, 247, 255, 0.1);
}

.input-field.disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.input-field.type-input {
  width: 100px;
}

.list-items {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.list-item {
  display: flex;
  align-items: center;
  gap: 8px;
}

.remove-btn {
  background: none;
  border: none;
  color: var(--text-dim);
  cursor: pointer;
  padding: 6px;
  font-size: 14px;
  transition: all 0.2s;
  border-radius: 4px;
}

.remove-btn:hover {
  color: var(--neon-red);
  background: rgba(255, 42, 109, 0.1);
}

.remove-btn.small {
  padding: 4px;
  font-size: 12px;
}

.add-btn {
  display: flex;
  align-items: center;
  gap: 6px;
  background: none;
  border: 1px dashed var(--glass-border);
  border-radius: 6px;
  padding: 8px 12px;
  color: var(--neon-cyan);
  font-size: 12px;
  cursor: pointer;
  transition: all 0.2s;
}

.add-btn:hover {
  border-color: var(--neon-cyan);
  background: rgba(0, 247, 255, 0.05);
}

.add-btn span {
  font-size: 14px;
}

.sub-agent-item {
  background: rgba(0, 0, 0, 0.2);
  border-radius: 8px;
  padding: 12px;
}

.sub-agent-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 10px;
}

.sub-agent-name {
  font-size: 13px;
  font-weight: 500;
  color: var(--text-white);
}

.sub-agent-fields {
  display: flex;
  gap: 12px;
}

.empty-hint {
  text-align: center;
  color: var(--text-dim);
  font-size: 12px;
  padding: 16px;
  opacity: 0.6;
}

.modal-footer {
  padding: 12px 16px;
  display: flex;
  align-items: center;
  gap: 8px;
  border-top: 1px solid var(--glass-border);
  background: rgba(0, 0, 0, 0.2);
}

.footer-spacer {
  flex: 1;
}

.btn {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 8px 16px;
  border-radius: 6px;
  font-size: 12px;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.2s;
  border: none;
}

.btn-primary {
  background: linear-gradient(135deg, var(--neon-cyan) 0%, var(--neon-blue) 100%);
  color: var(--bg-dark);
}

.btn-primary:hover {
  box-shadow: 0 0 20px var(--neon-cyan-glow);
}

.btn-secondary {
  background: transparent;
  border: 1px solid var(--glass-border);
  color: var(--text-dim);
}

.btn-secondary:hover {
  color: var(--text-white);
  border-color: var(--text-dim);
}

.btn-danger {
  background: transparent;
  border: 1px solid var(--neon-red);
  color: var(--neon-red);
}

.btn-danger:hover {
  background: rgba(255, 42, 109, 0.1);
  box-shadow: 0 0 15px var(--neon-red-glow);
}
</style>
