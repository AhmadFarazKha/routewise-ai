"""RouteWise AI — LLM cost-quality router with transparent per-request
reasons, Urdu/Roman-Urdu awareness, and high-risk escalation
(synthetic-workload evaluation; see README)."""
from .classify import classify_prompt
from .router import Router

__version__ = "1.0.0"
__all__ = ["Router", "classify_prompt", "__version__"]
