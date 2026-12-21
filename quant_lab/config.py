"""Konfiguracja laboratorium: ścieżki, uniwersum, limity (przez guard) i konfiguracja badawcza."""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path

PKG = Path(__file__).resolve().parent
ROOT = PKG.parent
OUT_DIR = ROOT / "paper-trading" / "quant-lab"


def home() -> Path:
    """Katalog roboczy (bazy, kopie, logi). QUANT_LAB_HOME pozwala uruchomić czyste środowisko."""
    return Path(os.environ.get("QUANT_LAB_HOME", PKG / "store"))


def load_research_config() -> dict:
    return json.loads((PKG / "research_config.json").read_text(encoding="utf-8"))


@dataclass(frozen=True)
class Asset:
    symbol: str          # symbol wewnętrzny (np. BTC)
    kind: str            # crypto | equity | macro | stable
    sector: str
    yahoo: str | None
    binance: str | None = None
    coinbase: str | None = None


# Uniwersum handlowe laboratorium (krypto 24/7) i instrumenty kontekstu makro.
CRYPTO = [
    Asset("BTC", "crypto", "store_of_value", "BTC-USD", "BTCUSDT", "BTC-USD"),
    Asset("ETH", "crypto", "smart_contract_l1", "ETH-USD", "ETHUSDT", "ETH-USD"),
    Asset("SOL", "crypto", "smart_contract_l1", "SOL-USD", "SOLUSDT", "SOL-USD"),
    Asset("BNB", "crypto", "exchange", "BNB-USD", "BNBUSDT", None),
    Asset("XRP", "crypto", "payments", "XRP-USD", "XRPUSDT", "XRP-USD"),
    Asset("ADA", "crypto", "smart_contract_l1", "ADA-USD", "ADAUSDT", "ADA-USD"),
    Asset("DOGE", "crypto", "meme", "DOGE-USD", "DOGEUSDT", "DOGE-USD"),
    Asset("AVAX", "crypto", "smart_contract_l1", "AVAX-USD", "AVAXUSDT", "AVAX-USD"),
    Asset("LINK", "crypto", "oracle", "LINK-USD", "LINKUSDT", "LINK-USD"),
    Asset("LTC", "crypto", "payments", "LTC-USD", "LTCUSDT", "LTC-USD"),
]
MACRO = [
    Asset("SPX", "macro", "equity_index", "^GSPC"),
    Asset("NDX", "macro", "equity_index", "^IXIC"),
    Asset("VIX", "macro", "volatility", "^VIX"),
    Asset("DXY", "macro", "fx", "DX-Y.NYB"),
    Asset("GOLD", "macro", "commodity", "GC=F"),
    Asset("OIL", "macro", "commodity", "CL=F"),
    Asset("TLT", "macro", "bonds", "TLT"),
    Asset("TNX", "macro", "rates", "^TNX"),
    Asset("IRX", "macro", "rates", "^IRX"),
]
STABLE = [
    Asset("USDT", "stable", "stablecoin", "USDT-USD", None, None),
    Asset("USDC", "stable", "stablecoin", "USDC-USD", None, None),
]
ALL_ASSETS = CRYPTO + MACRO + STABLE
BY_SYMBOL = {a.symbol: a for a in ALL_ASSETS}
TRADABLE = [a.symbol for a in CRYPTO]
SECTOR = {a.symbol: a.sector for a in ALL_ASSETS}

FAMILIES = [
    ("momentum", "Momentum"),
    ("trend", "Trend Following"),
    ("meanrev", "Mean Reversion"),
    ("breakout", "Breakout"),
    ("whale", "Whale Tracking"),
    ("copy", "Copy Trading"),
    ("news", "News & Sentiment"),
    ("ml", "Machine Learning"),
    ("dynport", "Dynamic Portfolio Management"),
    ("hybrid", "Hybrid AI Strategies"),
]


@dataclass
class Paths:
    base: Path = field(default_factory=home)

    @property
    def db(self) -> Path:
        return self.base / "lab.sqlite"

    @property
    def experiments(self) -> Path:
        return self.base / "experiments.sqlite"

    @property
    def backups(self) -> Path:
        return self.base / "backups"

    @property
    def logs(self) -> Path:
        return self.base / "logs"

    def ensure(self) -> "Paths":
        for p in (self.base, self.backups, self.logs):
            p.mkdir(parents=True, exist_ok=True)
        return self
