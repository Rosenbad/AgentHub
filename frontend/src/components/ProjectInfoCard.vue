<template>
  <div class="project-info-card">
    <el-descriptions :column="2" border size="small">
      <el-descriptions-item label="项目名称">
        {{ projectInfo.project_name }}
      </el-descriptions-item>
      <el-descriptions-item label="架构类型">
        <el-tag size="small" type="info">{{ formatArchitecture(projectInfo.architecture) }}</el-tag>
      </el-descriptions-item>

      <el-descriptions-item label="技术栈" :span="2">
        <div class="tech-stack-tags">
          <el-tag
            v-for="tech in projectInfo.tech_stack"
            :key="tech"
            size="small"
            :type="getTechTagType(tech)"
            effect="plain"
          >
            {{ tech }}
          </el-tag>
          <span v-if="!projectInfo.tech_stack.length" class="no-data">未检测到</span>
        </div>
      </el-descriptions-item>

      <el-descriptions-item label="源码目录">
        <span v-if="projectInfo.source_dirs.length">
          {{ projectInfo.source_dirs.join(', ') }}
        </span>
        <span v-else class="no-data">未检测到</span>
      </el-descriptions-item>

      <el-descriptions-item label="测试目录">
        <span v-if="projectInfo.test_dirs.length">
          {{ projectInfo.test_dirs.join(', ') }}
        </span>
        <span v-else class="no-data">未检测到</span>
      </el-descriptions-item>

      <el-descriptions-item label="编码规范" :span="2">
        <div v-if="Object.keys(projectInfo.coding_conventions).length">
          <span v-for="(value, key) in projectInfo.coding_conventions" :key="key" class="convention-item">
            {{ key }}: {{ value }}
          </span>
        </div>
        <span v-else class="no-data">未检测到</span>
      </el-descriptions-item>

      <el-descriptions-item label="CI/CD 配置" :span="2">
        <div v-if="Object.keys(projectInfo.ci_cd_config).length">
          <el-tag
            v-for="(value, key) in projectInfo.ci_cd_config"
            :key="key"
            size="small"
            effect="plain"
            class="ci-tag"
          >
            {{ key }}
          </el-tag>
        </div>
        <span v-else class="no-data">未检测到</span>
      </el-descriptions-item>

      <el-descriptions-item label="关键依赖" :span="2">
        <div v-if="projectInfo.key_dependencies.length" class="deps-list">
          <span
            v-for="(dep, index) in projectInfo.key_dependencies.slice(0, 8)"
            :key="index"
            class="dep-item"
          >
            {{ dep }}
          </span>
          <span v-if="projectInfo.key_dependencies.length > 8" class="more-deps">
            +{{ projectInfo.key_dependencies.length - 8 }} 更多
          </span>
        </div>
        <span v-else class="no-data">未检测到</span>
      </el-descriptions-item>

      <el-descriptions-item label="构建命令" :span="2">
        <div v-if="Object.keys(projectInfo.build_commands).length" class="build-commands">
          <code
            v-for="(cmd, key) in projectInfo.build_commands"
            :key="key"
            class="command-code"
          >
            {{ key }}: {{ cmd }}
          </code>
        </div>
        <span v-else class="no-data">未检测到</span>
      </el-descriptions-item>
    </el-descriptions>
  </div>
</template>

<script setup lang="ts">
interface ProjectInfo {
  project_path: string
  project_name: string
  tech_stack: string[]
  architecture: string
  source_dirs: string[]
  test_dirs: string[]
  config_files: Record<string, string>
  coding_conventions: Record<string, string>
  ci_cd_config: Record<string, string>
  key_dependencies: string[]
  build_commands: Record<string, string>
  last_modified: string | null
}

defineProps<{
  projectInfo: ProjectInfo
}>()

function formatArchitecture(architecture?: string): string {
  if (!architecture) return '未知'
  const map: Record<string, string> = {
    monolith: '单体应用',
    microservices: '微服务',
    serverless: '无服务器',
    modular: '模块化'
  }
  return map[architecture] || architecture
}

function getTechTagType(tech?: string): '' | 'success' | 'warning' | 'info' | 'danger' | 'primary' {
  if (!tech) return 'info'
  const typeMap: Record<string, string> = {
    node: 'success',
    python: 'primary',
    typescript: 'info',
    vue: 'success',
    react: 'info',
    nextjs: '',
    fastapi: 'warning',
    django: 'success',
    docker: 'primary',
    kubernetes: 'info',
    rust: 'warning',
    go: 'primary',
  }
  return (typeMap[tech] || 'info') as '' | 'success' | 'warning' | 'info' | 'danger' | 'primary'
}
</script>

<style scoped>
.project-info-card {
  padding: 0;
}

.tech-stack-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.no-data {
  color: var(--el-text-color-placeholder);
  font-size: 13px;
}

.convention-item {
  display: inline-block;
  margin-right: 12px;
  font-size: 13px;
  color: var(--el-text-color-regular);
}

.ci-tag {
  margin-right: 6px;
}

.deps-list {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.dep-item {
  font-size: 12px;
  background: var(--el-fill-color-light);
  padding: 2px 8px;
  border-radius: 4px;
  color: var(--el-text-color-regular);
}

.more-deps {
  font-size: 12px;
  color: var(--el-text-color-placeholder);
}

.build-commands {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.command-code {
  font-size: 12px;
  background: var(--el-fill-color-light);
  padding: 4px 8px;
  border-radius: 4px;
  color: var(--el-text-color-regular);
  font-family: monospace;
}
</style>
