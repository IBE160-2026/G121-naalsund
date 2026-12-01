"""AIcoach analysis engine.

Pure package: it must never import the web app (`app`), FastAPI, SQLAlchemy,
HTTP clients or LLM libraries (AD-1).
"""

from aicoach_engine.formatting import format_display
from aicoach_engine.pipeline import analyse
from aicoach_engine.result import SCHEMA_VERSION, STEP_IDS, AnalysisResult
from aicoach_engine.rules import RulesError, RuleTable, load_rules

__version__ = "0.1.0"

__all__ = [
    "SCHEMA_VERSION",
    "STEP_IDS",
    "AnalysisResult",
    "RuleTable",
    "RulesError",
    "__version__",
    "analyse",
    "format_display",
    "load_rules",
]
