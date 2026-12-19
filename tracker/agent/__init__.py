"""
The observation agent (since 2026-12-19): one uniform, level-by-level picture of every held and watched company, and an
evening brief written by an expert-investor agent that uses tools — never an order.

  observe.py   L1 what happened → L2 what it can mean in numbers → L3 by when → L4 what the price already pays (rules)
  macro.py     dollar index, crude, rupee, US 10-year, gold, VIX, FII / DII flows, sectors, policy (the market tool)
  external.py  YouTube channels you follow (Financially Free, Weekend Investing) and tracked investors in the news
  tools.py     the tools the agent calls: observation card, price, fundamentals / thesis, valuation, external, market,
               portfolio, your feedback
  memory.py    your feedback and lessons, the briefs, the forward-test scorecard
  brain.py     the agent, two designs forward-tested side by side: A (fixed pipeline, one write-up per changed stock)
               and B (a tool-calling agent that decides what to look at)
  evening.py   21:00–23:30, every 10 minutes until done: inputs → videos → investors → macro → observations → briefs
"""
