# AgentHub Bug 修复记录

## #001 深色模式 — 切换到 Agent 页面后整个应用变得特别黑

**状态**：已修复  
**日期**：2026-05-19  
**影响范围**：所有页面（深色模式下）  
**严重程度**：高  

### 现象

1. 开启深色模式后，切换到 Agent 管理页面，整个应用变得特别黑
2. 切换回其他页面后依然很黑，所有页面颜色都异常深
3. 反复调整 CSS 颜色值（从 `#1c1916` 到 `#484240`）均无效

### 根本原因

Vue 的 `:global()` 选择器在 scoped CSS 中的行为与预期不符。

项目中所有 Agent 组件的深色模式样式使用了 `:global(html.dark)` 模式：

```css
/* 源码 */
:global(html.dark) .agent-card {
  background: var(--cn-paper-dark) !important;
}
```

**预期编译结果**：
```css
html.dark .agent-card[data-v-xxx] {
  background: var(--cn-paper-dark) !important;
}
```

**实际编译结果**：
```css
html.dark {
  background: var(--cn-paper-dark) !important;
}
```

Vue 的 `:global()` 会将**整个复合选择器**标记为全局，导致 `.agent-card` 部分被丢弃。结果是所有组件的背景色、文字颜色等样式直接应用到了 `<html>` 元素上，而不是目标元素。

### 影响的文件（共 14 个）

**Agent 组件（10 个）**：
- `src/components/agents/AgentBindingTable.vue`
- `src/components/agents/AgentDetailDialog.vue`
- `src/components/agents/AddAgentDialog.vue`
- `src/components/agents/AgentGroup.vue`
- `src/components/agents/AgentSidebar.vue`
- `src/components/agents/AgentStatsRow.vue`
- `src/components/agents/ExternalAgentCard.vue`
- `src/components/agents/InternalAgentCard.vue`
- `src/components/agents/LlmConfigSection.vue`
- `src/components/agents/ModelServiceSection.vue`

**通用组件（4 个）**：
- `src/components/CommandPalette.vue`
- `src/components/MessageBubble.vue`
- `src/components/SessionSidebar.vue`
- `src/components/SlashCommandMenu.vue`

### 修复方案

将所有 `:global(html.dark)` 替换为 `.app-dark`：

```css
/* 修复前 */
:global(html.dark) .agent-card {
  background: var(--cn-paper-dark) !important;
}

/* 修复后 */
.app-dark .agent-card {
  background: var(--cn-paper-dark) !important;
}
```

`.app-dark` 是 `App.vue` 根元素 `<div class="app-shell">` 上的 class，Vue 会正确编译为：
```css
.app-dark .agent-card[data-v-xxx] {
  background: var(--cn-paper-dark) !important;
}
```

### 排查过程

1. 反复调整深色模式颜色值 → 无效（不是颜色值的问题）
2. 添加 Element Plus 组件级 CSS 变量覆盖 → 无效
3. 给所有 CSS 变量加 `!important` → 无效
4. 检查 Vite 编译输出，发现 `:global(html.dark)` 编译后丢失了目标选择器 → 定位到根因
5. 批量替换 `:global(html.dark)` 为 `.app-dark` → 修复

### 经验教训

- Vue 的 `:global()` 会影响**整个复合选择器**，不仅仅是包裹的部分
- 调试 CSS 问题时，应优先检查**编译后的 CSS 输出**，而不是源码
- `:global(html.dark) .class` 这种模式在 Vue scoped CSS 中不可靠，应使用父级 class 选择器（如 `.app-dark .class`）
