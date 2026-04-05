<template>
  <Teleport to="body">
    <div v-if="uiStore.conflictDialog.isOpen" class="fixed inset-0 bg-black/50 flex items-center justify-center z-50">
      <div class="bg-[#1a1a2e] border border-gray-700 rounded-lg shadow-xl w-[480px] max-w-[90vw]">
        <!-- 标题栏 -->
        <div class="flex items-center justify-between px-4 py-3 border-b border-gray-700">
          <div class="flex items-center gap-2 text-amber-400">
            <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
            </svg>
            <span class="font-medium">内容冲突</span>
          </div>
          <button
            @click="handleResolve('cancel')"
            class="p-1 text-gray-400 hover:text-white hover:bg-gray-700 rounded transition-colors"
          >
            <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12" />
            </svg>
          </button>
        </div>

        <!-- 内容 -->
        <div class="p-4 space-y-4">
          <p class="text-gray-400 text-sm">
            编辑器中有未保存的修改，图形操作将生成新的代码。请选择如何处理：
          </p>

          <div class="space-y-2">
            <!-- 选项1：保留编辑器内容 -->
            <button
              @click="handleResolve('keep_editor')"
              class="w-full flex items-start gap-3 p-3 bg-[#0d0d12] border border-gray-700 rounded-lg hover:border-blue-500 transition-colors text-left"
            >
              <svg class="w-5 h-5 text-blue-400 mt-0.5 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
              </svg>
              <div>
                <div class="font-medium text-white">保留编辑器内容</div>
                <div class="text-sm text-gray-400">
                  放弃图形操作产生的修改，保留当前编辑器中的代码
                </div>
              </div>
            </button>

            <!-- 选项2：应用图形修改 -->
            <button
              @click="handleResolve('apply_graph')"
              class="w-full flex items-start gap-3 p-3 bg-[#0d0d12] border border-gray-700 rounded-lg hover:border-green-500 transition-colors text-left"
            >
              <svg class="w-5 h-5 text-green-400 mt-0.5 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M13 10V3L4 14h7v7l9-11h-7z" />
              </svg>
              <div>
                <div class="font-medium text-white">应用图形修改</div>
                <div class="text-sm text-gray-400">
                  用图形操作生成的代码覆盖编辑器内容（未保存的修改将丢失）
                </div>
              </div>
            </button>
          </div>
        </div>

        <!-- 底部 -->
        <div class="px-4 py-3 border-t border-gray-700 flex justify-end">
          <button
            @click="handleResolve('cancel')"
            class="px-4 py-2 text-sm text-gray-400 hover:text-white hover:bg-gray-700 rounded transition-colors"
          >
            取消操作
          </button>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup lang="ts">
import { useUIStore } from '@/stores/uiStore';

const uiStore = useUIStore();

type ConflictResolution = 'keep_editor' | 'apply_graph' | 'cancel';

function handleResolve(resolution: ConflictResolution) {
  if (uiStore.conflictDialog.onResolve) {
    uiStore.conflictDialog.onResolve(resolution);
  }
  uiStore.hideConflictDialog();
}
</script>
