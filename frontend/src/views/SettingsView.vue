<template>
  <div class="settings-page">
    <div class="page-header">
      <h3>设置中心</h3>
    </div>

    <el-tabs v-model="activeTab" type="border-card" class="settings-tabs">
      <!-- Orchestrator 协调器 -->
      <el-tab-pane name="orchestrator">
        <template #label>
          <span class="tab-label">
            <el-icon><Connection /></el-icon>
            <span>Orchestrator 协调器</span>
          </span>
        </template>

        <div class="tab-content">
          <div class="setting-item">
            <div class="setting-label">任务拆解粒度</div>
            <div class="setting-control">
              <el-slider
                v-model="settingsStore.orchestrator.taskGranularity"
                :min="1"
                :max="5"
                :marks="granularityMarks"
                show-stops
              />
              <span class="slider-hint">
                <span class="slider-left">保守</span>
                <span class="slider-right">激进</span>
              </span>
            </div>
            <div class="setting-desc">值越低任务拆解越保守（大粒度），值越高拆解越激进（小粒度）</div>
          </div>

          <el-divider />

          <div class="setting-item">
            <div class="setting-label">自动邀请策略</div>
            <div class="setting-control">
              <el-switch v-model="settingsStore.orchestrator.autoInviteEnabled" />
              <span class="switch-label">允许未 @ 的 Agent 自动参与协作</span>
            </div>
            <div class="setting-desc">开启后，协调器可根据上下文自动邀请未明确指定的 Agent 参与任务</div>
          </div>

          <el-divider />

          <div class="setting-item">
            <div class="setting-label">反思审计级别</div>
            <div class="setting-control">
              <el-radio-group v-model="settingsStore.orchestrator.auditLevel">
                <el-radio-button value="error_only">仅错误时审计</el-radio-button>
                <el-radio-button value="key_nodes">关键节点审计</el-radio-button>
                <el-radio-button value="all">全部任务审计</el-radio-button>
              </el-radio-group>
            </div>
            <div class="setting-desc">决定协调器在哪些节点执行反思与审计检查，级别越高开销越大</div>
          </div>

          <el-divider />

          <div class="setting-item">
            <div class="setting-label">最大并行 Worker 数</div>
            <div class="setting-control">
              <el-input-number
                v-model="settingsStore.orchestrator.maxParallelWorkers"
                :min="1"
                :max="10"
                size="small"
              />
            </div>
            <div class="setting-desc">控制同时运行的 Agent 数量上限，过高可能导致资源竞争</div>
          </div>

          <el-divider />

          <div class="setting-item">
            <div class="setting-label">记忆检索</div>
            <div class="setting-control">
              <el-switch v-model="settingsStore.orchestrator.crossSessionMemory" />
              <span class="switch-label">启用跨会话记忆</span>
            </div>
            <div class="setting-desc">开启后协调器可引用历史会话中的上下文信息，提升协作连贯性</div>
          </div>
        </div>
      </el-tab-pane>

      <!-- 模型服务 -->
      <el-tab-pane name="model-services">
        <template #label>
          <span class="tab-label">
            <el-icon><Cpu /></el-icon>
            <span>模型服务</span>
          </span>
        </template>
        <div class="tab-content">
          <ModelServiceSection
            :services="modelServices"
            :loading="loadingModelServices"
            @refresh="loadModelServices"
          />
        </div>
      </el-tab-pane>

      <!-- Tab 3: 工具与集成 -->
      <el-tab-pane name="tools">
        <template #label>
          <span class="tab-label">
            <el-icon><Tools /></el-icon>
            <span>工具与集成</span>
          </span>
        </template>

        <div class="tab-content">
          <div class="setting-item">
            <div class="setting-label">代码沙箱 Docker 镜像</div>
            <div class="setting-control">
              <el-input v-model="settingsStore.tools.sandboxImage" size="small" style="max-width: 320px" />
            </div>
            <div class="setting-desc">代码执行所使用的沙箱容器镜像，默认使用 node:20-alpine</div>
          </div>

          <el-divider />

          <div class="setting-item">
            <div class="setting-label">沙箱 Node 版本</div>
            <div class="setting-control">
              <el-select v-model="settingsStore.tools.sandboxNodeVersion" size="small" style="width: 160px">
                <el-option label="Node 18 LTS" value="18" />
                <el-option label="Node 20 LTS" value="20" />
                <el-option label="Node 22 Current" value="22" />
              </el-select>
            </div>
            <div class="setting-desc">指定沙箱内默认使用的 Node.js 版本</div>
          </div>

          <el-divider />

          <div class="setting-item">
            <div class="setting-label">Diff 对比引擎</div>
            <div class="setting-control">
              <el-select v-model="settingsStore.tools.diffEngine" size="small" style="width: 200px">
                <el-option label="Unified Diff" value="unified" />
                <el-option label="Side-by-Side" value="sidebyside" />
                <el-option label="Split View" value="split" />
              </el-select>
            </div>
            <div class="setting-desc">选择代码差异的展示引擎，影响 Diff 面板的呈现方式</div>
          </div>

          <el-divider />

          <div class="setting-item">
            <div class="setting-label">Diff 忽略空白</div>
            <div class="setting-control">
              <el-switch v-model="settingsStore.tools.diffIgnoreWhitespace" />
              <span class="switch-label">{{ settingsStore.tools.diffIgnoreWhitespace ? '忽略空白差异' : '精确对比空白' }}</span>
            </div>
            <div class="setting-desc">开启后空格、制表符等空白字符的变更不计入差异</div>
          </div>

          <el-divider />

          <div class="setting-item">
            <div class="setting-label">预览服务器端口范围</div>
            <div class="setting-control">
              <el-input v-model="settingsStore.tools.previewPortRange" size="small" style="max-width: 200px" placeholder="3000-3010" />
            </div>
            <div class="setting-desc">Web 预览服务使用的端口范围，格式如 3000-3010</div>
          </div>

          <el-divider />

          <div class="setting-item">
            <div class="setting-label">预览域名</div>
            <div class="setting-control">
              <el-input v-model="settingsStore.tools.previewDomain" size="small" style="max-width: 260px" placeholder="localhost" />
            </div>
            <div class="setting-desc">本地预览服务绑定的域名或主机名</div>
          </div>

          <el-divider />

          <div class="setting-item">
            <div class="setting-label">Webhook 通知</div>
            <div class="setting-control-row">
              <el-input v-model="settingsStore.tools.webhookUrl" size="small" style="max-width: 320px" placeholder="https://hooks.example.com/..." />
              <el-switch v-model="settingsStore.tools.webhookEnabled" />
              <span class="switch-label">{{ settingsStore.tools.webhookEnabled ? '已启用' : '未启用' }}</span>
            </div>
            <div class="setting-desc">任务完成后向指定 URL 发送 Webhook 通知</div>
          </div>

          <el-divider />

          <!-- 部署目标 -->
          <div class="section-header">
            <span class="section-title">部署平台</span>
            <el-button type="primary" size="small" @click="openAddDeployDialog">
              <el-icon><Plus /></el-icon> 添加部署目标
            </el-button>
          </div>

          <el-table
            :data="settingsStore.tools.deployTargets"
            v-if="settingsStore.tools.deployTargets.length"
            size="small"
            class="deploy-table"
          >
            <el-table-column prop="name" label="平台名" min-width="120" />
            <el-table-column prop="platform" label="类型" width="120">
              <template #default="{ row }">
                <el-tag size="small" :type="deployPlatformTagType(row.platform)">{{ row.platform }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="操作" width="140" align="center">
              <template #default="{ row }">
                <el-button size="small" text type="primary" @click="openEditDeployDialog(row)">
                  <el-icon><Edit /></el-icon>
                </el-button>
                <el-button size="small" text type="danger" @click="settingsStore.removeDeployTarget(row.id)">
                  <el-icon><Delete /></el-icon>
                </el-button>
              </template>
            </el-table-column>
          </el-table>
          <div v-else class="empty-block">
            <el-empty description="暂无配置的部署目标" :image-size="40" />
          </div>
        </div>
      </el-tab-pane>

      <!-- Tab: Skills 技能中心 -->
      <el-tab-pane name="skills">
        <template #label>
          <span class="tab-label">
            <el-icon><MagicStick /></el-icon>
            <span>Skills 技能</span>
          </span>
        </template>

        <div class="tab-content skills-tab-content">
          <!-- 统计卡片 -->
          <div class="skills-stats">
            <div class="stat-card stat-total">
              <div class="stat-num">{{ skillsList.length }}</div>
              <div class="stat-label">全部技能</div>
            </div>
          </div>

          <!-- 工具栏 -->
          <div class="skills-toolbar">
            <el-input
              v-model="skillSearchText"
              size="small"
              placeholder="搜索技能名称、描述、关键词..."
              style="max-width: 260px"
              clearable
            >
              <template #prefix><el-icon><Search /></el-icon></template>
            </el-input>
            <el-select v-model="skillSourceFilter" size="small" style="width: 130px" placeholder="全部来源" clearable>
              <el-option label="内置" value="builtin" />
              <el-option label="Claude" value="claude" />
              <el-option label="Trae" value="trae" />
              <el-option label="Azure" value="azure" />
              <el-option label="DeepSeek" value="deepseek" />
              <el-option label="CodeArts" value="codearts" />
            </el-select>
            <el-select v-model="skillCategoryFilter" size="small" style="width: 110px" placeholder="全部分类" clearable>
              <el-option label="代码" value="code" />
              <el-option label="写作" value="writing" />
              <el-option label="分析" value="analysis" />
              <el-option label="AI" value="ai" />
              <el-option label="设计" value="design" />
              <el-option label="项目" value="project" />
            </el-select>
            <div class="toolbar-spacer" />
            <el-button size="small" @click="loadSkills" :loading="loadingSkills">
              <el-icon><Refresh /></el-icon>
            </el-button>
            <el-dropdown trigger="click" @command="handleImportCommand">
              <span>
                <el-button size="small" type="success" :loading="importingSkills || importUrlLoading">
                  导入技能 <el-icon class="el-icon--right"><ArrowDown /></el-icon>
                </el-button>
              </span>
              <template #dropdown>
                <el-dropdown-menu>
                  <el-dropdown-item command="local">扫描本地系统</el-dropdown-item>
                  <el-dropdown-item command="url">从链接 / 路径导入</el-dropdown-item>
                </el-dropdown-menu>
              </template>
            </el-dropdown>
            <el-button size="small" type="primary" @click="openSkillDialog()">
              <el-icon><Plus /></el-icon> 自建技能
            </el-button>
          </div>

          <!-- 技能卡片网格 -->
          <div class="skills-grid" v-loading="loadingSkills">
            <div
              v-for="skill in paginatedSkills"
              :key="skill.name"
              class="skill-card"
              @click="showSkillDetail(skill.name)"
            >
              <div class="skill-card-header">
                <span class="skill-card-name">{{ skill.display_name }}</span>
                <el-tag v-if="skill.is_builtin" size="small" type="info" effect="plain">内置</el-tag>
                <el-tag v-else size="small" effect="plain">{{ skillSourceLabel(skillIdSource(skill.name)) }}</el-tag>
              </div>
              <div class="skill-card-desc">{{ skill.description || '暂无描述' }}</div>
              <div class="skill-card-footer">
                <el-tag size="small" :type="skillCategoryType(skill.category)" effect="plain" class="skill-card-cat">
                  {{ skillCategoryLabel(skill.category) }}
                </el-tag>
                <span class="skill-card-priority">P{{ skill.priority }}</span>
                <span class="skill-card-usage" v-if="skill.usage_count">{{ skill.usage_count }} 次</span>
              </div>
            </div>
            <div v-if="!filteredSkills.length && !loadingSkills" class="skills-empty">
              <el-empty description="暂无匹配的技能" :image-size="48" />
            </div>
          </div>

          <!-- 分页 -->
          <div class="skills-pagination" v-if="filteredSkills.length > SKILL_PAGE_SIZE">
            <el-pagination
              v-model:current-page="skillPage"
              :page-size="SKILL_PAGE_SIZE"
              :total="filteredSkills.length"
              layout="prev, pager, next, total"
              size="small"
              background
            />
          </div>

          <!-- 从链接/路径导入对话框 -->
          <el-dialog v-model="importUrlDialogVisible" title="从链接 / 路径导入技能" width="520px" append-to-body>
            <el-form label-width="80px">
              <el-form-item label="来源">
                <el-input
                  v-model="importUrlSource"
                  placeholder="Git URL 或本地文件夹路径"
                  clearable
                />
                <div class="import-url-hint">
                  支持 Git 仓库地址（如 https://github.com/xxx/xxx）或本地路径（如 C:\skills\my-skills）
                </div>
              </el-form-item>
            </el-form>
            <template #footer>
              <el-button @click="importUrlDialogVisible = false">取消</el-button>
              <el-button type="primary" @click="handleImportFromUrl" :loading="importUrlLoading" :disabled="!importUrlSource.trim()">
                扫描并导入
              </el-button>
            </template>
          </el-dialog>
        </div>
      </el-tab-pane>

      <!-- Tab 4: 通知与提醒 -->
      <el-tab-pane name="notifications">
        <template #label>
          <span class="tab-label">
            <el-icon><Bell /></el-icon>
            <span>通知与提醒</span>
          </span>
        </template>

        <div class="tab-content">
          <div class="setting-item">
            <div class="setting-label">桌面通知</div>
            <div class="setting-control">
              <el-switch v-model="settingsStore.notifications.desktopEnabled" />
              <span class="switch-label">{{ settingsStore.notifications.desktopEnabled ? '已启用' : '已关闭' }}</span>
            </div>
            <div class="setting-desc">允许通过浏览器发送桌面通知，请在浏览器中授权通知权限</div>
          </div>

          <el-divider />

          <div class="setting-item">
            <div class="setting-label">声音提醒</div>
            <div class="setting-control sound-controls">
              <div class="sound-row">
                <span>Agent 任务完成</span>
                <el-switch v-model="settingsStore.notifications.soundAgentComplete" size="small" />
              </div>
              <div class="sound-row">
                <span>任务出错</span>
                <el-switch v-model="settingsStore.notifications.soundError" size="small" />
              </div>
              <div class="sound-row">
                <span>新消息到达</span>
                <el-switch v-model="settingsStore.notifications.soundNewMessage" size="small" />
              </div>
            </div>
            <div class="setting-desc">为不同的系统事件启用对应的声音提示</div>
          </div>

          <el-divider />

          <div class="setting-item">
            <div class="setting-label">任务超时提醒</div>
            <div class="setting-control">
              <el-input-number
                v-model="settingsStore.notifications.taskTimeoutSeconds"
                :min="30"
                :max="3600"
                :step="30"
                size="small"
              />
              <span class="unit-label">秒</span>
            </div>
            <div class="setting-desc">单个任务超过设定时长后发出超时提醒通知</div>
          </div>

          <el-divider />

          <div class="setting-item">
            <div class="setting-label">会话内提醒密度</div>
            <div class="setting-control">
              <el-radio-group v-model="settingsStore.notifications.reminderDensity" size="small">
                <el-radio-button value="high">高</el-radio-button>
                <el-radio-button value="medium">中</el-radio-button>
                <el-radio-button value="low">低</el-radio-button>
              </el-radio-group>
            </div>
            <div class="setting-desc">控制会话过程中的提醒频率，高密度适合紧密协作场景</div>
          </div>
        </div>
      </el-tab-pane>

      <!-- Tab 5: 项目知识库 -->
      <el-tab-pane name="knowledge">
        <template #label>
          <span class="tab-label">
            <el-icon><DocumentIcon /></el-icon>
            <span>项目知识库</span>
          </span>
        </template>

        <div class="tab-content knowledge-tab-content">
          <div class="setting-item">
            <div class="setting-label">项目路径</div>
            <div class="setting-control">
              <el-input
                v-model="knowledgeProjectPath"
                size="small"
                style="max-width: 400px"
                placeholder="输入项目路径，例如: /path/to/project"
              />
            </div>
            <div class="setting-desc">设置要扫描和分析的项目路径</div>
          </div>

          <el-divider />

          <div class="setting-item">
            <div class="setting-label">扫描操作</div>
            <div class="setting-control">
              <el-button
                type="primary"
                size="small"
                @click="handleScanProject"
                :loading="scanningProject"
                :disabled="!knowledgeProjectPath.trim()"
              >
                <el-icon><Search /></el-icon> 扫描项目
              </el-button>
              <el-button
                size="small"
                @click="handleOpenKnowledgePanel"
                :disabled="!knowledgeProjectPath.trim()"
              >
                <el-icon><ViewIcon /></el-icon> 查看知识库
              </el-button>
              <el-button
                size="small"
                type="success"
                plain
                @click="handleSetDefaultProject"
                :disabled="!knowledgeProjectPath.trim()"
              >
                <el-icon><Setting /></el-icon> 设定默认工作环境
              </el-button>
            </div>
            <div class="setting-desc">
              扫描项目以提取技术栈、架构、规范等知识信息
              <el-tag v-if="settingsStore.defaultProjectPath" size="small" type="info" style="margin-left: 8px">
                当前默认: {{ settingsStore.defaultProjectPath }}
              </el-tag>
            </div>
          </div>

          <div v-if="scanResult" class="scan-result">
            <el-divider />
            <div class="result-header">
              <span class="result-title">扫描结果</span>
              <el-tag size="small" type="success">成功</el-tag>
            </div>
            <div class="result-content">
              <div class="result-item">
                <span class="result-label">项目名称:</span>
                <span class="result-value">{{ scanResult.project_name }}</span>
              </div>
              <div class="result-item">
                <span class="result-label">架构类型:</span>
                <el-tag size="small" type="info">{{ formatArchitecture(scanResult.architecture) }}</el-tag>
              </div>
              <div class="result-item">
                <span class="result-label">技术栈:</span>
                <div class="tech-tags">
                  <el-tag
                    v-for="tech in scanResult.tech_stack"
                    :key="tech"
                    size="small"
                    effect="plain"
                  >
                    {{ tech }}
                  </el-tag>
                </div>
              </div>
              <div class="result-item">
                <span class="result-label">源码目录:</span>
                <span class="result-value">{{ scanResult.source_dirs.join(', ') || '未检测到' }}</span>
              </div>
              <div class="result-item">
                <span class="result-label">构建命令:</span>
                <div class="command-list">
                  <code
                    v-for="(cmd, key) in scanResult.build_commands"
                    :key="key"
                    class="command-code"
                  >
                    {{ key }}: {{ cmd }}
                  </code>
                </div>
              </div>
            </div>
          </div>

          <div v-if="knowledgePanelVisible" class="knowledge-panel-wrapper">
            <el-divider />
            <KnowledgeBasePanel :project-path="knowledgeProjectPath" />
          </div>
        </div>
      </el-tab-pane>

      <!-- Tab 6: 安全设置 -->
      <el-tab-pane name="security">
        <template #label>
          <span class="tab-label">
            <el-icon><Lock /></el-icon>
            <span>安全设置</span>
          </span>
        </template>

        <div class="tab-content security-tab-content">
          <!-- Docker 状态 -->
          <div class="docker-status" :class="{ 'docker-available': dockerStatus.available, 'docker-unavailable': !dockerStatus.available }">
            <div class="status-indicator">
              <span class="status-dot" :class="dockerStatus.available ? 'status-online' : 'status-offline'" />
              <span class="status-text">{{ dockerStatus.available ? 'Docker 可用' : 'Docker 不可用' }}</span>
            </div>
            <div v-if="!dockerStatus.available" class="docker-error">
              {{ dockerStatus.error || 'Docker 服务未运行，代码将在本地执行（无隔离保护）' }}
            </div>
          </div>

          <el-divider />

          <!-- 沙箱开关 -->
          <div class="setting-item">
            <div class="setting-label">启用沙箱</div>
            <div class="setting-control">
              <el-switch v-model="settingsStore.sandbox.enabled" />
              <span class="switch-label">{{ settingsStore.sandbox.enabled ? '已启用' : '已禁用' }}</span>
            </div>
            <div class="setting-desc">启用后，所有代码执行将在隔离环境中进行</div>
          </div>

          <el-divider />

          <!-- Docker 镜像 -->
          <div class="setting-item">
            <div class="setting-label">Docker 镜像</div>
            <div class="setting-control">
              <el-select
                v-model="settingsStore.sandbox.dockerImage"
                size="small"
                style="width: 280px"
                placeholder="选择 Docker 镜像"
              >
                <el-option
                  v-for="image in availableImages"
                  :key="image.id"
                  :label="`${image.id} - ${image.name}`"
                  :value="image.id"
                />
              </el-select>
            </div>
            <div class="setting-desc">代码执行所使用的沙箱容器镜像</div>
          </div>

          <el-divider />

          <!-- 资源限制 -->
          <div class="setting-item">
            <div class="setting-label">内存限制</div>
            <div class="setting-control">
              <el-select
                v-model="settingsStore.sandbox.memoryLimit"
                size="small"
                style="width: 160px"
              >
                <el-option label="256 MB" value="256m" />
                <el-option label="512 MB" value="512m" />
                <el-option label="1 GB" value="1g" />
                <el-option label="2 GB" value="2g" />
              </el-select>
            </div>
            <div class="setting-desc">容器最大内存使用量</div>
          </div>

          <el-divider />

          <div class="setting-item">
            <div class="setting-label">超时时间</div>
            <div class="setting-control">
              <el-input-number
                v-model="settingsStore.sandbox.timeoutSeconds"
                :min="10"
                :max="600"
                :step="10"
                size="small"
              />
              <span class="unit-label">秒</span>
            </div>
            <div class="setting-desc">代码执行的最大超时时间</div>
          </div>

          <el-divider />

          <!-- 网络访问 -->
          <div class="setting-item">
            <div class="setting-label">网络访问</div>
            <div class="setting-control">
              <el-switch v-model="settingsStore.sandbox.networkEnabled" />
              <span class="switch-label">{{ settingsStore.sandbox.networkEnabled ? '允许网络请求' : '禁用网络请求' }}</span>
            </div>
            <div class="setting-desc">禁用后容器无法访问外部网络，可防止数据泄露</div>
          </div>

          <el-divider />

          <!-- 允许的命令 -->
          <div class="setting-item">
            <div class="setting-label">允许的命令</div>
            <div class="setting-control">
              <el-select
                v-model="settingsStore.sandbox.allowedCommands"
                multiple
                size="small"
                style="width: 320px"
                placeholder="选择允许执行的命令"
              >
                <el-option label="Python" value="python" />
                <el-option label="Node.js" value="node" />
                <el-option label="npm" value="npm" />
                <el-option label="pip" value="pip" />
                <el-option label="cargo" value="cargo" />
                <el-option label="git" value="git" />
                <el-option label="docker" value="docker" />
              </el-select>
            </div>
            <div class="setting-desc">白名单机制，只允许执行选中的命令</div>
          </div>

          <el-divider />

          <!-- Agent 权限配置 -->
          <div class="section-header">
            <span class="section-title">Agent 权限配置</span>
            <el-button size="small" @click="loadAgentPermissions">
              <el-icon><Refresh /></el-icon> 刷新
            </el-button>
          </div>

          <el-table
            :data="agentPermissions"
            size="small"
            class="agent-permissions-table"
            v-loading="loadingPermissions"
          >
            <el-table-column prop="type" label="Agent 类型" width="120">
              <template #default="{ row }">
                <span class="agent-type">{{ row.type }}</span>
              </template>
            </el-table-column>
            <el-table-column prop="permission_level" label="权限级别" width="140">
              <template #default="{ row }">
                <el-tag
                  size="small"
                  :type="getPermissionTagType(row.permission_value)"
                >
                  {{ row.permission_level }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="docker_image" label="Docker 镜像" min-width="160">
              <template #default="{ row }">
                <code class="image-name">{{ row.docker_image }}</code>
              </template>
            </el-table-column>
            <el-table-column prop="timeout_seconds" label="超时(秒)" width="90" align="center" />
            <el-table-column label="操作" width="100" align="center">
              <template #default="{ row }">
                <el-button
                  v-if="row.customized"
                  size="small"
                  text
                  type="warning"
                  @click="resetAgentPermission(row.type)"
                >
                  重置
                </el-button>
                <el-tag v-else size="small" type="info">默认</el-tag>
              </template>
            </el-table-column>
          </el-table>

          <el-divider />

          <!-- 危险操作拦截 -->
          <div class="section-header">
            <span class="section-title">危险操作拦截规则</span>
          </div>

          <div class="setting-item">
            <div class="setting-label">删除操作拦截</div>
            <div class="setting-control">
              <el-input
                v-model="deletePatternsText"
                type="textarea"
                :rows="2"
                size="small"
                style="width: 400px"
                placeholder="每行一个模式"
                @blur="updateDeletePatterns"
              />
            </div>
            <div class="setting-desc">检测到这些模式时将拦截执行</div>
          </div>

          <div class="setting-item">
            <div class="setting-label">网络操作拦截</div>
            <div class="setting-control">
              <el-input
                v-model="networkPatternsText"
                type="textarea"
                :rows="2"
                size="small"
                style="width: 400px"
                placeholder="每行一个模式"
                @blur="updateNetworkPatterns"
              />
            </div>
            <div class="setting-desc">检测到这些模式时将发出警告</div>
          </div>
        </div>
      </el-tab-pane>

      <!-- Tab 7: 项目设置 -->
      <el-tab-pane name="project">
        <template #label>
          <span class="tab-label">
            <el-icon><Folder /></el-icon>
            <span>项目设置</span>
          </span>
        </template>

        <div class="tab-content">
          <div class="setting-item">
            <div class="setting-label">当前项目路径</div>
            <div class="setting-control">
              <el-input
                v-model="projectPath"
                size="small"
                style="width: 400px"
                placeholder="项目根目录路径"
                readonly
              >
                <template #append>
                  <el-button @click="refreshProjectPath">
                    <el-icon><Refresh /></el-icon>
                  </el-button>
                </template>
              </el-input>
            </div>
            <div class="setting-desc">当前活跃的项目路径，Agent 将基于此路径进行文件操作和知识检索</div>
          </div>

          <el-divider />

          <div class="setting-item">
            <div class="setting-label">设置默认项目路径</div>
            <div class="setting-control">
              <el-input
                v-model="newProjectPath"
                size="small"
                style="width: 400px"
                placeholder="输入新的项目根目录路径"
              />
              <el-button type="primary" size="small" @click="updateProjectPath" style="margin-left: 8px">
                更新
              </el-button>
            </div>
            <div class="setting-desc">设置后，所有新会话将默认使用此项目路径</div>
          </div>

          <el-divider />

          <div class="setting-item">
            <div class="setting-label">扫描项目</div>
            <div class="setting-control">
              <el-button type="success" size="small" @click="scanCurrentProject" :loading="scanning">
                <el-icon><Search /></el-icon>
                扫描当前项目
              </el-button>
            </div>
            <div class="setting-desc">扫描项目结构、技术栈、依赖等信息，生成项目上下文</div>
          </div>

          <el-divider />

          <div class="setting-item">
            <div class="setting-label">项目信息</div>
            <div class="setting-control">
              <div v-if="projectInfo" class="project-info">
                <div class="info-row">
                  <span class="info-label">项目名称:</span>
                  <span>{{ projectInfo.project_name || '未扫描' }}</span>
                </div>
                <div class="info-row">
                  <span class="info-label">技术栈:</span>
                  <span>{{ projectInfo.tech_stack?.join(', ') || '未扫描' }}</span>
                </div>
                <div class="info-row">
                  <span class="info-label">架构:</span>
                  <span>{{ projectInfo.architecture || '未扫描' }}</span>
                </div>
                <div class="info-row">
                  <span class="info-label">依赖数:</span>
                  <span>{{ projectInfo.all_dependencies?.length || 0 }}</span>
                </div>
              </div>
              <div v-else class="empty-hint">暂无项目信息，请先扫描项目</div>
            </div>
          </div>
        </div>
      </el-tab-pane>
    </el-tabs>

    <!-- 技能详情弹窗 -->
    <el-dialog
      v-model="skillDetailVisible"
      :title="skillDetail?.display_name || '技能详情'"
      width="720px"
      :close-on-click-modal="false"
    >
      <div v-if="skillDetail" class="skill-detail-content">
        <div class="detail-row">
          <span class="detail-label">标识:</span>
          <code class="pattern-code">{{ skillDetail.name }}</code>
          <el-tag v-if="skillDetail.is_builtin" size="small" type="info" style="margin-left: 8px">内置</el-tag>
          <el-tag v-else size="small" style="margin-left: 8px">自定义</el-tag>
          <el-tag v-if="skillDetail.is_enabled === false" size="small" type="danger" style="margin-left: 4px">已禁用</el-tag>
        </div>
        <div class="detail-row">
          <span class="detail-label">分类:</span>
          <el-tag size="small" :type="skillCategoryType(skillDetail.category)">{{ skillCategoryLabel(skillDetail.category) }}</el-tag>
        </div>
        <div class="detail-row">
          <span class="detail-label">描述:</span>
          <span>{{ skillDetail.description }}</span>
        </div>
        <div class="detail-row">
          <span class="detail-label">优先级:</span>
          <span>{{ skillDetail.priority }}</span>
        </div>
        <div class="detail-row">
          <span class="detail-label">使用次数:</span>
          <span>{{ skillDetail.usage_count ?? 0 }}</span>
        </div>
        <div class="detail-row">
          <span class="detail-label">适用 Agent:</span>
          <div class="keyword-tags">
            <el-tag v-for="t in (skillDetail.agent_types || [])" :key="t" size="small" effect="plain">{{ t }}</el-tag>
            <span v-if="!skillDetail.agent_types?.length" class="text-muted">全部</span>
          </div>
        </div>
        <div class="detail-row">
          <span class="detail-label">触发关键词:</span>
          <div class="keyword-tags">
            <el-tag v-for="kw in (skillDetail.trigger_keywords || [])" :key="kw" size="small" effect="plain" class="keyword-tag">{{ kw }}</el-tag>
            <span v-if="!skillDetail.trigger_keywords?.length" class="text-muted">无</span>
          </div>
        </div>
        <div class="detail-row" v-if="skillDetail.trigger_patterns?.length">
          <span class="detail-label">触发正则:</span>
          <div class="keyword-tags">
            <code v-for="p in skillDetail.trigger_patterns" :key="p" class="pattern-code">{{ p }}</code>
          </div>
        </div>
        <div class="detail-row" v-if="skillDetail.output_format">
          <span class="detail-label">输出格式:</span>
          <code class="pattern-code">{{ skillDetail.output_format }}</code>
        </div>
        <el-divider />
        <div class="detail-section-label">系统提示模板</div>
        <pre class="prompt-template-block">{{ skillDetail.system_prompt_template }}</pre>
      </div>
      <template #footer>
        <el-button @click="skillDetailVisible = false">关闭</el-button>
      </template>
    </el-dialog>

    <!-- 添加/编辑技能弹窗 -->
    <el-dialog
      v-model="skillDialogVisible"
      :title="skillDialogEditing ? '编辑技能' : '添加技能'"
      width="700px"
      :close-on-click-modal="false"
    >
      <el-form :model="skillForm" label-position="top" size="default">
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="技能名称（英文标识）" required>
              <el-input v-model="skillForm.name" placeholder="例如: my-skill" :disabled="skillDialogEditing" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="显示名称" required>
              <el-input v-model="skillForm.display_name" placeholder="例如: 我的技能" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="分类">
              <el-select v-model="skillForm.category" style="width: 100%">
                <el-option label="代码" value="code" />
                <el-option label="写作" value="writing" />
                <el-option label="分析" value="analysis" />
                <el-option label="通用" value="general" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="优先级">
              <el-input-number v-model="skillForm.priority" :min="0" :max="20" style="width: 100%" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="描述" required>
          <el-input v-model="skillForm.description" type="textarea" :rows="2" placeholder="技能的功能描述" />
        </el-form-item>
        <el-form-item label="触发关键词（逗号分隔）">
          <el-input v-model="skillForm.trigger_keywords_str" placeholder="例如: 审查, review, 检查代码" />
        </el-form-item>
        <el-form-item label="触发正则（每行一个）">
          <el-input v-model="skillForm.trigger_patterns_str" type="textarea" :rows="2" placeholder="例如: 审查.*代码" />
        </el-form-item>
        <el-form-item label="适用 Agent 类型（逗号分隔，留空=全部）">
          <el-input v-model="skillForm.agent_types_str" placeholder="例如: code, llm" />
        </el-form-item>
        <el-form-item label="系统提示模板" required>
          <el-input v-model="skillForm.system_prompt_template" type="textarea" :rows="8" placeholder="支持 {user_input} 等占位符" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="skillDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="handleSaveSkill" :loading="savingSkill">
          {{ skillDialogEditing ? '保存修改' : '创建技能' }}
        </el-button>
      </template>
    </el-dialog>

    <!-- 添加/编辑部署目标弹窗 -->
    <el-dialog
      v-model="deployDialogVisible"
      :title="editingDeployTarget ? '编辑部署目标' : '添加部署目标'"
      width="480px"
      :close-on-click-modal="false"
    >
      <el-form :model="deployForm" label-position="top" size="small">
        <el-form-item label="名称" required>
          <el-input v-model="deployForm.name" placeholder="例如：生产环境 Vercel" />
        </el-form-item>
        <el-form-item label="平台类型" required>
          <el-select v-model="deployForm.platform" style="width: 100%">
            <el-option label="Vercel" value="Vercel" />
            <el-option label="Railway" value="Railway" />
            <el-option label="自定义" value="自定义" />
          </el-select>
        </el-form-item>
        <el-form-item label="API Key">
          <el-input v-model="deployForm.apiKey" placeholder="部署平台 API Key" show-password />
        </el-form-item>
        <el-form-item label="默认参数 (JSON)">
          <el-input
            v-model="deployForm.defaultParamsStr"
            type="textarea"
            :rows="3"
            placeholder='例如: {"region": "hkg1"}'
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="deployDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="confirmDeployTarget" :disabled="!deployForm.name.trim() || !deployForm.platform">
          {{ editingDeployTarget ? '保存修改' : '确认添加' }}
        </el-button>
      </template>
    </el-dialog>

  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Connection, Tools, Bell, Plus, Delete, Edit, Document as DocumentIcon, View as ViewIcon, Lock, Refresh, Search, MagicStick, Cpu, Setting, Folder, ArrowDown } from '@element-plus/icons-vue'
import { useSettingsStore } from '@/stores/settings'
import type { DeployTarget } from '@/types'
import { getSandboxStatus, getAvailableImages, resetAgentConfig as resetSandboxAgentConfig } from '@/api/sandbox'
import KnowledgeBasePanel from '@/components/KnowledgeBasePanel.vue'
import ModelServiceSection from '@/components/agents/ModelServiceSection.vue'
import * as api from '@/api'
import http from '@/api'
import type { ModelService } from '@/types'
import type { SkillInfo, SkillDetail as SkillDetailType } from '@/api'

const settingsStore = useSettingsStore()

const activeTab = ref('orchestrator')

// ---- 模型服务 ----
const modelServices = ref<ModelService[]>([])
const loadingModelServices = ref(false)

async function loadModelServices() {
  loadingModelServices.value = true
  try {
    modelServices.value = await api.fetchModelServices()
  } catch {
    modelServices.value = []
  } finally {
    loadingModelServices.value = false
  }
}

// ---- Skills 技能 ----
const skillsList = ref<SkillInfo[]>([])
const loadingSkills = ref(false)
const importingSkills = ref(false)
const importUrlDialogVisible = ref(false)
const importUrlSource = ref('')
const importUrlLoading = ref(false)
const skillSearchText = ref('')
const skillCategoryFilter = ref('')
const skillSourceFilter = ref('')
const skillDetailVisible = ref(false)
const skillDetail = ref<SkillDetailType | null>(null)

const skillsSourceStats = computed(() => {
  const stats: Record<string, number> = {}
  for (const s of skillsList.value) {
    const src = skillIdSource(s.name)
    stats[src] = (stats[src] || 0) + 1
  }
  return stats
})

function skillIdSource(name: string): string {
  const n = name.toLowerCase()
  if (n.startsWith('azure') || n.startsWith('entra') || n.startsWith('airunway') || n.startsWith('appinsights') || n.startsWith('microsoft')) return 'azure'
  if (n.includes('trae') || n === 'aihot' || n === 'defuddle' || n === 'shadcn' || n === 'figma') return 'trae'
  if (n.startsWith('deepseek') || n === 'delegate' || n === 'feishu') return 'deepseek'
  if (n === 'skill-creator' || n === 'skill-tester') return 'codearts'
  return 'claude'
}

function skillSourceLabel(src: string): string {
  const map: Record<string, string> = {
    builtin: '内置',
    claude: 'Claude',
    trae: 'Trae',
    azure: 'Azure',
    deepseek: 'DeepSeek',
    codearts: 'CodeArts',
  }
  return map[src] || src
}

const filteredSkills = computed(() => {
  let list = skillsList.value
  if (skillCategoryFilter.value) {
    list = list.filter(s => s.category === skillCategoryFilter.value)
  }
  if (skillSourceFilter.value) {
    const src = skillSourceFilter.value
    if (src === 'builtin') {
      list = list.filter(s => s.is_builtin)
    } else {
      list = list.filter(s => !s.is_builtin && skillIdSource(s.name) === src)
    }
  }
  if (skillSearchText.value.trim()) {
    const q = skillSearchText.value.trim().toLowerCase()
    list = list.filter(s =>
      s.display_name.toLowerCase().includes(q) ||
      s.name.toLowerCase().includes(q) ||
      s.description.toLowerCase().includes(q) ||
      (s.trigger_keywords || []).some(kw => kw.toLowerCase().includes(q))
    )
  }
  return list
})

const skillPage = ref(1)
const SKILL_PAGE_SIZE = 18
const paginatedSkills = computed(() => {
  const start = (skillPage.value - 1) * SKILL_PAGE_SIZE
  return filteredSkills.value.slice(start, start + SKILL_PAGE_SIZE)
})

watch([skillSearchText, skillCategoryFilter, skillSourceFilter], () => {
  skillPage.value = 1
})

async function loadSkills() {
  loadingSkills.value = true
  try {
    skillsList.value = await api.fetchSkills()
  } catch {
    skillsList.value = []
  } finally {
    loadingSkills.value = false
  }
}

async function showSkillDetail(name: string) {
  try {
    skillDetail.value = await api.fetchSkillDetail(name)
    skillDetailVisible.value = true
  } catch {
    ElMessage.error('获取技能详情失败')
  }
}

function skillCategoryType(cat: string): '' | 'success' | 'warning' | 'info' | 'danger' {
  const map: Record<string, '' | 'success' | 'warning' | 'info' | 'danger'> = {
    code: '',
    writing: 'success',
    analysis: 'warning',
    ai: 'danger',
    design: 'info',
    project: 'warning',
    meta: 'info',
    cloud: '',
    security: 'danger',
    integration: 'info',
  }
  return map[cat] || 'info'
}

function skillCategoryLabel(cat: string): string {
  const map: Record<string, string> = {
    code: '代码',
    writing: '写作',
    analysis: '分析',
    ai: 'AI',
    design: '设计',
    project: '项目',
    meta: '元技能',
    cloud: '云服务',
    security: '安全',
    integration: '集成',
    general: '通用',
  }
  return map[cat] || cat
}

// ---- 技能 CRUD ----
const skillDialogVisible = ref(false)
const skillDialogEditing = ref(false)
const savingSkill = ref(false)
const skillForm = ref({
  name: '',
  display_name: '',
  description: '',
  category: 'general',
  priority: 5,
  trigger_keywords_str: '',
  trigger_patterns_str: '',
  agent_types_str: '',
  system_prompt_template: '',
})

function openSkillDialog(skill?: any) {
  if (skill) {
    skillDialogEditing.value = true
    skillForm.value = {
      name: skill.name,
      display_name: skill.display_name,
      description: skill.description,
      category: skill.category || 'general',
      priority: skill.priority || 5,
      trigger_keywords_str: (skill.trigger_keywords || []).join(', '),
      trigger_patterns_str: (skill.trigger_patterns || []).join('\n'),
      agent_types_str: (skill.agent_types || []).join(', '),
      system_prompt_template: skill.system_prompt_template || '',
    }
  } else {
    skillDialogEditing.value = false
    skillForm.value = {
      name: '',
      display_name: '',
      description: '',
      category: 'general',
      priority: 5,
      trigger_keywords_str: '',
      trigger_patterns_str: '',
      agent_types_str: '',
      system_prompt_template: '',
    }
  }
  skillDialogVisible.value = true
}

async function handleSaveSkill() {
  if (!skillForm.value.name.trim() || !skillForm.value.display_name.trim() || !skillForm.value.system_prompt_template.trim()) {
    ElMessage.warning('请填写技能名称、显示名称和提示模板')
    return
  }

  savingSkill.value = true
  try {
    const payload = {
      name: skillForm.value.name.trim(),
      display_name: skillForm.value.display_name.trim(),
      description: skillForm.value.description.trim(),
      category: skillForm.value.category,
      priority: skillForm.value.priority,
      trigger_keywords: skillForm.value.trigger_keywords_str.split(',').map(s => s.trim()).filter(Boolean),
      trigger_patterns: skillForm.value.trigger_patterns_str.split('\n').map(s => s.trim()).filter(Boolean),
      agent_types: skillForm.value.agent_types_str.split(',').map(s => s.trim()).filter(Boolean),
      system_prompt_template: skillForm.value.system_prompt_template,
    }

    if (skillDialogEditing.value) {
      await api.updateSkill(skillForm.value.name, payload)
      ElMessage.success('技能已更新')
    } else {
      await api.createSkill(payload)
      ElMessage.success('技能已创建')
    }
    skillDialogVisible.value = false
    await loadSkills()
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '操作失败')
  } finally {
    savingSkill.value = false
  }
}

