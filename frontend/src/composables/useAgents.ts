import { ref, computed } from 'vue'
import type { AgentType, ExternalAgent, AgentStatsResponse, AgentModelBinding, ModelService } from '@/types'
import type { AgentCategory } from '@/constants/agentCategories'
import { AGENT_CATEGORIES } from '@/constants/agentCategories'
import * as api from '@/api'

export interface AgentGroupData {
  category: AgentCategory
  internal: AgentType
  external: ExternalAgent[]
}

export function useAgents() {
  // ===== State =====
  const internalAgents = ref<AgentType>({})
  const externalAgents = ref<ExternalAgent[]>([])
  const agentStats = ref<AgentStatsResponse | null>(null)
  const modelServices = ref<ModelService[]>([])
  const agentBindings = ref<AgentModelBinding[]>([])
  const loading = ref(false)
  const searchQuery = ref('')
  const categoryFilter = ref('')
  const typeFilter = ref<'all' | 'internal' | 'external'>('all')
  const sortBy = ref<'name' | 'calls' | 'created'>('name')
  const collapsedGroups = ref<Set<string>>(new Set())

  // ===== Computed =====

  const totalInternal = computed(() => Object.keys(internalAgents.value).length)
  const totalExternal = computed(() => externalAgents.value.length)
  const totalCalls = computed(() => agentStats.value?.total_calls ?? 0)
  const totalTokens = computed(() => agentStats.value?.total_tokens ?? 0)

  const groupedAgents = computed(() => {
    const groups: Record<string, AgentGroupData> = {}

    for (const cat of AGENT_CATEGORIES) {
      const internal: AgentType = {}
      for (const type of cat.agentTypes) {
        if (internalAgents.value[type]) {
          internal[type] = internalAgents.value[type]
        }
      }

      const external = externalAgents.value.filter(a =>
        a.skill_tags?.some(t => cat.matchTags.includes(t.toLowerCase()))
      )

      if (Object.keys(internal).length > 0 || external.length > 0) {
        groups[cat.key] = { category: cat, internal, external }
      }
    }
    return groups
  })

  const filteredGroups = computed(() => {
    const query = searchQuery.value.toLowerCase().trim()
    const result: Record<string, AgentGroupData> = {}

    for (const [key, group] of Object.entries(groupedAgents.value)) {
      // Type filter
      if (typeFilter.value === 'internal' && Object.keys(group.internal).length === 0) continue
      if (typeFilter.value === 'external' && group.external.length === 0) continue

      // Category filter
      if (categoryFilter.value && key !== categoryFilter.value) continue

      // Search filter
      if (query) {
        const matchInternal = Object.entries(group.internal).some(
          ([type, desc]) => type.includes(query) || desc.toLowerCase().includes(query)
        )
        const matchExternal = group.external.some(a =>
          a.name.toLowerCase().includes(query) ||
          a.description?.toLowerCase().includes(query) ||
          a.skill_tags?.some(t => t.toLowerCase().includes(query))
        )
        if (!matchInternal && !matchExternal) continue
      }

      result[key] = group
    }
    return result
  })

  const categoryOptions = computed(() => {
    return Object.entries(groupedAgents.value).map(([key, group]) => ({
      label: `${group.category.label} (${Object.keys(group.internal).length + group.external.length})`,
      value: key,
    }))
  })

  // ===== Actions =====

  async function loadAll() {
    loading.value = true
    try {
      const [intAgents, extAgents, stats, services, bindings] = await Promise.all([
        api.fetchAgents(),
        api.fetchExternalAgents().catch(() => []),
        api.fetchAgentStats().catch(() => null),
        api.fetchModelServices().catch(() => []),
        api.fetchAgentModelBindings().catch(() => []),
      ])
      internalAgents.value = intAgents
      externalAgents.value = extAgents
      agentStats.value = stats
      modelServices.value = services
      agentBindings.value = bindings
    } finally {
      loading.value = false
    }
  }

  async function refresh() {
    await loadAll()
  }

  function toggleGroup(key: string) {
    if (collapsedGroups.value.has(key)) {
      collapsedGroups.value.delete(key)
    } else {
      collapsedGroups.value.add(key)
    }
    // Persist to localStorage
    localStorage.setItem('agent-collapsed-groups', JSON.stringify([...collapsedGroups.value]))
  }

  function loadCollapsedState() {
    try {
      const saved = localStorage.getItem('agent-collapsed-groups')
      if (saved) {
        collapsedGroups.value = new Set(JSON.parse(saved))
      }
    } catch { /* ignore */ }
  }

  function getAgentStat(type: string) {
    return agentStats.value?.agents[type] ?? null
  }

  function getAgentBinding(type: string) {
    return agentBindings.value.find(b => b.agent_type === type) ?? null
  }

  function getModelServiceName(binding: AgentModelBinding | null) {
    if (!binding) return null
    return binding.model_service_name || modelServices.value.find(s => s.id === binding.model_service_id)?.display_name || null
  }

  return {
    // state
    internalAgents,
    externalAgents,
    agentStats,
    modelServices,
    agentBindings,
    loading,
    searchQuery,
    categoryFilter,
    typeFilter,
    sortBy,
    collapsedGroups,
    // computed
    totalInternal,
    totalExternal,
    totalCalls,
    totalTokens,
    groupedAgents,
    filteredGroups,
    categoryOptions,
    // actions
    loadAll,
    refresh,
    toggleGroup,
    loadCollapsedState,
    getAgentStat,
    getAgentBinding,
    getModelServiceName,
  }
}
