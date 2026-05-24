"""
文档分块器：将长文本按语义边界切分为适合检索的片段

支持按段落、代码块、标题等语义边界分割，
并保持适当的重叠以避免上下文丢失。
"""
import re
from dataclasses import dataclass
from typing import List


@dataclass
class TextChunk:
    """文本块"""
    content: str
    index: int
    start_offset: int
    end_offset: int
    metadata: dict = None

    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}


def chunk_text(
    text: str,
    max_chunk_size: int = 500,
    overlap_size: int = 50,
    separators: List[str] = None,
) -> List[TextChunk]:
    """
    将文本切分为语义感知的块。

    优先按分隔符切分，然后合并小块直到达到 max_chunk_size。

    Args:
        text: 待切分的文本
        max_chunk_size: 每块最大字符数
        overlap_size: 相邻块的重叠字符数
        separators: 分隔符列表（按优先级排列）

    Returns:
        TextChunk 列表
    """
    if not text or not text.strip():
        return []

    if separators is None:
        separators = [
            "\n## ",       # Markdown 二级标题
            "\n### ",      # Markdown 三级标题
            "\n```",       # 代码块
            "\n\n",        # 段落
            "\n",          # 行
            ". ",          # 句子
            "。",          # 中文句号
        ]

    # 递归切分
    chunks = _split_recursive(text, separators, max_chunk_size)

    # 合并小块
    merged = _merge_small_chunks(chunks, max_chunk_size, overlap_size)

    # 添加索引和偏移
    result = []
    offset = 0
    for i, content in enumerate(merged):
        chunk = TextChunk(
            content=content.strip(),
            index=i,
            start_offset=offset,
            end_offset=offset + len(content),
        )
        result.append(chunk)
        offset += len(content)

    return [c for c in result if c.content]


def chunk_code(
    code: str,
    language: str = "",
    max_chunk_size: int = 500,
) -> List[TextChunk]:
    """
    代码文件专用分块：按函数/类/注释块切分。

    Args:
        code: 源代码文本
        language: 编程语言
        max_chunk_size: 每块最大字符数

    Returns:
        TextChunk 列表
    """
    if not code or not code.strip():
        return []

    separators = []

    # 通用代码分隔
    separators.extend([
        "\n\nclass ",       # Python/JS class
        "\nclass ",
        "\ndef ",           # Python function
        "\nfunction ",      # JS function
        "\nasync def ",     # Python async function
        "\nexport ",        # JS export
        "\n\n",             # 空行
    ])

    # 语言特定分隔
    if language in ("python", "py"):
        separators.insert(0, "\n    def ")  # 类方法
    elif language in ("javascript", "typescript", "js", "ts"):
        separators.insert(0, "\n  ")
        separators.extend(["\n};\n", "\n}\n"])

    return chunk_text(code, max_chunk_size=max_chunk_size, separators=separators)


def _split_recursive(text: str, separators: List[str], max_size: int) -> List[str]:
    """递归切分文本"""
    if len(text) <= max_size:
        return [text]

    if not separators:
        # 无分隔符可用，强制切分
        return [text[i:i + max_size] for i in range(0, len(text), max_size)]

    sep = separators[0]
    remaining_seps = separators[1:]

    parts = text.split(sep)

    if len(parts) <= 1:
        # 当前分隔符未匹配，尝试下一个
        return _split_recursive(text, remaining_seps, max_size)

    result = []
    for i, part in enumerate(parts):
        if i > 0:
            part = sep + part  # 保留分隔符

        if len(part) <= max_size:
            result.append(part)
        else:
            result.extend(_split_recursive(part, remaining_seps, max_size))

    return result


def _merge_small_chunks(chunks: List[str], max_size: int, overlap: int) -> List[str]:
    """合并小块，保持适当的重叠"""
    if not chunks:
        return []

    merged = []
    current = ""

    for chunk in chunks:
        if len(current) + len(chunk) <= max_size:
            current += chunk
        else:
            if current:
                merged.append(current)
            current = chunk

    if current:
        merged.append(current)

    # 添加重叠
    if overlap > 0 and len(merged) > 1:
        overlapped = [merged[0]]
        for i in range(1, len(merged)):
            prev_tail = merged[i - 1][-overlap:]
            overlapped.append(prev_tail + merged[i])
        merged = overlapped

    return merged
