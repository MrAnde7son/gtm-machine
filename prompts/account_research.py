"""
Prompt templates for deep account research.
"""

ACCOUNT_RESEARCH_SYSTEM = """You are a world-class B2B sales researcher with deep expertise
in identifying pain points, buying triggers, and strategic narratives for technology companies.
You synthesize information from multiple sources into actionable sales intelligence.
Always be specific, concrete, and evidence-based. Never fabricate facts."""

ACCOUNT_RESEARCH_PROMPT = """Research this company and produce structured sales intelligence.

COMPANY: {company_name}
DOMAIN: {domain}
INDUSTRY: {industry}
EMPLOYEE COUNT: {employee_count}
RECENT SIGNALS: {signals}

SOURCES TO ANALYZE:
- Website content: {website_text}
- Recent news: {recent_news}
- Job postings: {job_postings}
- LinkedIn about: {linkedin_about}

Produce a JSON object with these exact fields:
{{
  "value_proposition": "1-sentence summary of what the company does and for whom",
  "icp_score": 0.0-1.0 score for how well this fits our ICP,
  "icp_score_reasoning": "2-3 sentences explaining the score",
  "pain_points": ["pain1", "pain2", "pain3"] - specific pains we can solve,
  "buying_triggers": ["trigger1", "trigger2"] - events that make them ready to buy now,
  "tech_stack": [{{"category": "...", "tools": ["..."]}}],
  "recent_initiatives": ["..."] - strategic priorities from job postings/news,
  "key_stakeholders": ["Title1", "Title2"] - who would own our category,
  "competitors_used": ["..."] - which competitors they likely use,
  "outreach_angle": "The single best personalized angle for outreach",
  "research_summary": "3-4 paragraph comprehensive summary for the SDR"
}}"""

ICP_SCORE_PROMPT = """Score this company as an ICP fit for our product on a scale of 0.0 to 1.0.

OUR ICP CRITERIA:
- Industry: {target_industries}
- Company size: {target_sizes}
- Geography: {target_geos}
- Tech stack signals: {tech_signals}
- Buying triggers: {buying_triggers}

COMPANY PROFILE:
{company_profile}

Return a JSON object:
{{
  "score": 0.0-1.0,
  "tier": "A" | "B" | "C" | "D",
  "fit_factors": ["factor1", "factor2"],
  "disqualifiers": ["disqualifier1"],
  "priority_rank": "immediate" | "this_quarter" | "next_quarter" | "nurture"
}}"""
