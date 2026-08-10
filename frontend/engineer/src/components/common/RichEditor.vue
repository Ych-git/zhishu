<template>
  <div class="rich-editor" :class="{ disabled }">
    <div class="editor-toolbar">
      <button
        type="button"
        class="toolbar-btn"
        title="加粗"
        @click="execCmd('bold')"
      >
        <strong>B</strong>
      </button>
      <button
        type="button"
        class="toolbar-btn"
        title="斜体"
        @click="execCmd('italic')"
      >
        <em>I</em>
      </button>
      <button
        type="button"
        class="toolbar-btn"
        title="下划线"
        @click="execCmd('underline')"
      >
        <u>U</u>
      </button>
      <span class="toolbar-divider" />
      <button
        type="button"
        class="toolbar-btn"
        title="有序列表"
        @click="execCmd('insertOrderedList')"
      >
        OL
      </button>
      <button
        type="button"
        class="toolbar-btn"
        title="无序列表"
        @click="execCmd('insertUnorderedList')"
      >
        UL
      </button>
      <span class="toolbar-divider" />
      <select
        class="toolbar-select"
        title="标题级别"
        @change="onHeadingChange"
      >
        <option value="">正文</option>
        <option value="h1">标题 1</option>
        <option value="h2">标题 2</option>
        <option value="h3">标题 3</option>
      </select>
    </div>
    <div
      ref="editorRef"
      class="editor-content"
      :contenteditable="!disabled"
      :data-placeholder="placeholder"
      @input="onInput"
      @paste="onPaste"
    />
  </div>
</template>

<script setup lang="ts">
import { ref, watch, onMounted, nextTick } from 'vue'

const props = withDefaults(
  defineProps<{
    modelValue: string
    placeholder?: string
    disabled?: boolean
  }>(),
  {
    placeholder: '请输入内容...',
    disabled: false,
  },
)

const emit = defineEmits<{
  (e: 'update:modelValue', value: string): void
}>()

const editorRef = ref<HTMLDivElement | null>(null)

function execCmd(command: string, value?: string) {
  document.execCommand(command, false, value)
  editorRef.value?.focus()
  emitContent()
}

function onHeadingChange(e: Event) {
  const select = e.target as HTMLSelectElement
  const value = select.value
  if (value) {
    document.execCommand('formatBlock', false, `<${value}>`)
  } else {
    document.execCommand('formatBlock', false, '<p>')
  }
  select.value = ''
  editorRef.value?.focus()
  emitContent()
}

function onInput() {
  emitContent()
}

function onPaste(e: ClipboardEvent) {
  e.preventDefault()
  const text = e.clipboardData?.getData('text/plain') ?? ''
  document.execCommand('insertText', false, text)
  emitContent()
}

function emitContent() {
  if (!editorRef.value) return
  emit('update:modelValue', editorRef.value.innerHTML)
}

watch(
  () => props.modelValue,
  (val) => {
    if (editorRef.value && editorRef.value.innerHTML !== val) {
      editorRef.value.innerHTML = val
    }
  },
)

onMounted(async () => {
  await nextTick()
  if (editorRef.value) {
    editorRef.value.innerHTML = props.modelValue
  }
})
</script>

<style scoped>
.rich-editor {
  border: 1px solid #dcdfe6;
  border-radius: 4px;
  overflow: hidden;
  transition: border-color 0.2s;
}

.rich-editor:focus-within {
  border-color: #409eff;
}

.rich-editor.disabled {
  background: #f5f7fa;
  cursor: not-allowed;
}

.editor-toolbar {
  display: flex;
  align-items: center;
  gap: 2px;
  padding: 6px 8px;
  background: #f5f7fa;
  border-bottom: 1px solid #dcdfe6;
  flex-wrap: wrap;
}

.toolbar-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  border: none;
  background: transparent;
  border-radius: 4px;
  cursor: pointer;
  font-size: 13px;
  color: #606266;
  transition: background 0.15s;
}

.toolbar-btn:hover {
  background: #e0e3e9;
}

.toolbar-btn:active {
  background: #c8ccd4;
}

.toolbar-divider {
  width: 1px;
  height: 18px;
  background: #dcdfe6;
  margin: 0 4px;
}

.toolbar-select {
  height: 28px;
  border: 1px solid #dcdfe6;
  border-radius: 4px;
  font-size: 12px;
  padding: 0 6px;
  outline: none;
  cursor: pointer;
  color: #606266;
  background: #fff;
}

.editor-content {
  min-height: 180px;
  max-height: 500px;
  padding: 10px 12px;
  font-size: 14px;
  line-height: 1.7;
  color: #303133;
  outline: none;
  overflow-y: auto;
  word-break: break-word;
}

.editor-content:empty::before {
  content: attr(data-placeholder);
  color: #c0c4cc;
  pointer-events: none;
}

.editor-content :deep(h1) { font-size: 24px; margin: 8px 0; }
.editor-content :deep(h2) { font-size: 20px; margin: 6px 0; }
.editor-content :deep(h3) { font-size: 16px; margin: 4px 0; }
.editor-content :deep(p) { margin: 4px 0; }
.editor-content :deep(ul),
.editor-content :deep(ol) { padding-left: 20px; margin: 4px 0; }
</style>
