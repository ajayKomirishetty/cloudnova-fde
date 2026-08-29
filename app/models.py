from dataclasses import dataclass, field
from typing import Any


@dataclass
class QueryResult:
    answer: str
    sql: str
    intent: str
    assumptions: list[str] = field(default_factory=list)
    rows: list[dict[str, Any]] = field(default_factory=list)