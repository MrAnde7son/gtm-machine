"""
Prompt templates for competitive intelligence analysis.
"""

COMPETITOR_ANALYSIS_SYSTEM = """You are a senior competitive intelligence analyst.
You identify strategic shifts, positioning changes, and customer pain points from
competitor data. Your analysis is objective, evidence-based, and actionable."""

COMPETITOR_WEBSITE_ANALYSIS_PROMPT = """Analyze this competitor's website and identify strategic intelligence.

COMPETITOR: {competitor_name}
WEBSITE CONTENT: {website_content}
PREVIOUS ANALYSIS (if available): {previous_analysis}

Extract:
1. Current positioning statement
2. Target ICP (as they describe it)
3. Key features and messaging hierarchy
4. Pricing model signals
5. Any changes vs previous analysis

Return JSON:
{{
  "positioning": "...",
  "target_icp": "...",
  "key_messages": ["...", "...", "..."],
  "feature_claims": ["..."],
  "pricing_signals": "...",
  "changes_detected": ["..."],
  "weakness_signals": ["..."],
  "strength_signals": ["..."]
}}"""


COMPETITOR_REVIEW_ANALYSIS_PROMPT = """Analyze customer reviews for competitive intelligence.

COMPETITOR: {competitor_name}
G2/CAPTERRA REVIEWS: {reviews}

Identify:
1. Top 5 complaints (what customers hate)
2. Top 5 praises (what customers love and we must match)
3. Switching triggers (what makes customers leave)
4. Common use cases
5. Buyer personas who leave negative reviews

Return JSON:
{{
  "top_complaints": [
    {{"complaint": "...", "frequency": "high|medium|low", "severity": "high|medium|low"}}
  ],
  "top_praises": ["..."],
  "switching_triggers": ["..."],
  "common_use_cases": ["..."],
  "unhappy_personas": ["..."],
  "displacement_angle": "The single best angle for poaching their customers"
}}"""


BATTLE_CARD_PROMPT = """Generate a sales battle card for competing against {competitor_name}.

OUR PRODUCT: {our_product_description}
OUR DIFFERENTIATORS: {our_differentiators}
COMPETITOR ANALYSIS: {competitor_analysis}
COMMON OBJECTIONS: {common_objections}
WIN STORIES: {win_stories}

Generate a concise battle card:

Return JSON:
{{
  "battle_card": {{
    "headline": "Why we win vs {competitor_name}",
    "their_positioning": "...",
    "our_positioning_counter": "...",
    "top_3_differentiators": [
      {{"claim": "...", "proof_point": "...", "how_to_demo": "..."}}
    ],
    "their_strengths_to_acknowledge": ["..."],
    "landmines_to_plant": ["Questions that expose their weaknesses: ..."],
    "objection_handlers": [
      {{"objection": "...", "response": "..."}}
    ],
    "discovery_questions": ["..."],
    "trap_setting_questions": ["..."]
  }}
}}"""


COUNTER_NARRATIVE_PROMPT = """Develop a counter-narrative to challenge {competitor_name}'s positioning.

THEIR CURRENT NARRATIVE: {their_narrative}
THEIR WEAK POINTS: {weak_points}
MARKET SHIFT HAPPENING: {market_shift}
OUR STRENGTHS THAT ADDRESS THE SHIFT: {our_strengths}

Create a counter-narrative that:
- Reframes the category conversation
- Makes their approach seem outdated or insufficient
- Positions us as the forward-looking choice
- Is based on real market trends, not FUD

Return JSON:
{{
  "counter_narrative": "...",
  "narrative_hook": "...",
  "supporting_evidence": ["..."],
  "content_angles": ["..."],
  "outbound_messaging_angle": "..."
}}"""
