import os

summaries = {
    "V1": """# V1: Basic EMA + Stochastic
- **Timeframe:** 1m
- **Trend:** EMA 50 > EMA 100
- **Entry:** Price touches EMA zone, STO (14,3,3) < 20
- **SL/TP:** Fixed pip distance.
""",
    "V2": """# V2: Break of Structure (BOS)
- **Timeframe:** 1m
- **Trend:** EMA 50 > EMA 100
- **BOS Logic:** State Machine (Touch Zone -> Break BOS -> Retest -> Entry)
- **Entry:** STO (14,3,3) oversold.
""",
    "V3": """# V3: Price Action (PA) Confirmation
- **Timeframe:** 1m
- **Trend & BOS:** Same as V2
- **Confirmation:** Requires Bullish/Bearish Price Action (Pinbar/Engulfing) at Retest.
""",
    "V4": """# V4: Risk Reward (RR) Implementation
- **Timeframe:** 1m
- **Trend, BOS, PA:** Same as V3
- **Exit Strategy:** Target RR 1:2 or 1:3 based on Fractal SL.
""",
    "V5": """# V5: Strategy Optimization
- **Timeframe:** 1m
- **Trend, BOS, PA:** Same as V4
- **Optimizations:** Changed STO to Fast (5,3,3), locked RR to 1:3, added Break-Even at 2R.
""",
    "V5_5m": """# V5_5m: Timeframe Scaling
- **Timeframe:** 5m
- **Logic:** Exact same logic as V5 but executed purely on 5m data to filter noise.
""",
    "V6": """# V6: Multi-Timeframe (MTF) Entry
- **Timeframe:** 5m Trend + 1m Entry
- **Setup:** Trend, Zone, and BOS identified on 5m chart.
- **Entry Trigger:** Drop to 1m to look for 1m EMA 12/26 cross and 1m STO cross to pinpoint entry.
""",
    "V6_2025": """# V6_2025: Out of Sample Testing
- **Logic:** Same as V6.
- **Dataset:** Tested on 2025 data.
""",
    "V6_2026": """# V6_2026: Out of Sample Testing
- **Logic:** Same as V6.
- **Dataset:** Tested on 2026 data.
""",
    "V7_FixedRisk": """# V7: Fixed Risk Position Sizing
- **Logic:** Same as V6.
- **Money Management:** Changed from Fixed Lot to Fixed Risk ($20 per trade). Lot size is dynamically calculated based on Stop Loss distance.
""",
    "V8_SLBuffer": """# V8: SL Buffer
- **Logic:** Same as V7.
- **Stop Loss:** Added a fixed 0.5 point buffer to the Fractal High/Low to avoid stop hunts.
""",
    "V9_WinRate": """# V9 Final: Dynamic SL & Market Filter (The Holy Grail)
- **Timeframe:** 5m Trend + 1m Entry
- **Trend:** 5m EMA 50 > 100
- **Structure:** 5m BOS State Machine (Touch Zone -> Break BOS -> Retest)
- **Confirmation:** 1m PA, 1m EMA 12/26 cross, 1m STO (5,3,3) cross.
- **Market Filter:** ATR 5m > 1.0 (Only trade in high volatility).
- **Dynamic SL:** Fractal High/Low + Spread + (0.5 * ATR 5m).
- **TP / BE:** R:R 1:3, Break-Even (SL to entry) when price hits 2R.
- **Money Management:** Fix Risk $20/Trade. Weekly Top-Up Budget $100 (Circuit Breaker).
"""
}

for folder, content in summaries.items():
    path = os.path.join("d:/AntiGravityTrade_2/EMASTO", folder, "strategy_summary.md")
    if os.path.exists(os.path.join("d:/AntiGravityTrade_2/EMASTO", folder)):
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
            
print("Summaries created successfully.")
