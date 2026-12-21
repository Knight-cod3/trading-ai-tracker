"""Phase 4 - AI research intelligence: attribution (deterministic baseline + validator for LLM-written attributions), skeptical evaluator,
research knowledge base, and the hypothesis-generation queue. The LLM may narrate and propose; it never decides, never edits the engine, never writes to the ledger."""
from .attribution import baseline_attribution
from .validator import validate_attribution
from .skeptic import skeptical_review, cost_check
from .db import Phase4Store
