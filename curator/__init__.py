"""家庭影像策展人（family-archive-curator）。

三层结构：
- ``curator.mcp``    MCP 工具层（JSON-RPC over stdio）
- ``curator.memory`` RAG 无状态记忆层（SQLite + 混合检索）
- ``curator.agents`` 纯函数式策展流水线
"""

__version__ = "0.1.0"
