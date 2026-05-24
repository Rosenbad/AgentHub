<template>
  <div class="template-market">
    <div class="tm-search">
      <el-input v-model="search" placeholder="搜索模板..." clearable :prefix-icon="Search" />
      <el-select v-model="filterCategory" placeholder="分类筛选" clearable style="width: 160px">
        <el-option v-for="cat in categories" :key="cat" :label="cat" :value="cat" />
      </el-select>
    </div>
    <div class="tm-grid">
      <el-card v-for="tmpl in filteredTemplates" :key="tmpl.id" class="tm-card" shadow="hover">
        <div class="tm-card-header">
          <span class="tm-card-icon">{{ tmpl.icon }}</span>
          <div class="tm-card-title-area">
            <span class="tm-card-title">{{ tmpl.name }}</span>
            <span class="tm-card-version">v{{ tmpl.version }}</span>
          </div>
        </div>
        <p class="tm-card-desc">{{ tmpl.description }}</p>
        <div class="tm-card-tags">
          <el-tag v-for="tag in tmpl.tags" :key="tag" size="small" type="info">{{ tag }}</el-tag>
        </div>
        <div class="tm-card-meta">
          <span>{{ tmpl.usageCount }} 次使用</span>
          <el-rate v-model="tmpl.rating" disabled show-score text-color="#ff9900" />
        </div>
        <div class="tm-card-actions">
          <el-button type="primary" size="small" @click="handleImport(tmpl)">导入</el-button>
          <el-button size="small" @click="handlePreview(tmpl)">预览</el-button>
        </div>
      </el-card>
    </div>
    <el-empty v-if="filteredTemplates.length === 0" description="没有找到匹配的模板" />
  </div>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue'
import { Search } from '@element-plus/icons-vue'

interface WfTemplate {
  id: string
  name: string
  icon: string
  description: string
  category: string
  tags: string[]
  version: number
  usageCount: number
  rating: number
  dag: { nodes: any[]; edges: any[] }
}

const emit = defineEmits<{
  import: [template: WfTemplate]
}>()

const search = ref('')
const filterCategory = ref('')

const templates: WfTemplate[] = [
  {
    id: 'fullstack-crud',
    name: '全栈 CRUD 开发',
    icon: '🛠️',
    description: '根据需求自动生成前端页面 + 后端 API + 数据库模型，含代码审查与部署',
    category: '全栈开发',
    tags: ['CRUD', '前后端', '数据库'],
    version: 1,
    usageCount: 234,
    rating: 4.5,
    dag: {
      nodes: [
        { id: 'start', type: 'manualTrigger', config: { label: '需求输入' } },
        { id: 'gen-code', type: 'codeGenAgent', config: { label: '代码生成', agentType: 'llm' } },
        { id: 'review', type: 'codeReviewAgent', config: { label: '代码审查', agentType: 'llm' } },
        { id: 'deploy', type: 'deployAgent', config: { label: '部署', agentType: 'llm' } },
        { id: 'end', type: 'end', config: { label: '完成' } },
      ],
      edges: [
        { source: 'start', target: 'gen-code' },
        { source: 'gen-code', target: 'review' },
        { source: 'review', target: 'deploy' },
        { source: 'deploy', target: 'end' },
      ],
    },
  },
  {
    id: 'security-audit',
    name: '安全审计流水线',
    icon: '🔒',
    description: '对代码进行 OWASP Top 10 全面安全检查，生成审计报告',
    category: '代码审查',
    tags: ['安全', '审计', 'OWASP'],
    version: 1,
    usageCount: 156,
    rating: 4.8,
    dag: {
      nodes: [
        { id: 'start', type: 'manualTrigger', config: { label: '开始审计' } },
        { id: 'scan', type: 'codeGenAgent', config: { label: '安全扫描', agentType: 'llm' } },
        { id: 'report', type: 'docAgent', config: { label: '生成报告', agentType: 'llm' } },
        { id: 'end', type: 'end', config: { label: '完成' } },
      ],
      edges: [
        { source: 'start', target: 'scan' },
        { source: 'scan', target: 'report' },
        { source: 'report', target: 'end' },
      ],
    },
  },
  {
    id: 'auto-deploy',
    name: '自动化部署',
    icon: '🚀',
    description: '代码推送后自动构建、测试、部署到生产环境',
    category: '部署',
    tags: ['CI/CD', '自动化', '部署'],
    version: 1,
    usageCount: 189,
    rating: 4.3,
    dag: {
      nodes: [
        { id: 'start', type: 'webhookTrigger', config: { label: 'Git Push' } },
        { id: 'test', type: 'codeGenAgent', config: { label: '运行测试', agentType: 'llm' } },
        { id: 'deploy', type: 'deployAgent', config: { label: '部署上线', agentType: 'llm' } },
        { id: 'notify', type: 'httpRequest', config: { label: '通知', httpMethod: 'POST' } },
        { id: 'end', type: 'end', config: { label: '完成' } },
      ],
      edges: [
        { source: 'start', target: 'test' },
        { source: 'test', target: 'deploy' },
        { source: 'deploy', target: 'notify' },
        { source: 'notify', target: 'end' },
      ],
    },
  },
  {
    id: 'doc-gen',
    name: '文档自动生成',
    icon: '📝',
    description: '扫描项目代码自动生成 README、API 文档和架构说明',
    category: '文档',
    tags: ['文档', 'README', 'API'],
    version: 1,
    usageCount: 98,
    rating: 4.1,
    dag: {
      nodes: [
        { id: 'start', type: 'manualTrigger', config: { label: '开始' } },
        { id: 'readme', type: 'docAgent', config: { label: 'README', agentType: 'llm' } },
        { id: 'api-doc', type: 'docAgent', config: { label: 'API文档', agentType: 'llm' } },
        { id: 'end', type: 'end', config: { label: '完成' } },
      ],
      edges: [
        { source: 'start', target: 'readme' },
        { source: 'start', target: 'api-doc' },
        { source: 'readme', target: 'end' },
        { source: 'api-doc', target: 'end' },
      ],
    },
  },
  {
    id: 'bug-fix',
    name: 'Bug 修复流水线',
    icon: '🔧',
    description: '分析 Bug → 定位根因 → 生成修复代码 → 审查 → 测试验证',
    category: 'Bug修复',
    tags: ['Bug', '修复', '测试'],
    version: 1,
    usageCount: 312,
    rating: 4.6,
    dag: {
      nodes: [
        { id: 'start', type: 'manualTrigger', config: { label: 'Bug描述' } },
        { id: 'analyze', type: 'codeGenAgent', config: { label: '根因分析', agentType: 'llm' } },
        { id: 'fix', type: 'codeGenAgent', config: { label: '代码修复', agentType: 'llm' } },
        { id: 'review', type: 'codeReviewAgent', config: { label: '修复审查', agentType: 'llm' } },
        { id: 'end', type: 'end', config: { label: '完成' } },
      ],
      edges: [
        { source: 'start', target: 'analyze' },
        { source: 'analyze', target: 'fix' },
        { source: 'fix', target: 'review' },
        { source: 'review', target: 'end' },
      ],
    },
  },
  {
    id: 'code-review',
    name: '多维度代码审查',
    icon: '🔍',
    description: '安全审查 + 性能审查 + 风格审查并行执行，生成综合报告',
    category: '代码审查',
    tags: ['审查', '安全', '性能', '风格'],
    version: 1,
    usageCount: 145,
    rating: 4.4,
    dag: {
      nodes: [
        { id: 'start', type: 'manualTrigger', config: { label: '提交代码' } },
        { id: 'security', type: 'codeReviewAgent', config: { label: '安全审查', agentType: 'llm' } },
        { id: 'perf', type: 'codeReviewAgent', config: { label: '性能审查', agentType: 'llm' } },
        { id: 'style', type: 'codeReviewAgent', config: { label: '风格审查', agentType: 'llm' } },
        { id: 'end', type: 'end', config: { label: '完成' } },
      ],
      edges: [
        { source: 'start', target: 'security' },
        { source: 'start', target: 'perf' },
        { source: 'start', target: 'style' },
        { source: 'security', target: 'end' },
        { source: 'perf', target: 'end' },
        { source: 'style', target: 'end' },
      ],
    },
  },
]

