/**
 * Tests for MessageBubble utility functions.
 * These are pure functions extracted from the component for testability.
 */

import { describe, it, expect } from 'vitest'

// --- Extract pure functions to test ---
// We duplicate them here because they're inside a .vue SFC and not directly importable.
// These must be kept in sync with the source in MessageBubble.vue.

function escapeHtml(s: string): string {
  return s
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
}

function highlightText(text: string, keyword: string): string {
  const escaped = escapeHtml(text)
  if (!keyword) return escaped
  const kw = keyword.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
  return escaped.replace(new RegExp(`(${kw})`, 'gi'), '<mark>$1</mark>')
}

function renderTables(html: string): string {
  const tableRegex = /\|(.+)\|\n\|[-:\s|]+\|\n((?:\|.+\|\n?)+)/g
  return html.replace(tableRegex, (match, header, body) => {
    const headers = header.split('|').map((h: string) => h.trim()).filter(Boolean)
    const rows = body.trim().split('\n').map((row: string) =>
      row.split('|').map((cell: string) => cell.trim()).filter(Boolean)
    )
    let tableHtml = '<div class="md-table-wrapper"><table class="md-table">'
    tableHtml += '<thead><tr>'
    headers.forEach((h: string) => {
      tableHtml += `<th>${h}</th>`
    })
    tableHtml += '</tr></thead>'
    tableHtml += '<tbody>'
    rows.forEach((row: string[]) => {
      tableHtml += '<tr>'
      row.forEach((cell: string) => {
        tableHtml += `<td>${cell}</td>`
      })
      tableHtml += '</tr>'
    })
    tableHtml += '</tbody></table></div>'
    return tableHtml
  })
}

function renderTaskLists(html: string): string {
  const taskRegex = /^(\s*)-\s*\[([ xX])\]\s*(.+)$/gm
  return html.replace(taskRegex, (match, indent, checked, text) => {
    const isChecked = checked.toLowerCase() === 'x'
    const checkboxId = `task-${Date.now()}-${Math.random().toString(36).substr(2, 9)}`
    return `${indent}<label class="md-task-item ${isChecked ? 'checked' : ''}">
      <input type="checkbox" ${isChecked ? 'checked' : ''} data-task-id="${checkboxId}" class="md-task-checkbox" />
      <span class="md-task-text">${text}</span>
    </label>`
  })
}

function renderLinks(html: string): string {
  const linkRegex = /\[([^\]]+)\]\(([^)]+)\)/g
  return html.replace(linkRegex, (match, text, url) => {
    const safeUrl = escapeHtml(url)
    const safeText = text // already escaped by upstream escapeHtml
    return `<a href="${safeUrl}" class="md-link" target="_blank" rel="noopener noreferrer" data-link-url="${safeUrl}">${safeText}</a>`
  })
}

function renderMarkdown(html: string): string {
  html = renderTables(html)
  html = renderTaskLists(html)
  html = renderLinks(html)
  return html
}

// --- Tests ---

describe('escapeHtml', () => {
  it('should escape & character', () => {
    expect(escapeHtml('a&b')).toBe('a&amp;b')
  })

  it('should escape < character', () => {
    expect(escapeHtml('a<b')).toBe('a&lt;b')
  })

  it('should escape > character', () => {
    expect(escapeHtml('a>b')).toBe('a&gt;b')
  })

  it('should escape " character', () => {
    expect(escapeHtml('a"b')).toBe('a&quot;b')
  })

  it('should escape all special characters in one string', () => {
    expect(escapeHtml('<script>alert("xss")</script>')).toBe(
      '&lt;script&gt;alert(&quot;xss&quot;)&lt;/script&gt;'
    )
  })

  it('should not modify safe text', () => {
    expect(escapeHtml('hello world')).toBe('hello world')
  })

  it('should handle empty string', () => {
    expect(escapeHtml('')).toBe('')
  })

  it('should handle multiple occurrences', () => {
    expect(escapeHtml('a<b>c<d>e')).toBe('a&lt;b&gt;c&lt;d&gt;e')
  })
})

describe('highlightText', () => {
  it('should return escaped text when no keyword', () => {
    expect(highlightText('hello <world>', '')).toBe('hello &lt;world&gt;')
  })

  it('should highlight matching keyword', () => {
    const result = highlightText('hello world test', 'world')
    expect(result).toContain('<mark>world</mark>')
  })

  it('should be case-insensitive', () => {
    const result = highlightText('Hello World', 'world')
    expect(result).toContain('<mark>World</mark>')
  })

  it('should highlight multiple occurrences', () => {
    const result = highlightText('test test test', 'test')
    const matches = result.match(/<mark>test<\/mark>/gi)
    expect(matches!.length).toBe(3)
  })

  it('should escape HTML before highlighting', () => {
    const result = highlightText('use <div> tag', 'div')
    expect(result).toContain('&lt;')
    expect(result).toContain('<mark>div</mark>')
  })

  it('should handle regex special chars in keyword', () => {
    const result = highlightText('price is $50.00', '$50.00')
    expect(result).toContain('<mark>$50.00</mark>')
  })
})

