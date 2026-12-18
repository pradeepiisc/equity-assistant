# Master Tracker tool — the Financially Free techno-funda process

- **Type:** Generic method + tool walkthrough (knowledge note; applies to every company)
- **Video:** Master Tracker Tool | Members Only | Financially Free
- **Channel:** Financially Free™ (members-only)
- **Upload date:** 2026-03-22
- **URL:** https://www.youtube.com/watch?v=ENlvgrp7Hi0
- **Duration:** 33:16
- **Source:** Hindi/English auto-generated captions (ASR), translated to English by Claude
- **Note:** this is the **FF members' Master Tracker** (built with a community member, Aditya, and hosted on financiallyfree.in), not this repo's `tracker/` package. Company numbers quoted below are as of March 2026 and are examples of the method, not current views.

## TL;DR — the rule the tool encodes

**A stock is interesting only when all three line up:**

1. **Thesis is green** — the company *beat* (green) rather than just met (yellow) or missed (red) the guidance it gave the previous quarter. The tool marks each quarter: green = beat guidance, yellow = met it, red = missed it. Thesis not playing out → not interested.
2. **Valuation is reasonable** — the valuation score **V0–V5+** (V0/V1 = expensive, V2–V4 = fair to good, V5+ = very cheap) is at least V2–V3. Score = CAGR (to FY28, base case) in 5%-point bands: 0–5% → V0/V1 up to V3 at 10–15%, and so on; the CAGR is computed daily from the live price against the valuation sheet's base-case multiple (e.g. 30× P/E on FY28 for CCL Products).
3. **Chart is green** — price above its 50 and 200 DMA (Stage 2 uptrend). Cheap valuation without a green chart is usually cheap *because* the company isn't delivering.

*Position sizing and selling:* allocate by the market (how much to be invested) first, then by where fundamentals and technicals agree. **Sell** when valuation gets too expensive *and* the stock goes green → red (falls below its key moving averages). If valuation is uncomfortable but everything else is excellent (e.g. TD Power, Sakar-type momentum names), it becomes a **momentum play with a very strict stop-loss**.

## Tool features

- Per company: **thesis doc** (key trigger, summary, link to the weekly-call video), **valuation sheet** (base / bull / bear), quarter-on-quarter **guidance vs actual** colours, live **CAGR**, **V-score**, **moving-average status**, one-click **TradingView chart**.
- **Filters:** 50/100/200 DMA above/below, guidance beat/neutral, V-score ≥ N, market cap (e.g. ≥ ₹1,000 cr to avoid SMEs), revenue (e.g. ≥ ₹500 cr), revenue growth (e.g. ≥ 10%), growth in a given quarter. A **CAGR filter** was promised shortly.
- **Active (A) vs Passive (P) tracking:** active = every quarter's call is listened to; passive = thesis is stalled or broken, the next trigger is far away, or the chart has broken down. Passive names are re-activated once the trigger closes. (Example: Kiri — ₹5,000 cr cash from the Dystar sale already played out; next trigger is plant going live in FY28, chart below all moving averages → passive.)
- **Light/dark theme**, hide the technical or fundamental part, video links, a Telegram-style message box to reach the team. Everyone with an account on financiallyfree.in (registered Gmail) has access; the days-left counter is the member's own subscription time.
- **Roadmap:** shipping, banking, auto dashboards to talk to each other (e.g. a shipping update appears in the master tracker); valuation sheet to be folded into the tool as an editable playground for members; large caps being covered slowly (Eicher Motors covered the previous day).

## Worked examples from the video (March 2026)

