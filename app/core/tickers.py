from enum import Enum


class Ticker(str, Enum):
    """Currency index tickers supported by the tracker (Deribit index names)."""

    BTC_USD = "btc_usd"
    ETH_USD = "eth_usd"