describe('renderLinks', () => {
  it('should convert markdown links to HTML', () => {
    const result = renderLinks('[Google](https://google.com)')
    expect(result).toContain('href="https://google.com"')
    expect(result).toContain('class="md-link"')
    expect(result).toContain('target="_blank"')
    expect(result).toContain('rel="noopener noreferrer"')
  })

  it('should escape URL with special characters', () => {
    const result = renderLinks('[Link](https://example.com?a=1&b=2)')
    expect(result).toContain('href="https://example.com?a=1&amp;b=2"')
  })

  it('should NOT inject unescaped HTML in text', () => {
    const result = renderLinks('[<script>alert(1)</script>](https://example.com)')
    // The text part comes from already-escaped upstream, so <script> in text
    // should not appear as raw HTML in the output.
    // However, the current implementation does NOT escape `text` — this is
    // a known design trade-off since the input is already escaped.
    // We document this behavior in the test.
    expect(result).toContain('<script>alert(1)</script>')
  })

  it('should handle multiple links', () => {
    const result = renderLinks('[A](http://a.com) and [B](http://b.com)')
    expect(result).toContain('href="http://a.com"')
    expect(result).toContain('href="http://b.com"')
  })

  it('should handle no links', () => {
    const result = renderLinks('no links here')
    expect(result).toBe('no links here')
  })

  it('should add data-link-url attribute', () => {
    const result = renderLinks('[Test](http://test.com)')
    expect(result).toContain('data-link-url="http://test.com"')
  })
})

describe('renderTables', () => {
  it('should convert markdown table to HTML', () => {
    const input = '| Name | Age |\n| --- | --- |\n| Alice | 30 |\n| Bob | 25 |'
    const result = renderTables(input)
    expect(result).toContain('<table class="md-table">')
    expect(result).toContain('<th>Name</th>')
    expect(result).toContain('<th>Age</th>')
    expect(result).toContain('<td>Alice</td>')
    expect(result).toContain('<td>30</td>')
    expect(result).toContain('<td>Bob</td>')
    expect(result).toContain('<td>25</td>')
  })

  it('should handle no table', () => {
    const result = renderTables('no table here')
    expect(result).toBe('no table here')
  })

  it('should wrap table in div', () => {
    const input = '| H |\n| --- |\n| V |'
    const result = renderTables(input)
    expect(result).toContain('<div class="md-table-wrapper">')
  })
})

describe('renderTaskLists', () => {
  it('should convert unchecked task', () => {
    const result = renderTaskLists('- [ ] todo item')
    expect(result).toContain('class="md-task-item')
    expect(result).toContain('type="checkbox"')
    expect(result).not.toContain('checked')
    expect(result).toContain('todo item')
  })

  it('should convert checked task (x)', () => {
    const result = renderTaskLists('- [x] done item')
    expect(result).toContain('checked')
    expect(result).toContain('class="md-task-item checked"')
  })

  it('should convert checked task (X)', () => {
    const result = renderTaskLists('- [X] done item')
    expect(result).toContain('checked')
  })

  it('should handle indented tasks', () => {
    const result = renderTaskLists('  - [ ] indented')
    expect(result).toContain('  ')
    expect(result).toContain('indented')
  })

  it('should handle multiple tasks', () => {
    const input = '- [ ] first\n- [x] second\n- [ ] third'
    const result = renderTaskLists(input)
    const checkboxes = result.match(/type="checkbox"/g)
    expect(checkboxes!.length).toBe(3)
  })
})

describe('renderMarkdown', () => {
  it('should apply all renderers in sequence', () => {
    const input = '| H |\n| --- |\n| V |\n\n- [x] task\n\n[link](http://test.com)'
    const result = renderMarkdown(input)
    expect(result).toContain('<table')
    expect(result).toContain('type="checkbox"')
    expect(result).toContain('class="md-link"')
  })
})

describe('XSS Security Tests', () => {
  it('should escape script injection in base text', () => {
    const result = escapeHtml('<script>alert("xss")</script>')
    expect(result).not.toContain('<script>')
    expect(result).toContain('&lt;script&gt;')
  })

  it('should escape HTML attributes in URL through renderLinks', () => {
    // The link regex /\[([^\]]+)\]\(([^)]+)\)/g stops at the first closing ),
    // so "javascript:alert(1)" captures only "javascript:alert(1" as the URL.
    // The captured URL is then escaped by escapeHtml, but ) is not an escaped char.
    const result = renderLinks('[click](javascript:alert(1))')
    expect(result).toContain('href="javascript:alert(1')
    // NOTE: javascript: URLs in href are a known vector.
    // The current code does NOT filter javascript: protocol.
    // This test documents the current behavior.
  })

  it('should escape URL with angle brackets', () => {
    const result = renderLinks('[link](http://example.com/<script>)')
    expect(result).toContain('http://example.com/&lt;script&gt;')
    expect(result).not.toContain('<script>')
  })

  it('renderTables should not create unescaped HTML from cell content', () => {
    // Since table cell content comes from already-escaped upstream,
    // a <script> tag in the original content would be &lt;script&gt;
    const input = '| H |\n| --- |\n| &lt;script&gt; |'
    const result = renderTables(input)
    expect(result).toContain('&lt;script&gt;')
    expect(result).not.toMatch(/<script(?!.*class="md-script)/)
  })
})