async function handleDeleteSkill(skill: any) {
  if (skill.is_builtin) {
    ElMessage.warning('内置技能不允许删除')
    return
  }
  try {
    await ElMessageBox.confirm(`确定删除技能 "${skill.display_name}"？`, '确认删除', {
      confirmButtonText: '删除',
      cancelButtonText: '取消',
      type: 'warning',
    })
    await api.deleteSkill(skill.name)
    ElMessage.success('技能已删除')
    await loadSkills()
  } catch {
    // 用户取消或删除失败
  }
}

async function handleImportSkills() {
  importingSkills.value = true
  try {
    const result = await http.post('/skills/import')
    const d = result.data
    ElMessage.success(`扫描 ${d.total_scanned} 个，导入 ${d.imported} 个外部技能`)
    await loadSkills()
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '导入失败')
  } finally {
    importingSkills.value = false
  }
}

function handleImportCommand(cmd: string) {
  if (cmd === 'local') {
    handleImportSkills()
  } else if (cmd === 'url') {
    importUrlDialogVisible.value = true
  }
}

async function handleImportFromUrl() {
  if (!importUrlSource.value.trim()) return
  importUrlLoading.value = true
  try {
    const d = await api.importSkillsFromUrl(importUrlSource.value.trim())
    ElMessage.success(`扫描 ${d.total_scanned} 个，导入 ${d.imported} 个技能`)
    importUrlDialogVisible.value = false
    importUrlSource.value = ''
    await loadSkills()
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '导入失败')
  } finally {
    importUrlLoading.value = false
  }
}

