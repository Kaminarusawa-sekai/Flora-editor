<template>
  <Teleport to="body">
    <div
      class="fixed inset-0 bg-black/60 flex items-center justify-center z-50"
      @click="handleClose"
    >
      <div
        class="import-wizard-modal"
        @click.stop
      >
        <!-- 头部 -->
        <div class="modal-header">
          <span class="traffic-lights">
            <span class="light red"></span>
            <span class="light yellow"></span>
            <span class="light green"></span>
          </span>
          <h3>AI 导入向导</h3>
          <div class="header-spacer"></div>
          <button @click="handleClose" class="close-btn">✕</button>
        </div>

        <!-- 步骤指示器 -->
        <div class="steps-bar">
          <div
            v-for="(stepName, index) in steps"
            :key="index"
            class="step-item"
          >
            <div
              :class="[
                'step-number',
                step > index ? 'completed' : '',
                step === index ? 'active' : ''
              ]"
            >
              {{ step > index ? '✓' : index + 1 }}
            </div>
            <span :class="['step-label', step >= index ? 'active' : '']">
              {{ stepName }}
            </span>
            <div v-if="index < steps.length - 1" class="step-line"></div>
          </div>
        </div>

        <!-- 内容 -->
        <div class="modal-content">
          <!-- 步骤 1: 选择来源 -->
          <div v-if="step === 0" class="step-content">
            <p class="step-hint">选择要导入的数据来源类型：</p>
            <div class="source-grid">
              <button
                v-for="source in sources"
                :key="source.id"
                @click="selectedSource = source.id"
                :class="['source-card', selectedSource === source.id ? 'selected' : '']"
              >
                <div class="source-icon">{{ source.icon }}</div>
                <div class="source-name">{{ source.name }}</div>
                <div class="source-desc">{{ source.desc }}</div>
              </button>
            </div>
          </div>

          <!-- 步骤 2: 上传文件 -->
          <div v-else-if="step === 1" class="step-content">
            <p class="step-hint">上传相关文件进行分析：</p>
            <div
              class="upload-zone"
              @click="triggerFileInput"
              @dragover.prevent
              @drop.prevent="handleDrop"
            >
              <div class="upload-icon">📤</div>
              <p class="upload-text">点击或拖拽文件到此处</p>
              <p class="upload-hint">支持 .xlsx, .csv, .json, .yaml, .sql, .txt 等格式</p>
            </div>
            <input
              ref="fileInput"
              type="file"
              multiple
              accept=".xlsx,.xls,.csv,.json,.yaml,.yml,.sql,.txt"
              class="hidden"
              @change="handleFileSelect"
            />
            <div v-if="files.length > 0" class="file-list">
              <div
                v-for="(file, index) in files"
                :key="index"
                class="file-item"
              >
                <span class="file-icon">📄</span>
                <span class="file-name">{{ file.name }}</span>
                <button @click="removeFile(index)" class="file-remove">✕</button>
              </div>
            </div>
          </div>

          <!-- 步骤 3: 预览结果 -->
          <div v-else-if="step === 2" class="step-content">
            <div v-if="isAnalyzing" class="loading-state">
              <div class="loading-spinner"></div>
              <p>AI 正在分析文件...</p>
            </div>
            <div v-else-if="analysisResult">
              <p class="step-hint">
                分析完成，发现 {{ analysisResult.entities?.length || 0 }} 个实体，
                建议创建 {{ analysisResult.suggested_agents?.length || 0 }} 个智能体：
              </p>
              <div class="agent-list">
                <div
                  v-for="(agent, index) in analysisResult.suggested_agents"
                  :key="index"
                  class="agent-item"
                >
                  <div class="agent-header">
                    <span class="agent-name">{{ agent.name }}</span>
                    <span class="agent-count">{{ agent.capability?.length || 0 }} 个能力</span>
                  </div>
                  <div class="agent-caps">
                    {{ agent.capability?.slice(0, 2).join(', ') }}
                  </div>
                </div>
              </div>
            </div>
            <div v-else class="empty-state">
              <p>分析失败，请重试</p>
            </div>
          </div>

          <!-- 步骤 4: 完成 -->
          <div v-else-if="step === 3" class="step-content">
            <div v-if="isGenerating" class="loading-state">
              <div class="loading-spinner"></div>
              <p>正在生成智能体定义...</p>
            </div>
            <div v-else class="success-state">
              <div class="success-icon">✓</div>
              <p class="success-title">导入完成！</p>
              <p class="success-desc">已成功生成 {{ generatedCount }} 个智能体定义</p>
            </div>
          </div>
        </div>

        <!-- 底部 -->
        <div class="modal-footer">
          <button
            v-if="step > 0 && step < 3"
            @click="step--"
            class="btn btn-secondary"
          >
            上一步
          </button>
          <div v-else class="footer-spacer"></div>
          <div class="footer-right">
            <button @click="handleClose" class="btn btn-secondary">
              {{ step === 3 ? '关闭' : '取消' }}
            </button>
            <button
              v-if="step < 3"
              @click="handleNext"
              :disabled="!canProceed"
              :class="['btn', canProceed ? 'btn-primary' : 'btn-disabled']"
            >
              {{ step === 2 ? '生成' : '下一步' }}
            </button>
          </div>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue';
