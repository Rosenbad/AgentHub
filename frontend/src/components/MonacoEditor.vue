<template>
  <div class="monaco-editor-container" ref="containerRef">
    <div ref="editorRef" class="editor-mount"></div>
    <div v-if="loading" class="editor-loading">
      <el-icon class="is-loading"><Loading /></el-icon>
      <span>加载编辑器...</span>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, watch, onMounted, onBeforeUnmount, nextTick } from 'vue'
import { Loading } from '@element-plus/icons-vue'
import loader from '@monaco-editor/loader'

const props = withDefaults(defineProps<{
  modelValue?: string
  language?: string
  readOnly?: boolean
  diffMode?: boolean
  originalValue?: string
  showLineNumbers?: boolean
  showMinimap?: boolean
  automaticLayout?: boolean
  theme?: 'light' | 'dark' | 'auto'
  fontSize?: number
  wordWrap?: 'on' | 'off' | 'wordWrapColumn' | 'bounded'
  minimapEnabled?: boolean
}>(), {
  modelValue: '',
  language: 'typescript',
  readOnly: false,
  diffMode: false,
  showLineNumbers: true,
  showMinimap: true,
  automaticLayout: true,
  theme: 'auto',
  fontSize: 14,
  wordWrap: 'on',
  minimapEnabled: true,
})

const emit = defineEmits<{
  'update:modelValue': [value: string]
  'change': [value: string]
  'save': [value: string]
  'cursorChange': [position: { lineNumber: number; column: number }]
}>()

const containerRef = ref<HTMLElement | null>(null)
const editorRef = ref<HTMLElement | null>(null)
const loading = ref(true)

let editor: any = null
let monacoInstance: any = null

const SUPPORTED_LANGUAGES = [
  'typescript', 'javascript', 'python', 'html', 'css', 'json',
  'markdown', 'java', 'cpp', 'c', 'go', 'rust', 'sql', 'yaml', 'xml'
]

function getEditorTheme(): string {
  if (props.theme === 'auto') {
    return document.documentElement.classList.contains('dark') ? 'vs-dark' : 'vs'
  }
  return props.theme === 'dark' ? 'vs-dark' : 'vs'
}

async function initMonaco() {
  if (!editorRef.value) return

  try {
    monacoInstance = await loader.init()

    const theme = getEditorTheme()

    if (props.diffMode && props.originalValue !== undefined) {
      const originalModel = monacoInstance.editor.createModel(props.originalValue, props.language)
      const modifiedModel = monacoInstance.editor.createModel(props.modelValue, props.language)

      editor = monacoInstance.editor.createDiffEditor(editorRef.value, {
        theme,
        readOnly: props.readOnly,
        automaticLayout: props.automaticLayout,
        renderSideBySide: true,
        originalEditable: false,
        fontSize: props.fontSize,
        minimap: { enabled: false },
        scrollBeyondLastLine: false,
        lineNumbers: props.showLineNumbers ? 'on' : 'off',
        wordWrap: props.wordWrap,
        folding: true,
        renderWhitespace: 'selection',
      })

      editor.setModel({
        original: originalModel,
        modified: modifiedModel,
      })

      editor.onDidUpdateDiff(() => {
        const value = editor.getModifiedEditor().getValue()
        emit('update:modelValue', value)
        emit('change', value)
      })
    } else {
      editor = monacoInstance.editor.create(editorRef.value, {
        value: props.modelValue,
        language: props.language,
        theme,
        readOnly: props.readOnly,
        automaticLayout: props.automaticLayout,
        fontSize: props.fontSize,
        minimap: { enabled: props.minimapEnabled && props.showMinimap },
        scrollBeyondLastLine: false,
        lineNumbers: props.showLineNumbers ? 'on' : 'off',
        wordWrap: props.wordWrap,
        folding: true,
        renderWhitespace: 'selection',
        formatOnPaste: true,
        formatOnType: true,
        tabSize: 2,
        insertSpaces: true,
        bracketPairColorization: { enabled: true },
        guides: {
          bracketPairs: true,
          indentation: true,
        },
        suggest: {
          showMethods: true,
          showFunctions: true,
          showConstructors: true,
          showFields: true,
          showVariables: true,
          showClasses: true,
          showStructs: true,
          showInterfaces: true,
          showModules: true,
          showProperties: true,
          showEvents: true,
          showOperators: true,
          showUnits: true,
          showValues: true,
          showConstants: true,
          showEnums: true,
          showEnumMembers: true,
          showKeywords: true,
          showWords: true,
          showColors: true,
          showFiles: true,
          showReferences: true,
          showFolders: true,
          showTypeParameters: true,
          showSnippets: true,
        },
      })

      editor.onDidChangeModelContent(() => {
        const value = editor.getValue()
        emit('update:modelValue', value)
        emit('change', value)
      })

      editor.onDidChangeCursorPosition((e: any) => {
        emit('cursorChange', {
          lineNumber: e.position.lineNumber,
          column: e.position.column,
        })
      })

      editor.addCommand(monacoInstance.KeyMod.Shift | monacoInstance.KeyMod.Alt | monacoInstance.KeyCode.KeyF, () => {
        editor.getAction('editor.action.formatDocument').run()
      })

      editor.addCommand(monacoInstance.KeyMod.CtrlCmd | monacoInstance.KeyCode.KeyS, () => {
        const value = editor.getValue()
        emit('save', value)
      })
    }

    loading.value = false
  } catch (error) {
    console.error('Monaco editor initialization failed:', error)
    loading.value = false
  }
}