// ---- 知识库相关状态 ----
const knowledgeProjectPath = ref(settingsStore.defaultProjectPath || '')
const scanningProject = ref(false)
const scanResult = ref<any>(null)
const knowledgePanelVisible = ref(false)

// ---- 安全设置相关状态 ----
const dockerStatus = ref({
  available: false,
  error: '' as string | undefined,
})
const availableImages = ref<Array<{ id: string; name: string }>>([])
const agentPermissions = ref<any[]>([])
const loadingPermissions = ref(false)
const deletePatternsText = ref('')
const networkPatternsText = ref('')

// 加载安全设置数据
async function loadSecuritySettings() {
  try {
    const status = await getSandboxStatus()
    dockerStatus.value = {
      available: status.docker_available,
      error: status.docker_error,
    }
    agentPermissions.value = Object.values(status.agent_permissions)
  } catch {
    // sandbox API 不可用时静默降级
    dockerStatus.value = { available: false, error: '无法连接沙箱服务' }
    agentPermissions.value = []
  }

  try {
    const images = await getAvailableImages()
    availableImages.value = images.images || []
  } catch {
    // 镜像列表不可用时静默降级
    availableImages.value = []
  }

  deletePatternsText.value = settingsStore.sandbox.blockDeletePatterns.join('\n')
  networkPatternsText.value = settingsStore.sandbox.blockNetworkPatterns.join('\n')
}

