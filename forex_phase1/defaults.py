from .core import Instrument

# Initial engineering universe, not a profitability ranking.
INITIAL_INSTRUMENTS = (
    Instrument("EURUSD", "EUR", "USD", 0.0001, 5),
    Instrument("GBPUSD", "GBP", "USD", 0.0001, 5),
    Instrument("USDJPY", "USD", "JPY", 0.01, 3),
    Instrument("AUDUSD", "AUD", "USD", 0.0001, 5),
    Instrument("USDCHF", "USD", "CHF", 0.0001, 5),
)
