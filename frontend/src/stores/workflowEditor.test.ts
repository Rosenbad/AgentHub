import { describe, it, expect, beforeEach, vi } from 'vitest'
import { setActivePinia, createPinia } from 'pinia'
import { useWorkflowEditorStore } from '@/stores/workflowEditor'

// Mock @vue-flow/core Node and Edge types
vi.mock('@vue-flow/core', () => ({
  Node: class Node {},
  Edge: class Edge {},
  Connection: class Connection {},
}))

describe('WorkflowEditor Store', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
  })

  describe('initBlank', () => {
    it('should create a blank workflow with trigger and end nodes', () => {
      const store = useWorkflowEditorStore()
      store.initBlank()
      expect(store.nodes.length).toBeGreaterThanOrEqual(2)
      expect(store.edges.length).toBe(0)
      expect(store.undoStack.length).toBe(0)
      expect(store.redoStack.length).toBe(0)
      expect(store.selectedNodeId).toBeNull()
      expect(store.runStatus).toBe('ready')
      expect(store.isDirty).toBe(false)
    })

    it('should have a manualTrigger and end node', () => {
      const store = useWorkflowEditorStore()
      store.initBlank()
      const types = store.nodes.map(n => (n.data as any).type)
      expect(types).toContain('manualTrigger')
      expect(types).toContain('end')
    })
  })

  describe('addNode', () => {
    it('should add an agent node', () => {
      const store = useWorkflowEditorStore()
      store.initBlank()
      const prevCount = store.nodes.length
      store.addNode('codeGenAgent')
      expect(store.nodes.length).toBe(prevCount + 1)
    })

    it('should set node execution state to idle', () => {
      const store = useWorkflowEditorStore()
      store.addNode('codeGenAgent')
      const lastNode = store.nodes[store.nodes.length - 1]
      expect(store.nodeExecutionStates[lastNode.id]).toBe('idle')
    })

    it('should not add unknown node type', () => {
      const store = useWorkflowEditorStore()
      store.initBlank()
      const prevCount = store.nodes.length
      store.addNode('nonExistentType')
      expect(store.nodes.length).toBe(prevCount)
    })

    it('should respect custom position', () => {
      const store = useWorkflowEditorStore()
      store.addNode('codeGenAgent', { x: 100, y: 200 })
      const lastNode = store.nodes[store.nodes.length - 1]
      expect(lastNode.position).toEqual({ x: 100, y: 200 })
    })

    it('should use default position when not provided', () => {
      const store = useWorkflowEditorStore()
      store.addNode('codeGenAgent')
      const lastNode = store.nodes[store.nodes.length - 1]
      expect(lastNode.position.x).toBeTypeOf('number')
      expect(lastNode.position.y).toBeTypeOf('number')
    })
  })

  describe('removeNode', () => {
    it('should remove a node and its connected edges', () => {
      const store = useWorkflowEditorStore()
      store.initBlank()
      store.addNode('codeGenAgent')
      const agentNode = store.nodes.find(n => (n.data as any).type === 'codeGenAgent')!
      
      // Add an edge from trigger to agent
      const triggerNode = store.nodes.find(n => (n.data as any).type === 'manualTrigger')!
      store.addEdge({
        source: triggerNode.id,
        target: agentNode.id,
        sourceHandle: null,
        targetHandle: null,
      } as any)
      
      expect(store.edges.length).toBe(1)
      
      store.removeNode(agentNode.id)
      expect(store.nodes.find(n => n.id === agentNode.id)).toBeUndefined()
      expect(store.edges.length).toBe(0)
    })

    it('should clear selected node if removed', () => {
      const store = useWorkflowEditorStore()
      store.addNode('codeGenAgent')
      const agentNode = store.nodes[store.nodes.length - 1]
      store.selectNode(agentNode.id)
      expect(store.selectedNodeId).toBe(agentNode.id)
      store.removeNode(agentNode.id)
      expect(store.selectedNodeId).toBeNull()
    })
  })

  describe('selectNode', () => {
    it('should select a node', () => {
      const store = useWorkflowEditorStore()
      store.addNode('codeGenAgent')
      const node = store.nodes[0]
      store.selectNode(node.id)
      expect(store.selectedNodeId).toBe(node.id)
    })

    it('should deselect when null passed', () => {
      const store = useWorkflowEditorStore()
      store.addNode('codeGenAgent')
      const node = store.nodes[0]
      store.selectNode(node.id)
      store.selectNode(null)
      expect(store.selectedNodeId).toBeNull()
    })

    it('getSelectedNode should return the selected node', () => {
      const store = useWorkflowEditorStore()
      store.addNode('codeGenAgent')
      const node = store.nodes[0]
      store.selectNode(node.id)
      expect(store.getSelectedNode).toEqual(node)
    })
  })

  describe('updateNodeConfig', () => {
    it('should update node config partially', () => {
      const store = useWorkflowEditorStore()
      store.addNode('codeGenAgent')
      const node = store.nodes[store.nodes.length - 1]
      store.updateNodeConfig(node.id, { label: 'My Agent', model: 'gpt-4' })
      const data = store.nodes.find(n => n.id === node.id)!.data as any
      expect(data.config.label).toBe('My Agent')
      expect(data.config.model).toBe('gpt-4')
    })

    it('should not modify non-updated config fields', () => {
      const store = useWorkflowEditorStore()
      store.addNode('codeGenAgent')
      const node = store.nodes[store.nodes.length - 1]
      store.updateNodeConfig(node.id, { model: 'gpt-4' })
      const data = store.nodes.find(n => n.id === node.id)!.data as any
      expect(data.config.label).toBe('代码生成')
    })

    it('should handle non-existent node gracefully', () => {
      const store = useWorkflowEditorStore()
      expect(() => store.updateNodeConfig('nonexistent', { label: 'test' })).not.toThrow()
    })
  })

  describe('updateNodePosition', () => {
    it('should update node position', () => {
      const store = useWorkflowEditorStore()
      store.addNode('codeGenAgent')
      const node = store.nodes[store.nodes.length - 1]
      store.updateNodePosition(node.id, { x: 500, y: 600 })
      const updated = store.nodes.find(n => n.id === node.id)!
      expect(updated.position).toEqual({ x: 500, y: 600 })
    })
  })

  describe('addEdge', () => {
    it('should add an edge', () => {
      const store = useWorkflowEditorStore()
      store.initBlank()
      const trigger = store.nodes[0]
      const end = store.nodes[1]
      store.addEdge({
        source: trigger.id,
        target: end.id,
        sourceHandle: null,
        targetHandle: null,
      } as any)
      expect(store.edges.length).toBe(1)
      expect(store.edges[0].source).toBe(trigger.id)
      expect(store.edges[0].target).toBe(end.id)
    })
  })

  describe('removeEdge', () => {
    it('should remove an edge by id', () => {
      const store = useWorkflowEditorStore()
      store.initBlank()
      const trigger = store.nodes[0]
      const end = store.nodes[1]
      store.addEdge({
        source: trigger.id,
        target: end.id,
        sourceHandle: null,
        targetHandle: null,
      } as any)
      const edgeId = store.edges[0].id
      store.removeEdge(edgeId)
      expect(store.edges.length).toBe(0)
    })
  })

  describe('undo/redo', () => {
    it('should undo and redo node additions', () => {
      const store = useWorkflowEditorStore()
      store.initBlank()
      // initBlank clears undoStack, so we need to manually verify undo behavior
      // After initBlank (2 nodes), addNode pushes a snapshot AFTER adding the node
      // So undoStack has 1 entry with 3 nodes. Undo restores that snapshot.
      // To properly test undo, we need at least 2 addNode calls
      store.addNode('codeGenAgent') // 3 nodes, undoStack has [3-node snapshot]
      store.addNode('deployAgent')  // 4 nodes, undoStack has [3-node, 4-node snapshot]
      expect(store.nodes.length).toBe(4)
      expect(store.canUndo).toBe(true)
      
      store.undo() // restores to 3-node snapshot
      expect(store.nodes.length).toBe(3)
      expect(store.canRedo).toBe(true)
      
      store.redo() // restores to 4-node snapshot
      expect(store.nodes.length).toBe(4)
    })

    it('should not undo when stack is empty', () => {
      const store = useWorkflowEditorStore()
      store.initBlank() // clears undo stack at end
      expect(store.canUndo).toBe(false)
      // Should not throw
      store.undo()
    })

    it('should not redo when stack is empty', () => {
      const store = useWorkflowEditorStore()
      store.initBlank()
      expect(store.canRedo).toBe(false)
      store.redo()
    })
  })

  describe('execution states', () => {
    it('should set node execution state', () => {
      const store = useWorkflowEditorStore()
      store.addNode('codeGenAgent')
      const node = store.nodes[store.nodes.length - 1]
      store.setNodeExecutionState(node.id, 'running')
      expect(store.nodeExecutionStates[node.id]).toBe('running')
    })

    it('should set run status', () => {
      const store = useWorkflowEditorStore()
      store.setRunStatus('running')
      expect(store.runStatus).toBe('running')
    })

    it('should reset execution states', () => {
      const store = useWorkflowEditorStore()
      store.addNode('codeGenAgent')
      const node = store.nodes[store.nodes.length - 1]
      store.setNodeExecutionState(node.id, 'running')
      store.setRunStatus('failed')
      store.resetExecution()
      expect(store.nodeExecutionStates[node.id]).toBe('idle')
      expect(store.runStatus).toBe('ready')
    })
  })

  describe('debug mode', () => {
    it('should toggle debug mode', () => {
      const store = useWorkflowEditorStore()
      expect(store.debugMode).toBe(false)
      store.toggleDebugMode()
      expect(store.debugMode).toBe(true)
      store.toggleDebugMode()
      expect(store.debugMode).toBe(false)
    })

    it('should set and clear breakpoints', () => {
      const store = useWorkflowEditorStore()
      store.addNode('codeGenAgent')
      const node = store.nodes[store.nodes.length - 1]
      store.setBreakpoint(node.id)
      expect(store.debugBreakpoints.has(node.id)).toBe(true)
      store.setBreakpoint(node.id) // toggle off
      expect(store.debugBreakpoints.has(node.id)).toBe(false)
    })

    it('should clear breakpoints when leaving debug mode', () => {
      const store = useWorkflowEditorStore()
      store.addNode('codeGenAgent')
      const node = store.nodes[store.nodes.length - 1]
      store.toggleDebugMode() // enter debug mode
      store.setBreakpoint(node.id)
      expect(store.debugBreakpoints.has(node.id)).toBe(true)
      store.toggleDebugMode() // leave debug mode
      expect(store.debugBreakpoints.size).toBe(0)
    })
  })

  describe('toDag', () => {
    it('should convert nodes and edges to DAG format', () => {
      const store = useWorkflowEditorStore()
      store.initBlank()
      const dag = store.toDag()
      expect(dag.nodes.length).toBe(store.nodes.length)
      expect(dag.edges.length).toBe(store.edges.length)
      // Each dag node should have id, type, config
      for (const n of dag.nodes) {
        expect(n).toHaveProperty('id')
        expect(n).toHaveProperty('type')
        expect(n).toHaveProperty('config')
      }
    })
  })

  describe('saveDraft / publish', () => {
    it('should increment draft version on save', () => {
      const store = useWorkflowEditorStore()
      store.initBlank()
      const prevVersion = store.draftVersion
      store.saveDraft()
      expect(store.draftVersion).toBe(prevVersion + 1)
      expect(store.isDirty).toBe(false)
    })

    it('should mark as published', () => {
      const store = useWorkflowEditorStore()
      store.initBlank()
      store.publish()
      expect(store.isPublished).toBe(true)
      expect(store.publishedVersion).toBe(store.draftVersion)
    })
  })

  describe('getEdgeLabel', () => {
    it('should return branch label for logic nodes', () => {
      const store = useWorkflowEditorStore()
      store.addNode('condition')
      const condNode = store.nodes[store.nodes.length - 1]
      store.addNode('codeGenAgent')
      const agentNode = store.nodes[store.nodes.length - 1]
      
      // Set up branches
      store.updateNodeConfig(condNode.id, {
        branches: [{ label: 'Yes', expression: 'x > 0', targetNodeId: agentNode.id }],
      })
      
      const label = store.getEdgeLabel(condNode.id, agentNode.id)
      expect(label).toBe('Yes')
    })

    it('should return empty string for non-branch nodes', () => {
      const store = useWorkflowEditorStore()
      store.addNode('codeGenAgent')
      store.addNode('codeReviewAgent')
      const node1 = store.nodes[store.nodes.length - 2]
      const node2 = store.nodes[store.nodes.length - 1]
      
      const label = store.getEdgeLabel(node1.id, node2.id)
      expect(label).toBe('')
    })

    it('should return empty string for non-existent source', () => {
      const store = useWorkflowEditorStore()
      const label = store.getEdgeLabel('nonexistent', 'any')
      expect(label).toBe('')
    })
  })
})