// 加载 Agent 权限配置
async function loadAgentPermissions() {
  loadingPermissions.value = true
  try {
    const status = await getSandboxStatus()
    agentPermissions.value = Object.values(status.agent_permissions)
    ElMessage.success('已刷新 Agent 权限配置')
  } catch (error) {
    console.error('加载 Agent 权限失败:', error)
    ElMessage.error('刷新失败')
  } finally {
    loadingPermissions.value = false
  }
}

// 重置 Agent 权限
async function resetAgentPermission(agentType: string) {
  try {
    await ElMessageBox.confirm(
      `确定要重置 Agent "${agentType}" 的权限配置吗？`,
      '重置权限',
      { type: 'warning' }
    )
    await resetSandboxAgentConfig(agentType)
    await loadAgentPermissions()
    ElMessage.success('已重置')
  } catch (error) {
    if (error !== 'cancel') {
      console.error('重置失败:', error)
      ElMessage.error('重置失败')
    }
  }
}

// 更新删除操作拦截规则
function updateDeletePatterns() {
  settingsStore.sandbox.blockDeletePatterns = deletePatternsText.value
    .split('\n')
    .map(p => p.trim())
    .filter(p => p.length > 0)
}

// 更新网络操作拦截规则
function updateNetworkPatterns() {
  settingsStore.sandbox.blockNetworkPatterns = networkPatternsText.value
    .split('\n')
    .map(p => p.trim())
    .filter(p => p.length > 0)
}

