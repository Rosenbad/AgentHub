import { describe, it, expect, beforeEach, vi } from 'vitest'
import { getNodeDefinition, getNodesByCategory, NODE_DEFINITIONS, CATEGORY_GROUPS, DEFAULT_NODE_POSITION } from '@/constants/workflowNodes'
import type { WfNodeCategory } from '@/constants/workflowNodes'

describe('workflowNodes constants', () => {
  it('should have at least one node definition per category', () => {
    const categories: WfNodeCategory[] = ['trigger', 'agent', 'tool', 'logic', 'end']
    for (const cat of categories) {
      const nodes = getNodesByCategory(cat)
      expect(nodes.length, `Category "${cat}" should have at least 1 node`).toBeGreaterThanOrEqual(1)
    }
  })

  it('should find node definition by type', () => {
    const trigger = getNodeDefinition('manualTrigger')
    expect(trigger).toBeDefined()
    expect(trigger!.category).toBe('trigger')
    expect(trigger!.type).toBe('manualTrigger')
  })

  it('should return undefined for unknown type', () => {
    const unknown = getNodeDefinition('nonExistentNodeType')
    expect(unknown).toBeUndefined()
  })

  it('should have consistent category groups with actual node categories', () => {
    const definedCategories = new Set(NODE_DEFINITIONS.map(n => n.category))
    const groupCategories = new Set(CATEGORY_GROUPS.map(g => g.category))
    expect(definedCategories).toEqual(groupCategories)
  })

  it('should have valid inputs/outputs for all nodes', () => {
    for (const node of NODE_DEFINITIONS) {
      expect(node.inputs).toBeGreaterThanOrEqual(0)
      expect(node.outputs).toBeGreaterThanOrEqual(0)
      expect(Number.isInteger(node.inputs)).toBe(true)
      expect(Number.isInteger(node.outputs)).toBe(true)
    }
  })

  it('should have unique type identifiers', () => {
    const types = NODE_DEFINITIONS.map(n => n.type)
    const uniqueTypes = new Set(types)
    expect(uniqueTypes.size).toBe(types.length)
  })

  it('should have valid default node position', () => {
    expect(DEFAULT_NODE_POSITION.x).toBeTypeOf('number')
    expect(DEFAULT_NODE_POSITION.y).toBeTypeOf('number')
  })

  it('trigger nodes should have 0 inputs', () => {
    const triggers = getNodesByCategory('trigger')
    for (const t of triggers) {
      expect(t.inputs, `Trigger "${t.type}" should have 0 inputs`).toBe(0)
    }
  })

  it('end nodes should have 0 outputs', () => {
    const endNodes = getNodesByCategory('end')
    for (const n of endNodes) {
      expect(n.outputs, `End node "${n.type}" should have 0 outputs`).toBe(0)
    }
  })

  it('all nodes should have required fields', () => {
    for (const node of NODE_DEFINITIONS) {
      expect(node.type).toBeTruthy()
      expect(node.category).toBeTruthy()
      expect(node.label).toBeTruthy()
      expect(node.icon).toBeTruthy()
      expect(node.description).toBeTruthy()
      expect(node.defaultLabel).toBeTruthy()
      expect(node.color).toBeTruthy()
    }
  })
})