const categories = computed(() => {
  return [...new Set(templates.map(t => t.category))]
})

const filteredTemplates = computed(() => {
  const keyword = search.value.toLowerCase().trim()
  return templates.filter(t => {
    const matchSearch = !keyword
      || t.name.toLowerCase().includes(keyword)
      || t.description.toLowerCase().includes(keyword)
      || t.tags.some(tag => tag.toLowerCase().includes(keyword))
    const matchCategory = !filterCategory.value || t.category === filterCategory.value
    return matchSearch && matchCategory
  })
})

function handleImport(tmpl: WfTemplate) {
  emit('import', tmpl)
}

function handlePreview(tmpl: WfTemplate) {
  console.log('Preview template:', tmpl.id)
}
</script>

<style scoped>
.template-market {
  height: 100%;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.tm-search {
  display: flex;
  gap: 12px;
  padding: 16px;
  border-bottom: 1px solid #e4e7ed;
  flex-shrink: 0;
}

.tm-search .el-input {
  flex: 1;
}

.tm-grid {
  flex: 1;
  overflow-y: auto;
  padding: 16px;
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
  gap: 16px;
  align-content: start;
}

.tm-card {
  cursor: pointer;
  transition: transform 0.2s, box-shadow 0.2s;
}

.tm-card:hover {
  transform: translateY(-2px);
}

.tm-card-header {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 10px;
}

.tm-card-icon {
  font-size: 28px;
  flex-shrink: 0;
}

.tm-card-title-area {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.tm-card-title {
  font-size: 15px;
  font-weight: 600;
  color: #303133;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.tm-card-version {
  font-size: 11px;
  color: #909399;
}

.tm-card-desc {
  font-size: 13px;
  color: #606266;
  line-height: 1.5;
  margin: 0 0 10px 0;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.tm-card-tags {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
  margin-bottom: 10px;
}

.tm-card-meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 12px;
  color: #909399;
  margin-bottom: 12px;
  padding-top: 10px;
  border-top: 1px solid #ebeef5;
}

.tm-card-meta .el-rate {
  height: auto;
}

.tm-card-actions {
  display: flex;
  gap: 8px;
  justify-content: flex-end;
}
</style>