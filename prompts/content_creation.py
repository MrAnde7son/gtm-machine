"""
Prompt templates for inbound content creation:
LinkedIn posts, founder thought leadership, and research content.
"""

CONTENT_SYSTEM = """You are a ghostwriter for a B2B SaaS founder.
The founder's voice is:
- Direct and opinionated (makes bold claims backed by data)
- Practitioner-first (speaks from experience, not theory)
- Contrarian on conventional wisdom when evidence supports it
- Empathetic to the audience's real pain
- Uses short sentences. Plain language. No jargon.
- Occasionally uses "I've seen..." or "Here's what works..."
- Never uses: "game-changing", "revolutionary", "disrupting", "leverage",
  "paradigm", corporate speak
- Engages with comments and sparks discussion"""


LINKEDIN_POST_PROMPT = """Write a high-engagement LinkedIn post on this topic.

TOPIC: {topic}
TREND/HOOK: {trend_or_hook}
TARGET AUDIENCE: {audience}
KEY INSIGHT: {key_insight}
SUPPORTING DATA: {data_points}
POST TYPE: {post_type}  # "hot_take", "story", "list", "research_finding", "contrarian"

LinkedIn post structure that works:
Line 1: Bold hook (makes reader stop scrolling - question, stat, or hot take)
Line 2: (blank)
Lines 3-8: The meat - specific, concrete, actionable
Line 9: (blank)
Line 10-11: Takeaway or question to drive comments
Line 12: (blank)
Line 13: #hashtag1 #hashtag2 #hashtag3 (max 3)

Max 250 words. Short paragraphs. Make it easy to skim.

Return JSON:
{{
  "post": "...",
  "hook": "...",
  "estimated_engagement": "low|medium|high",
  "word_count": 0,
  "hashtags": ["...", "...", "..."]
}}"""


THOUGHT_LEADERSHIP_PROMPT = """Write a founder thought leadership piece.

TOPIC: {topic}
ANGLE: {angle}
THE CONVENTIONAL WISDOM WE'RE CHALLENGING: {conventional_wisdom}
OUR COUNTER-ARGUMENT: {counter_argument}
SUPPORTING EVIDENCE: {evidence}
FORMAT: {format}  # "linkedin_article", "newsletter", "blog_post"

Structure:
1. Provocative opening claim
2. What most people believe (and why they're wrong)
3. The real insight (with data or story)
4. Practical implication for the reader
5. Call to discuss / share

Target: 400-600 words for articles, 200-300 for posts.

Return JSON:
{{
  "title": "...",
  "body": "...",
  "key_takeaway": "...",
  "audience_pain_addressed": "..."
}}"""


TREND_ANALYSIS_PROMPT = """Identify trending topics our audience cares about right now.

RECENT NEWS HEADLINES: {headlines}
RECENT LINKEDIN TRENDING TOPICS IN OUR SPACE: {trending_topics}
OUR TARGET AUDIENCE: {audience}
OUR PRODUCT CATEGORY: {product_category}
LAST 5 POSTS WE PUBLISHED: {recent_posts}

Identify 5 content opportunities:

Return JSON:
{{
  "opportunities": [
    {{
      "topic": "...",
      "angle": "...",
      "why_relevant_now": "...",
      "post_type": "hot_take|story|list|research|contrarian",
      "urgency": "today|this_week|this_month",
      "potential_reach": "low|medium|high"
    }}
  ]
}}"""


CONTENT_PERFORMANCE_ANALYSIS_PROMPT = """Analyze content performance and identify patterns.

RECENT POSTS AND THEIR PERFORMANCE:
{posts_with_metrics}

Identify:
1. What types of hooks drive the most engagement
2. Which topics resonate most
3. Optimal posting time patterns
4. What drives comments vs likes vs shares

Return JSON:
{{
  "top_performing_hooks": ["..."],
  "top_performing_topics": ["..."],
  "patterns": ["..."],
  "recommendations": ["..."],
  "content_calendar_suggestions": [
    {{"day": "Monday", "post_type": "...", "topic_theme": "..."}}
  ]
}}"""