// 获取权限标签类型
function getPermissionTagType(value: number): '' | 'success' | 'warning' | 'danger' {
  if (value === 1) return 'success'
  if (value === 2) return 'warning'
  if (value === 3) return 'danger'
  return ''
}

// 初始化安全设置
loadSecuritySettings()

// ---- 粒度滑块标记 ----
const granularityMarks = {
  1: '1',
  2: '2',
  3: '3',
  4: '4',
  5: '5',
}

// ---- 部署目标弹窗 ----
const deployDialogVisible = ref(false)
const editingDeployTarget = ref<DeployTarget | null>(null)

const deployForm = reactive({
  name: '',
  platform: '',
  apiKey: '',
  defaultParamsStr: '{}',
})

function openAddDeployDialog() {
  editingDeployTarget.value = null
  deployForm.name = ''
  deployForm.platform = ''
  deployForm.apiKey = ''
  deployForm.defaultParamsStr = '{}'
  deployDialogVisible.value = true
}

function openEditDeployDialog(target: DeployTarget) {
  editingDeployTarget.value = target
  deployForm.name = target.name
  deployForm.platform = target.platform
  deployForm.apiKey = target.apiKey
  deployForm.defaultParamsStr = JSON.stringify(target.defaultParams, null, 2)
  deployDialogVisible.value = true
}

