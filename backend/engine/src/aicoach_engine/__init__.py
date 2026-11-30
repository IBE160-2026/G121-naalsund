"""AIcoach analysis engine.

Pure package: it must never import the web app (`app`), FastAPI, SQLAlchemy,
HTTP clients or LLM libraries (AD-1).
"""

from aicoach_engine.rules import RuleTable, RulesError, load_rules

__version__ = "0.1.0"

__all__ = ["RuleTable", "RulesError", "__version__", "load_rules"]
