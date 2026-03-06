"""
Prompt templates for analyzing prospect replies and extracting learning signals.
"""

RESPONSE_CLASSIFICATION_PROMPT = """Classify this email reply from a cold outreach prospect.

ORIGINAL EMAIL:
{original_email}

REPLY:
{reply_text}

Classify the reply and extract intelligence.

Return JSON:
{{
  "classification": "positive|meeting_request|objection_price|objection_timing|objection_competition|objection_no_need|referral|out_of_office|negative|unsubscribe",
  "sentiment_score": -1.0 to 1.0,
  "confidence": 0.0 to 1.0,
  "summary": "1 sentence summary of their response",
  "objections": ["specific objection 1", "specific objection 2"],
  "buying_signals": ["any positive buying signals detected"],
  "intent_level": "none|low|medium|high",
  "requires_human": true/false,
  "recommended_action": "...",
  "suggested_follow_up": "...",
  "key_learning": "What this reply tells us about this persona/company type"
}}"""


LEARNING_EXTRACTION_PROMPT = """Extract learnings from a batch of email replies to improve our messaging.

CAMPAIGN CONTEXT:
- Target persona: {persona}
- Industry: {industry}
- Signal used: {signal_used}
- Subject line: {subject_line}
- Email hook: {email_hook}
- Total sent: {total_sent}
- Reply rate: {reply_rate}%
- Positive reply rate: {positive_reply_rate}%

SAMPLE REPLIES (classified):
{sample_replies}

Extract actionable learnings:

Return JSON:
{{
  "what_worked": ["..."],
  "what_didnt_work": ["..."],
  "common_objections": [
    {{"objection": "...", "frequency": 0.0-1.0, "counter": "..."}}
  ],
  "persona_insights": ["..."],
  "messaging_recommendations": ["..."],
  "hook_effectiveness": "high|medium|low",
  "pain_framing_effectiveness": "high|medium|low",
  "signal_relevance": "high|medium|low",
  "playbook_updates": [
    {{"change": "...", "expected_impact": "...", "confidence": 0.0-1.0}}
  ]
}}"""


FOUNDER_BRIEF_PROMPT = """Generate a daily executive brief for the founder.

DATE: {date}
PERIOD: {period}

METRICS:
- Emails sent: {emails_sent}
- Reply rate: {reply_rate}%
- Positive replies: {positive_replies}
- Meetings booked: {meetings_booked}
- Pipeline added: ${pipeline_added}

TOP SIGNALS DETECTED: {top_signals}
EXPERIMENTS RUNNING: {experiments}
COMPETITOR ALERTS: {competitor_alerts}
CONTENT PUBLISHED: {content_published}
ACTIONS REQUIRING YOUR APPROVAL: {pending_approvals}

Write a concise brief (under 300 words) that:
1. Celebrates wins
2. Flags what needs attention
3. States clear recommended actions
4. Shows trajectory (up/down vs last week)

Be direct. Speak like a co-founder updating the CEO.
Use bullet points. No fluff.

Return JSON:
{{
  "subject": "GTM Brief: {date}",
  "summary": "...",
  "top_wins": ["..."],
  "attention_needed": ["..."],
  "recommended_actions": ["..."],
  "pipeline_health": "on_track|at_risk|ahead",
  "full_brief": "formatted markdown brief"
}}"""