function deployPlatformTagType(platform: string): '' | 'success' | 'warning' | 'info' | 'danger' {
  const map: Record<string, '' | 'success' | 'warning' | 'info' | 'danger'> = {
    'Vercel': '',
    'Railway': 'warning',
    '自定义': 'info',
  }
  return map[platform] || 'info'
}

function confirmDeployTarget() {
  let defaultParams: Record<string, string> = {}
  try {
    defaultParams = JSON.parse(deployForm.defaultParamsStr)
  } catch {
    ElMessage.warning('默认参数 JSON 格式不正确，将使用空对象')
  }

  if (editingDeployTarget.value) {
    settingsStore.updateDeployTarget(editingDeployTarget.value.id, {
      name: deployForm.name.trim(),
      platform: deployForm.platform,
      apiKey: deployForm.apiKey,
      defaultParams,
    })
    ElMessage.success('部署目标已更新')
  } else {
    const target: DeployTarget = {
      id: `deploy_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`,
      name: deployForm.name.trim(),
      platform: deployForm.platform,
      apiKey: deployForm.apiKey,
      defaultParams,
    }
    settingsStore.addDeployTarget(target)
    ElMessage.success('部署目标已添加')
  }
  deployDialogVisible.value = false
}

// ---- 知识库相关函数 ----
async function handleScanProject() {
  if (!knowledgeProjectPath.value.trim()) {
    ElMessage.warning('请输入项目路径')
    return
  }

  scanningProject.value = true

  try {
    const response = await fetch('/api/knowledge/scan', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ project_path: knowledgeProjectPath.value.trim() })
    })

    if (response.ok) {
      scanResult.value = await response.json()
      ElMessage.success('项目扫描成功')
      knowledgePanelVisible.value = true
      // 扫描成功后自动保存为默认项目路径
      settingsStore.setDefaultProjectPath(knowledgeProjectPath.value.trim())
    } else {
      const error = await response.json()
      ElMessage.error(error.detail || '扫描失败')
    }
  } catch (error) {
    console.error('扫描失败:', error)
    ElMessage.error('扫描失败，请检查路径是否正确')
  } finally {
    scanningProject.value = false
  }
}

