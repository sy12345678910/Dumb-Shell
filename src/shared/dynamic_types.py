"""Type aliases for genuinely dynamic values at process/tool boundaries.

`Any` is deliberately confined to this module so `reportExplicitAny` stays
enabled across the rest of the codebase. Use `JsonObject` for the
`dict[str, Any]` payload shape used by agent tools, D-Bus JSON documents,
and approval args. For other untyped values prefer `object` or a precise
type.
"""

from typing import Any

# PEP 695 `type` alias — lazily evaluated, no runtime `TypeAlias` import needed.
type JsonObject = dict[str, Any]