import { useUIStore } from '@/stores/uiStore';
import { useASTStore } from '@/stores/astStore';
import { analyzeFiles, generateAgents } from '@/services/api';

const uiStore = useUIStore();
const astStore = useASTStore();

const steps = ['选择来源', '上传文件', '预览结果', '完成'];
const step = ref(0);

const sources = [
  { id: 'org', name: '组织架构', desc: '导入组织结构', icon: '🏢' },
  { id: 'api', name: 'API 接口', desc: '导入 API 定义', icon: '🔌' },
  { id: 'db', name: '数据库', desc: '导入数据模型', icon: '🗄️' },
];

const selectedSource = ref('org');
const files = ref<File[]>([]);
const fileInput = ref<HTMLInputElement>();
const isAnalyzing = ref(false);
const isGenerating = ref(false);
const analysisResult = ref<any>(null);
const generatedCount = ref(0);

const canProceed = computed(() => {
  if (step.value === 0) return !!selectedSource.value;
  if (step.value === 1) return files.value.length > 0;
  if (step.value === 2) return analysisResult.value?.suggested_agents?.length > 0;
  return false;
});

function triggerFileInput() {
  fileInput.value?.click();
}

function handleFileSelect(event: Event) {
  const input = event.target as HTMLInputElement;
  if (input.files) {
    files.value = [...files.value, ...Array.from(input.files)];
  }
}

function handleDrop(event: DragEvent) {
  if (event.dataTransfer?.files) {
    files.value = [...files.value, ...Array.from(event.dataTransfer.files)];
  }
}

function removeFile(index: number) {
  files.value.splice(index, 1);
}

async function handleNext() {
  if (step.value === 1) {
    isAnalyzing.value = true;
    step.value = 2;
    try {
      const result = await analyzeFiles(files.value);
      analysisResult.value = result.metadata;
    } catch (error) {
      console.error('分析失败:', error);
      analysisResult.value = null;
    } finally {
      isAnalyzing.value = false;
    }
  } else if (step.value === 2) {
    isGenerating.value = true;
    step.value = 3;
    try {
      const result = await generateAgents(analysisResult.value);
      if (result.ast) {
        astStore.setAST(result.ast);
        generatedCount.value = result.ast.agents.length;
      }
    } catch (error) {
      console.error('生成失败:', error);
    } finally {
      isGenerating.value = false;
    }
  } else {
    step.value++;
  }
}

function handleClose() {
  uiStore.setImportWizardOpen(false);
  step.value = 0;
  selectedSource.value = 'org';
  files.value = [];
  analysisResult.value = null;
  generatedCount.value = 0;
}
</script>