| Company | What the tool showed | Reading |
|---|---|---|
| **CCL Products** | Stage 2 even in a bad market; beating guidance for 3 quarters (guided ₹4,000 cr revenue, EBITDA growth 15–20% → actual 44%); V3 at CAGR ~11%; 6,000 TPA freeze-dried plant live in FY25 in Vietnam; B2C scaling 40%, margins 5–7% expected | Good business, thesis green, valuation fair (30× FY28) |
| **Sheela Foam** | Valuation V8 (very cheap), 23 P/E, valuation CAGR ~32% even at 17–22 P/E; margin back from 1–2% to 7–8% over last two quarters; seasonal (Christmas); first move red → yellow in latest quarter | Wait for thesis to go green and chart above averages = "perfect entry point" |
| **D-Dev** | Two quarters of continuous beats; guidance 35% growth; V5; ₹27 P/E; chart above 200 DMA | Interesting, but LPG-gas issue in recent update; otherwise a candidate |
| **GE Vernova T&D** | Three quarters of beats, above all averages, but valuation mostly V0–V1 | Left because of valuation; can't buy everything |
| **TD Power** | Beat ×3, above all averages, valuation uncomfortable (V0–V2) | Momentum play with a strict stop-loss |
| **Quality Pharma** | Beat/neutral/beat, valuation comfortable (CAGR ~21% even after the run), strong export data (shipping tool) | Candidate; bumper quarter indicated by export data |
| **Apollo Micro Systems** | Beating every quarter, V3–V4, **below** moving averages; guidance 45–50% CAGR over FY26–FY27, consolidated margins ~20%, recent growth ~70% | Fundamentally very strong, technically weak — "once this turns green it's a very good stock" |
| **NGL Fine-Chem** | Coming into the shipping dashboard; above 200 EMA; beat | Valuation sheet not yet linked (3–5 days) |
| **Sai Life Sciences** | Neutral earlier, beat this time; valuation V0; chart above all averages | Fundamental story much improved, valuation uncomfortable |
| **Man Industries** | Export numbers good this time, but a past of governance issues and shady management accounting | "Not looking into it in detail" |
| **Q Power** | Management interview the previous day reiterated 40–50% guidance | Worth a look in the tool |
| **Sterlite Tech, Baluf?/Balu Forge** | Sterlite "very interesting"; Balu Forge studied but not yet covered (planned next week, thesis ready) | Pipeline for weekly calls |

## Full translated transcript (condensed to the substance)

### [0:00] Intro and credit
Hello everyone, a very warm welcome. Today's session is about a new tool called the **Master Tracker**. First a thank-you to **Aditya**, a member of our community who built this entire tool; we're working very closely with him on new ideas. Many people reach out to us and work closely with us — that is the power of community; thank you to the entire community, and thank you Aditya. The problem we were trying to solve: we had read a lot of businesses, but...