function handleOpenKnowledgePanel() {
  if (!knowledgeProjectPath.value.trim()) {
    ElMessage.warning('请输入项目路径')
    return
  }
  knowledgePanelVisible.value = true
}

function handleSetDefaultProject() {
  if (!knowledgeProjectPath.value.trim()) {
    ElMessage.warning('请输入项目路径')
    return
  }
  settingsStore.setDefaultProjectPath(knowledgeProjectPath.value.trim())
  ElMessage.success('已设定为默认工作环境')
}

function formatArchitecture(architecture: string): string {
  const map: Record<string, string> = {
    monolith: '单体应用',
    microservices: '微服务',
    serverless: '无服务器',
    modular: '模块化'
  }
  return map[architecture] || architecture
}

// ---- 项目设置 ----
const projectPath = ref('')
const newProjectPath = ref('')
const scanning = ref(false)
const projectInfo = ref<any>(null)

async function loadProjectPath() {
  try {
    const res = await http.get('/settings/project-path')
    projectPath.value = res.data.project_path
    newProjectPath.value = res.data.project_path
  } catch (e) {
    console.error('加载项目路径失败', e)
  }
}

async function refreshProjectPath() {
  await loadProjectPath()
  ElMessage.success('已刷新')
}

async function updateProjectPath() {
  if (!newProjectPath.value.trim()) {
    ElMessage.warning('请输入项目路径')
    return
  }
  try {
    await http.put('/settings/project-path', { project_path: newProjectPath.value })
    projectPath.value = newProjectPath.value
    ElMessage.success('项目路径已更新')
  } catch (e: any) {
    ElMessage.error(e.response?.data?.detail || '更新失败')
  }
}

async function scanCurrentProject() {
  if (!projectPath.value) {
    ElMessage.warning('请先设置项目路径')
    return
  }
  scanning.value = true
  try {
    const res = await http.post('/knowledge/scan', { project_path: projectPath.value })
    projectInfo.value = res.data
    ElMessage.success('项目扫描完成')
  } catch (e: any) {
    ElMessage.error(e.response?.data?.detail || '扫描失败')
  } finally {
    scanning.value = false
  }
}

async function loadProjectInfo() {
  if (!projectPath.value) return
  try {
    const res = await http.get(`/knowledge/${projectPath.value}`)
    if (res.data && res.data.project_context) {
      projectInfo.value = res.data.project_context
    }
  } catch {
    // 静默失败
  }
}

// 组件挂载时初始化
onMounted(() => {
  loadSecuritySettings()
  loadModelServices()
  loadSkills()
  loadProjectPath()
})
</script>

<style scoped>
.settings-page {
  max-width: 960px;
  margin: 0 auto;
}

.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
}

.page-header h3 {
  margin: 0;
  font-size: 18px;
  font-weight: 600;
}

/* ===== Tabs ===== */
.settings-tabs {
  border-radius: 8px;
  overflow: hidden;
}

.settings-tabs :deep(.el-tabs__content) {
  padding: 20px 24px;
  min-height: 420px;
}