function formatDocument() {
  if (editor && !props.diffMode) {
    editor.getAction('editor.action.formatDocument').run()
  }
}

function setValue(value: string) {
  if (editor) {
    if (props.diffMode) {
      editor.getModifiedEditor().setValue(value)
    } else {
      editor.setValue(value)
    }
  }
}

function getValue(): string {
  if (editor) {
    if (props.diffMode) {
      return editor.getModifiedEditor().getValue()
    }
    return editor.getValue()
  }
  return ''
}

function setLanguage(language: string) {
  if (editor && monacoInstance && !props.diffMode) {
    const model = editor.getModel()
    if (model) {
      monacoInstance.editor.setModelLanguage(model, language)
    }
  }
}

function setTheme(theme: 'light' | 'dark') {
  if (editor && monacoInstance) {
    monacoInstance.editor.setTheme(theme === 'dark' ? 'vs-dark' : 'vs')
  }
}

function focus() {
  if (editor) {
    editor.focus()
  }
}

function getEditor() {
  return editor
}

watch(() => props.modelValue, (newValue) => {
  if (editor && !props.diffMode) {
    const currentValue = editor.getValue()
    if (currentValue !== newValue) {
      editor.setValue(newValue)
    }
  }
})

watch(() => props.language, (newLang) => {
  setLanguage(newLang)
})

watch(() => props.theme, () => {
  if (editor) {
    setTheme(getEditorTheme() === 'vs-dark' ? 'dark' : 'light')
  }
})

onMounted(() => {
  nextTick(() => {
    initMonaco()
  })
})

onBeforeUnmount(() => {
  if (editor) {
    // 在 diff 模式下先 dispose 模型，避免内存泄漏
    if (props.diffMode && monacoInstance) {
      const diffEditor = editor as any
      const model = diffEditor.getModel?.()
      if (model) {
        model.original?.dispose()
        model.modified?.dispose()
      }
    }
    editor.dispose()
    editor = null
  }
})

defineExpose({
  formatDocument,
  setValue,
  getValue,
  setLanguage,
  setTheme,
  focus,
  getEditor,
})
</script>

<style scoped>
.monaco-editor-container {
  position: relative;
  width: 100%;
  height: 100%;
  min-height: 200px;
  border: 1px solid #e4e7ed;
  border-radius: 6px;
  overflow: hidden;
  background: #1e1e1e;
}

.editor-mount {
  width: 100%;
  height: 100%;
}

.editor-loading {
  position: absolute;
  inset: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 12px;
  background: #f5f7fa;
  color: #606266;
  font-size: 14px;
  z-index: 10;
}

.editor-loading .el-icon {
  font-size: 24px;
  color: #409eff;
}
</style>
