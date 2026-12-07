"""Zgodny wstecz alias konfiguracji. Wszystkie wartości są w config.py."""
from .config import *  # noqa: F401,F403
from .config import ACTIVE_MARKETS, ACTIVE_VARIANT  # noqa: F401  (jawnie dla narzędzi i monkeypatch)