.tab-label {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.tab-content {
  max-width: 720px;
}

/* ===== Section Header ===== */
.section-header {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 16px;
}

.section-title {
  font-size: 15px;
  font-weight: 600;
  color: var(--el-text-color-primary);
}

/* ===== Empty ===== */
.empty-block {
  padding: 24px 0;
  text-align: center;
}

/* ===== Setting Items ===== */
.setting-item {
  padding: 4px 0;
}

.setting-label {
  font-size: 14px;
  font-weight: 500;
  color: var(--el-text-color-primary);
  margin-bottom: 10px;
}

.setting-control {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 6px;
}

.setting-control-row {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
  margin-bottom: 6px;
}

.switch-label {
  font-size: 13px;
  color: var(--el-text-color-regular);
}

.unit-label {
  font-size: 13px;
  color: var(--el-text-color-regular);
  margin-left: 4px;
}

.setting-desc {
  font-size: 12px;
  color: var(--el-text-color-placeholder);
  line-height: 1.6;
  margin-top: 2px;
}

/* ===== Slider Hint ===== */
.slider-hint {
  display: flex;
  justify-content: space-between;
  width: 100%;
  margin-top: 2px;
  font-size: 12px;
  color: var(--el-text-color-placeholder);
}

/* ===== Sound Controls ===== */
.sound-controls {
  flex-direction: column;
  align-items: flex-start;
  gap: 8px;
}

.sound-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  width: 280px;
  font-size: 13px;
  color: var(--el-text-color-regular);
}

/* ===== Deploy Table ===== */
.deploy-table {
  margin-top: 4px;
}

/* ===== 知识库 Tab ===== */
.knowledge-tab-content {
  max-width: 900px;
}

.scan-result {
  margin-top: 16px;
}

.result-header {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 16px;
}

.result-title {
  font-size: 15px;
  font-weight: 600;
  color: var(--el-text-color-primary);
}

.result-content {
  padding: 16px;
  background: var(--el-fill-color-light);
  border-radius: 8px;
}

.result-item {
  display: flex;
  align-items: flex-start;
  margin-bottom: 12px;
  gap: 12px;
}

.result-item:last-child {
  margin-bottom: 0;
}

.result-label {
  font-size: 13px;
  color: var(--el-text-color-secondary);
  min-width: 80px;
}

.result-value {
  font-size: 13px;
  color: var(--el-text-color-regular);
}

.tech-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.command-list {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.command-code {
  font-size: 12px;
  background: var(--el-fill-color);
  padding: 4px 8px;
  border-radius: 4px;
  color: var(--el-text-color-regular);
  font-family: monospace;
}

.knowledge-panel-wrapper {
  margin-top: 16px;
  max-height: 600px;
  overflow: auto;
}

/* ===== 安全设置 Tab ===== */
.security-tab-content {
  max-width: 800px;
}

.docker-status {
  padding: 12px 16px;
  border-radius: 8px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.docker-available {
  background: #DCFCE7;
  border: 1px solid #86EFAC;
}

.docker-unavailable {
  background: #FEF2F2;
  border: 1px solid #FECACA;
}

.docker-status .status-indicator {
  display: flex;
  align-items: center;
  gap: 8px;
}

.docker-status .status-text {
  font-weight: 500;
}

.status-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  display: inline-block;
}

.status-dot.status-online {
  background: var(--el-color-success);
}

.status-dot.status-offline {
  background: var(--el-color-danger);
}

.docker-error {
  font-size: 13px;
  color: var(--el-text-color-secondary);
  padding-left: 20px;
}

.agent-permissions-table {
  margin-top: 8px;
}

.agent-permissions-table .agent-type {
  font-weight: 500;
}

.agent-permissions-table .image-name {
  font-size: 12px;
  font-family: monospace;
  background: var(--el-fill-color);
  padding: 2px 6px;
  border-radius: 4px;
}

/* ===== Skills Tab ===== */
.skills-tab-content {
  max-width: 1000px;
}

/* Stats cards */
.skills-stats {
  display: flex;
  gap: 12px;
  margin-bottom: 20px;
  flex-wrap: wrap;
}

.stat-card {
  flex: 1;
  min-width: 100px;
  background: var(--el-fill-color-lighter);
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 8px;
  padding: 14px 16px;
  text-align: center;
}

.stat-card.stat-total {
  background: linear-gradient(135deg, rgba(64, 158, 255, 0.08), rgba(64, 158, 255, 0.03));
  border-color: rgba(64, 158, 255, 0.2);
}

.stat-num {
  font-size: 22px;
  font-weight: 700;
  color: var(--el-text-color-primary);
  line-height: 1.2;
}

.stat-label {
  font-size: 12px;
  color: var(--el-text-color-secondary);
  margin-top: 4px;
}

/* Toolbar */
.skills-toolbar {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 16px;
  flex-wrap: wrap;
}

.toolbar-spacer {
  flex: 1;
}

/* Card grid */
.skills-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
  gap: 14px;
}

.skill-card {
  background: var(--el-bg-color);
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 8px;
  padding: 16px;
  cursor: pointer;
  transition: all 0.2s;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.skill-card:hover {
  border-color: var(--el-color-primary-light-5);
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.06);
  transform: translateY(-1px);
}

.skill-card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.skill-card-name {
  font-size: 14px;
  font-weight: 600;
  color: var(--el-text-color-primary);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  flex: 1;
}

.skill-card-builtin {
  flex-shrink: 0;
}

.skill-card-desc {
  font-size: 12px;
  color: var(--el-text-color-secondary);
  line-height: 1.5;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  flex: 1;
}

.skill-card-footer {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.skill-card-cat {
  font-size: 11px;
}

.skill-card-priority {
  font-size: 11px;
  font-weight: 600;
  color: var(--el-color-primary);
}

.skill-card-usage {
  font-size: 11px;
  color: var(--el-text-color-placeholder);
  margin-left: auto;
}

.skills-empty {
  grid-column: 1 / -1;
  text-align: center;
  padding: 40px 0;
  color: var(--el-text-color-placeholder);
}

.skills-pagination {
  display: flex;
  justify-content: center;
  margin-top: 20px;
  padding-bottom: 4px;
}

.import-url-hint {
  font-size: 12px;
  color: var(--el-text-color-placeholder);
  margin-top: 4px;
  line-height: 1.4;
}

/* Skill detail dialog */
.skill-detail-content {
  max-height: 70vh;
  overflow-y: auto;
}

.detail-row {
  display: flex;
  align-items: flex-start;
  margin-bottom: 10px;
  gap: 12px;
}

.detail-label {
  font-size: 13px;
  font-weight: 500;
  color: var(--el-text-color-secondary);
  min-width: 90px;
  flex-shrink: 0;
}

.detail-section-label {
  font-size: 14px;
  font-weight: 600;
  color: var(--el-text-color-primary);
  margin-bottom: 8px;
}

.prompt-template-block {
  background: var(--el-fill-color);
  padding: 12px 16px;
  border-radius: 6px;
  font-size: 12px;
  line-height: 1.6;
  white-space: pre-wrap;
  word-break: break-all;
  max-height: 500px;
  overflow-y: auto;
  margin: 0;
  font-family: monospace;
}

.pattern-code {
  font-size: 11px;
  background: var(--el-fill-color);
  padding: 2px 6px;
  border-radius: 4px;
  font-family: monospace;
}

/* ===== Dark Mode ===== */
.app-dark .settings-page {
  background: var(--cn-paper);
  color: var(--cn-ink);
}

.app-dark .page-header h3 {
  color: var(--cn-ink);
}

.app-dark .setting-item {
  color: var(--cn-ink);
}

.app-dark .setting-label {
  color: var(--cn-ink);
}

.app-dark .setting-desc {
  color: var(--cn-ink-light);
}

.app-dark .docker-available {
  background: rgba(58, 138, 122, 0.15);
  border-color: rgba(58, 138, 122, 0.3);
}

.app-dark .docker-unavailable {
  background: rgba(194, 58, 43, 0.1);
  border-color: rgba(194, 58, 43, 0.2);
}

/* ===== 项目设置 ===== */
.project-info {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.info-row {
  display: flex;
  gap: 12px;
  font-size: 13px;
}

.info-label {
  font-weight: 500;
  color: var(--el-text-color-regular);
  min-width: 80px;
}

.empty-hint {
  color: var(--el-text-color-placeholder);
  font-size: 13px;
  padding: 12px 0;
}
</style>