### [1:00] The techno-funda process
We follow a techno-funda process. Briefly (some say it's their first day): we do two things. First, decide **allocation** based on where the market is — how much invested I should be. Then decide **where** to invest. The whole idea: tilt your portfolio towards places where fundamental investors *and* technical traders are both bullish. In today's market most companies are doing poorly and may be below their 200 DMA. We look at moving averages primarily and support/resistance to identify businesses.

### [2:00] Disclaimer and fundamental side
*(Disclaimer: informational purposes only, not a recommendation or advice; Financially Free and team members are not SEBI-registered advisers; always consult your financial adviser before decisions on this data.)* Every company has a fundamental trajectory: what they are guiding, how valuation looks in absolute terms — cheap or expensive. Then, over the course of their business they might do better than guidance, or much worse.

### [3:00] CCL Products demo
Take CCL as the example. Even in this bad market it is a Stage 2 stock — going up, above its 200 DMA — so technically, to traders it may be a good business. But we don't only look at what traders think; we marry fundamentals and technicals together. We track the company across its journey: every quarter we understand its thesis and key trigger, and that's available here.

### [4:00] CCL thesis
At a high level: key trigger — management is very conservative, they underpromise and overdeliver. Operating leverage is the main thesis, with margin expansion since they set up a new 6,000 TPA freeze-dried capacity plant that went live in FY25 in Vietnam, then scaling the domestic business — B2C is a second business that has grown 40%. Two divisions: B2C (sells coffee under its own brand) and B2B (also coffee, but sold to other brands). It was primarily B2B; B2C started in the last 5–6 years and is growing faster.

### [5:00] Thesis doc, valuation sheet, colour code
New capacity is big in B2B; B2C growing 40% with 5–7% margins coming. But this summary alone may not give the whole story, so we go to the **thesis doc** and read the details, or watch the weekly-call video. The **valuation sheet** (base/bull/bear) shows how the company is performing quarter on quarter: each quarter we hear the concall and compare with last quarter's guidance.

### [6:00] Guidance beat / meet / miss
If they beat it we mark **green**; if they just meet it, **yellow**; if worse, **red**. This company has beaten guidance in each of the last three quarters — says something, then delivers better. Example: guided ₹4,000 cr revenue and 15–20% EBITDA growth; actual was 44% growth — a significant beat. The market looks at exactly this. But often guidance is beaten and the valuation isn't comfortable: it's become so expensive that it makes more sense to wait it out.

### [7:00] Three ways a stock goes up
The valuation sheet: a stock goes up in one of three ways — valuation constant and earnings grow; earnings don't grow but the multiple expands; or both are good. The multiple depends on market mood. So in the detailed valuation sheet we assign a valuation multiple — here CCL Products is given a **30× P/E** on FY28.

### [8:00] Assumptions and dynamic CAGR
We assumed this year's growth is very good, 15% continues, with margin-improvement chances, and gave 30 P/E. Because the live price changes daily, the sheet is **dynamic**: if the price suddenly doubled from ₹1,000 to ₹2,000, the expected CAGR would fall to ~0% or even negative as it becomes very expensive.

### [9:00] V-score
To track this, the **V score** runs 0 to 5: V0 means very expensive, V5 very good valuation. The formula bands the CAGR in 5% steps — a CAGR of 11% falls in the third band (10–15%) so it shows V3: some juice left. V0/V1 generally means valuation is on the expensive side. The major challenge before the tool: we were reading many companies and often forgot each thesis; we tracked them but not closely enough — e.g. when a stock came to the support we had marked, we weren't checking 200–300 charts daily and missed it. We built this for internal use, then thought: why not share it with everyone?

### [10:00] The problem it solves
Sometimes we read a business, liked the model, but valuation seemed a bit expensive, so we said "when a correction comes we'll look" — the correction came, but when it hit support we didn't look at the chart. This tool solves that.

### [11:00] How I use it — filters
Personally I want to see which of the companies I've read are **above their 200 DMA** — I don't need to look at all. Some fields look unfilled because we're still filling in all companies; each column requires listening to one concall; over the next few weeks we'll fill everything. If you ask me how I use it: I go straight to filters — which companies **beat guidance last quarter** (or at least neutral). Filter: Q3 at least beat…

### [12:00] Sheela Foam example
…(continued) the Sheela Foam screener page shows P/E 23. It was beaten because business growth was ending; growth is coming back, and quarterly results show margin revival for two quarters — margin that had fallen to 1–2% is back to 7–8%. Don't read it quarter-on-quarter — it's seasonal (more sales around Christmas) — but cycle-wise the cycle has turned. The chart took a bumper beating after doing very well in the 2021 cycle, and now it's very cheap on valuation too.

### [13:00] Cheap but not working
In our valuation sheet it looks very cheap: even assigning just a 17–22 P/E shows almost a 32% CAGR. But the chart shows such a severe beating, we don't know how much further it will fall — maybe we're wrong; what does the market see that we don't? We listen to all the calls; the thesis is going… So we wait for it to go into an uptrend, above the 200 DMA. That is the techno-funda process: thesis turning green (things getting better from worse) is the most important thing — if not, not interested. Second, valuation should be cheap enough — at least V2–V3 and above, not V0/V1.

### [14:00] Technical filter
Technically the moving average should be above the 200 DMA. So I add a filter: show only companies above the **50 and 200 DMA** (can use 20, 50, 100, 200 — whatever), plus at least one quarter of beat/neutral (or only beats if I want to be strict). **D-Dev** is one such company: two continuous beats even in this market; bumper guidance of 35% growth; valuation still not very expensive — V5, P/E of 27.

### [15:00] Where interest arises
The chart is above the 200 DMA too. "This is where I might get interested; this is where I'll look more into what is happening." The recent update has an issue from the LPG-gas problem (yesterday's announcement); had that issue not come, this was a company I'd have gotten interested in: guidance good, beating, above the moving average, chart going up. **GE Vernova** I left because of valuation, though it has beaten every quarter for three quarters — it's a power-sector company; it gave one chance at V3 but mostly stays at V0/V1 (expensive side).

### [16:00] Shipping dashboard plan
Chart above all moving averages (50/100/200). From here you can open TradingView. By the way, our forward plan: **NGL Fine-Chem is coming into the shipping dashboard** — that's why we read the company, and in detail; the thesis changes quarterly; it's above 200 EMA; it beat. Its valuation sheet isn't linked yet — it will take 3–4–5 days to put everything in.

### [17:00] Sai Life Sciences, one-shot view
Example: Hitachi, or **Sai Life** — it was neutral earlier, this time a beat, but valuation is V0; the chart view is available from here — above all moving averages. Valuation isn't comfortable but the fundamental story has improved a lot. When people ask "what is your view on this company?", for anyone who wants to dive deep, you get the view in one shot. It refreshes every quarter; every time a new concall comes we keep updating it.

### [18:00] TD Power; momentum play
TD Power — again super interesting in this market: beat, beat, beat, above all moving averages, but valuation isn't comfortable (V2, V0, V0). The perfect combination is very hard to find; such companies become **momentum plays** — valuation not comfortable but everything else looks great. As long as it goes up let it go, but keep a very, very strict stop-loss. That's the way to play. Quality Pharma, for instance, is also coming up in our shipping tool this time. **The agenda of the future:** every tool to talk to every other; if something interesting appears in the shipping tool, a small update shows in the master tracker, etc.

### [19:00] Cross-tool linking; Quality Pharma export data
If it's in the auto tool, or the banking tool (NPA data), it shows here — across tools linked together it becomes a very powerful tool. Quality Pharma: export growth is bumper this time — the last two quarters were reasonable in total revenue but this should again be a bumper quarter, at least according to the export data. If shipping disruption hits in the remaining ~20 days we don't know, but even what has already shipped is reasonably good.

### [20:00] Quality Pharma valuation
They have also beaten guidance (neutral in between, then beat, neutral, beat), and valuation is comfortable: open the valuation sheet and you still see a **21% CAGR** even after all the rise. The chart (opened in TradingView) looks "a little extended according to me". The point: it is a screening tool where you manage everything in one place using filters.

### [21:00] Interface features
Dark/light theme; hide the technical part if you're not interested, or hide fundamentals; video links; **filters** — some companies we track actively, some passively. E.g. **Kiri**: we know the story; the thesis played out (₹5,000 cr cash from the sale of Dystar), no immediate trigger.

### [22:00] Active vs passive
The next trigger comes when the plant goes live (FY28). I won't listen to every call; chart has broken all supports, below moving averages → mark as **passive**. "A" = active tracking, "P" = passive. In passive tracking you won't get every quarter's data; once the trigger closes, tracking starts again — bandwidth is limited. The **CAGR** shown is the live CAGR from the valuation sheet and is even better than a yearly CAGR because it's computed day by day.

### [23:00] Live CAGR; the combination rule
Because the sheet works on FY26 until it ends, the tool shows exact CAGR computed to today. I haven't put a CAGR filter yet but I'll add it soon. **The process, summarised:** looking only at the 200 DMA won't do; looking only at green won't do; looking only at CAGR won't do. It is a **combination of three things**: (1) greenery — expectations actually achieved; (2) valuation reasonable — at least V1–V4 and above; (3) moving averages green.

### [24:00] Why the combination
That is the perfect combination, and that's how we try to filter businesses. Often people just look at the valuation sheet's CAGR and say "it's become very cheap, let's buy" — it became cheap because the company isn't doing what it says; that's why the market is hammering it. First the thesis must play out. **Sheela Foam**, tracked for a long time, has reached **V8**; everyone knows the story — bought Kurl-on, says it will improve but hasn't for a long time. Q3 FY26 was the first quarter showing some signals.

### [25:00] Perfect entry point
For the first time it moved from red to yellow. As soon as it goes green and the moving-average column is green, that becomes a perfect entry point. Everyone can access the tool from financiallyfree.in including this one. The CAGR is computed on the **base case** (not bull, not bear). The "265 days" figure is just the user's remaining subscription (shows the days left; discounted renewal for members).

### [26:00] Access
Where to get access: from the site, along with all the other tools, you'll find the Master Tracker. (The host asked for icon ideas — currently default; "Superman logo / M for Master" suggested; auto tool has a car, shipping a ship.)

### [27:00] More filters
Market-cap filter: if you don't want SMEs, put ₹1,000 cr and above. Valuation filter: at least V3 and above or V2 and above. Revenue filter: minimum ₹500 cr. Revenue-growth filter: minimum 10%, or growth in any particular quarter. A CAGR filter I'll add today. From now on in weekly calls we'll refer to the tools too; internally we use it extensively.

### [28:00] Support and large caps
Questions about the tool: message me or the team (Telegram-style symbol). We are now slowly covering **large caps** — as you saw we covered **Eicher Motors** yesterday. **Apollo Micro**: if someone asks, I go here directly; you won't need to ask. They beat every time; valuation comfortable (V3–V4); but below moving averages.

### [29:00] Apollo Micro reading
It means the story is good, worth it; the only problem is the market sees something we don't. Once it turns green it's a very good stock. Technically not strong, fundamentally very strong — that's my thesis. Guidance 45–50% CAGR over FY26 and FY27; consolidated margins guided to ~20%; recent growth was 70% with margins ~20%. For the detailed thesis there's a video or the thesis doc to read or summarise.

### [30:00] Pipeline
Today's session is a little shorter. **Sterlite Technologies** looks very interesting. **Balu Forge** — we haven't covered it but have studied it; mostly to be covered next week; thesis is ready. Another tool we're working on is the **valuation tool**: since people say they can't edit the valuation sheet, we plan to integrate valuation into the Master tool to give members a playground.

### [31:00] When to sell
You can put in the numbers you want to assume and see how it looks. **When to sell:** when valuation is too expensive and the stock goes from green to red — i.e., it falls below its key moving averages. **POTP** (as spoken) is in April; we'll tell you once the announcement comes. **Man Industries:** exports are good, but because of corporate governance I'm not looking into it in detail — "past mess-ups, it scares me; management accounting is a bit shady."

### [32:00] Closing
Modern is good but export numbers are a bit lower this time; Indamar — growth isn't coming. Everyone has access to the tool; explore it. **Q Power**'s management interview came yesterday — very interesting; reiterated 40–50% guidance. Rather than asking me for a view, have a look at the tool yourselves; log in at financiallyfree.in using your registered Gmail ID. If anything isn't available there, we'll back-fill it in the next 4–5 days.

### [33:00] Close
We'll back-fill as soon as possible. Thank you so much, and see you next week. Bye, have a good weekend.

---

## Translation notes
- Scores and company names kept as spoken. Garbled in ASR and resolved from context: "Ge VernOV" = GE Vernova T&D; "sin life / साइन लाइफ" = Sai Life Sciences; "डीडेव" = D-Dev (Dee Development); "Kरी / किरी" = Kiri (Kiri Industries; ASR says "Dystar" sale ₹5,000 cr — kept as spoken); "NGL Fin Camp / Fin CM" = NGL Fine-Chem; "बालू FG" = Balu Forge; "इंडमार" = Indamar; "POTP/पोट्रॉप" unrecovered — left as spoken [?]; "FI 28" = FY28.
- "V8" for Sheela Foam is as spoken; the scoring ceiling is ambiguous in the audio (explained as 0–5 then V5/V6+ for extremely cheap).
- Some sections (11:00–12:00) were truncated at a chunk boundary in the transcript; content bridged from context.
- Metrics in the table are from the March 2026 session and likely outdated.
