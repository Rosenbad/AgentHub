import { describe, it, expect } from 'vitest'
import { SLASH_COMMANDS, categoryLabels, type SlashCommandFull } from '@/constants/slashCommands'

describe('SlashCommands constants', () => {
  it('should have valid slash commands', () => {
    expect(SLASH_COMMANDS.length).toBeGreaterThan(0)
  })

  it('should have unique ids', () => {
    const ids = SLASH_COMMANDS.map(c => c.id)
    const uniqueIds = new Set(ids)
    expect(uniqueIds.size).toBe(ids.length)
  })

  it('should have unique names', () => {
    const names = SLASH_COMMANDS.map(c => c.name)
    const uniqueNames = new Set(names)
    expect(uniqueNames.size).toBe(names.length)
  })

  it('should have valid category for each command', () => {
    const validCategories = new Set(Object.keys(categoryLabels))
    for (const cmd of SLASH_COMMANDS) {
      expect(validCategories.has(cmd.category), `Command "${cmd.id}" has invalid category "${cmd.category}"`).toBe(true)
    }
  })

  it('should have non-empty description', () => {
    for (const cmd of SLASH_COMMANDS) {
      expect(cmd.description.length, `Command "${cmd.id}" should have description`).toBeGreaterThan(0)
    }
  })

  it('should have aliases as arrays', () => {
    for (const cmd of SLASH_COMMANDS) {
      expect(Array.isArray(cmd.aliases), `Command "${cmd.id}" aliases should be array`).toBe(true)
    }
  })

  it('commands with requiresArgs should have argsPrompt', () => {
    for (const cmd of SLASH_COMMANDS) {
      if (cmd.requiresArgs) {
        expect(cmd.argsPrompt, `Command "${cmd.id}" requires args but has no argsPrompt`).toBeDefined()
        expect(cmd.argsPrompt!.length, `Command "${cmd.id}" argsPrompt should not be empty`).toBeGreaterThan(0)
      }
    }
  })

  it('workflow commands should have pipelineMode or agents', () => {
    const workflowCmds = SLASH_COMMANDS.filter(c => c.category === 'workflow')
    for (const cmd of workflowCmds) {
      const hasPipelineMode = cmd.pipelineMode !== undefined
      const hasAgents = cmd.agents !== undefined && cmd.agents!.length > 0
      expect(hasPipelineMode || hasAgents, `Workflow command "${cmd.id}" should have pipelineMode or agents`).toBe(true)
    }
  })

  it('config commands should have executionMode', () => {
    const configCmds = SLASH_COMMANDS.filter(c => c.category === 'config')
    for (const cmd of configCmds) {
      expect(cmd.executionMode, `Config command "${cmd.id}" should have executionMode`).toBeDefined()
    }
  })

  it('no duplicate aliases across commands', () => {
    const allAliases: string[] = []
    for (const cmd of SLASH_COMMANDS) {
      allAliases.push(...cmd.aliases)
    }
    const uniqueAliases = new Set(allAliases)
    expect(uniqueAliases.size, `Aliases should be unique across commands`).toBe(allAliases.length)
  })
})