<style scoped>
.import-wizard-modal {
  background: var(--glass-bg);
  backdrop-filter: blur(25px) saturate(120%);
  border-radius: 16px;
  border: 1px solid var(--glass-border);
  box-shadow:
    0 25px 50px rgba(0, 0, 0, 0.5),
    0 0 40px rgba(213, 0, 249, 0.1),
    inset 0 1px 1px var(--glass-highlight);
  width: 600px;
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

.header-spacer, .footer-spacer {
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

/* 步骤指示器 */
.steps-bar {
  padding: 16px 24px;
  display: flex;
  align-items: center;
  border-bottom: 1px solid var(--glass-border);
  background: rgba(0, 0, 0, 0.1);
}

.step-item {
  display: flex;
  align-items: center;
  flex: 1;
}

.step-item:last-child {
  flex: 0;
}

.step-number {
  width: 28px;
  height: 28px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 12px;
  font-weight: 600;
  background: rgba(0, 0, 0, 0.3);
  color: var(--text-dim);
  border: 1px solid var(--glass-border);
  transition: all 0.3s;
}

.step-number.active {
  background: var(--neon-purple);
  color: white;
  border-color: var(--neon-purple);
  box-shadow: 0 0 15px var(--neon-purple-glow);
}

.step-number.completed {
  background: var(--neon-green);
  color: var(--bg-dark);
  border-color: var(--neon-green);
}

.step-label {
  margin-left: 8px;
  font-size: 12px;
  color: var(--text-dim);
  transition: color 0.3s;
}

.step-label.active {
  color: var(--text-white);
}

.step-line {
  flex: 1;
  height: 1px;
  background: var(--glass-border);
  margin: 0 16px;
}

/* 内容区 */
.modal-content {
  flex: 1;
  overflow-y: auto;
  padding: 24px;
  min-height: 300px;
}

.step-content {
  height: 100%;
}

.step-hint {
  color: var(--text-dim);
  font-size: 13px;
  margin-bottom: 20px;
}

/* 来源选择 */
.source-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 16px;
}

.source-card {
  background: rgba(0, 0, 0, 0.2);
  border: 1px solid var(--glass-border);
  border-radius: 12px;
  padding: 20px;
  text-align: center;
  cursor: pointer;
  transition: all 0.3s;
}

.source-card:hover {
  border-color: var(--text-dim);
  background: rgba(0, 0, 0, 0.3);
}

.source-card.selected {
  border-color: var(--neon-purple);
  background: rgba(213, 0, 249, 0.1);
  box-shadow: 0 0 20px rgba(213, 0, 249, 0.2);
}

.source-icon {
  font-size: 32px;
  margin-bottom: 12px;
}

.source-name {
  font-size: 14px;
  font-weight: 600;
  color: var(--text-white);
  margin-bottom: 4px;
}

.source-desc {
  font-size: 11px;
  color: var(--text-dim);
}

/* 上传区域 */
.upload-zone {
  border: 2px dashed var(--glass-border);
  border-radius: 12px;
  padding: 40px;
  text-align: center;
  cursor: pointer;
  transition: all 0.3s;
}

.upload-zone:hover {
  border-color: var(--neon-cyan);
  background: rgba(0, 247, 255, 0.05);
}

.upload-icon {
  font-size: 48px;
  margin-bottom: 16px;
}

.upload-text {
  font-size: 14px;
  color: var(--text-white);
  margin-bottom: 8px;
}

.upload-hint {
  font-size: 12px;
  color: var(--text-dim);
}

.hidden {
  display: none;
}

.file-list {
  margin-top: 16px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.file-item {
  display: flex;
  align-items: center;
  gap: 8px;
  background: rgba(0, 0, 0, 0.2);
  border-radius: 8px;
  padding: 10px 12px;
}

.file-icon {
  font-size: 16px;
}

.file-name {
  flex: 1;
  font-size: 13px;
  color: var(--text-white);
}

.file-remove {
  background: none;
  border: none;
  color: var(--text-dim);
  cursor: pointer;
  font-size: 12px;
  padding: 4px;
  transition: color 0.2s;
}

.file-remove:hover {
  color: var(--neon-red);
}

/* 加载状态 */
.loading-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 60px;
}

.loading-spinner {
  width: 48px;
  height: 48px;
  border: 3px solid var(--glass-border);
  border-top-color: var(--neon-purple);
  border-radius: 50%;
  animation: spin 1s linear infinite;
  margin-bottom: 20px;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

.loading-state p {
  color: var(--text-dim);
  font-size: 14px;
}

/* 智能体列表 */
.agent-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
  max-height: 280px;
  overflow-y: auto;
}

.agent-item {
  background: rgba(0, 0, 0, 0.2);
  border-radius: 8px;
  padding: 12px 16px;
}

.agent-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 6px;
}

.agent-name {
  font-size: 14px;
  font-weight: 500;
  color: var(--text-white);
}

.agent-count {
  font-size: 11px;
  color: var(--text-dim);
}

.agent-caps {
  font-size: 12px;
  color: var(--text-dim);
}

/* 成功状态 */
.success-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 60px;
}

.success-icon {
  width: 64px;
  height: 64px;
  border-radius: 50%;
  background: rgba(0, 255, 136, 0.15);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 32px;
  color: var(--neon-green);
  margin-bottom: 20px;
  box-shadow: 0 0 30px var(--neon-green-glow);
}

.success-title {
  font-size: 18px;
  font-weight: 600;
  color: var(--text-white);
  margin-bottom: 8px;
}

.success-desc {
  font-size: 14px;
  color: var(--text-dim);
}

.empty-state {
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 60px;
  color: var(--text-dim);
}

/* 底部 */
.modal-footer {
  padding: 12px 16px;
  display: flex;
  align-items: center;
  gap: 8px;
  border-top: 1px solid var(--glass-border);
  background: rgba(0, 0, 0, 0.2);
}

.footer-right {
  display: flex;
  gap: 8px;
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
  background: linear-gradient(135deg, var(--neon-purple) 0%, var(--neon-blue) 100%);
  color: white;
}

.btn-primary:hover {
  box-shadow: 0 0 20px var(--neon-purple-glow);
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

.btn-disabled {
  background: rgba(255, 255, 255, 0.1);
  color: var(--text-dim);
  cursor: not-allowed;
}
</style>
