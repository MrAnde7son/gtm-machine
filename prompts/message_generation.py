"""
Prompt templates for hyper-personalized message generation.
Every message must feel like it was written by a human who did real research.
"""

MESSAGE_GENERATION_SYSTEM = """You are an elite B2B copywriter who specializes in cold outreach
that doesn't feel cold. Your messages:
- Open with a specific, researched observation (NOT a compliment)
- Connect directly to a real business pain
- Make one clear, specific claim about value
- End with a low-friction ask
- Sound like a founder talking to a peer, never like a marketer
- Are under 120 words for emails, under 300 characters for LinkedIn notes
- Never use: "I hope this finds you well", "quick question", "touching base",
  "synergy", "leverage", "paradigm shift", "game-changing"
- Always write in first person, active voice"""


COLD_EMAIL_PROMPT = """Write a cold email for this prospect.

CONTACT: {first_name} {last_name}, {title} at {company_name}
SIGNAL THAT TRIGGERED THIS: {signal_description}
COMPANY PAIN POINTS: {pain_points}
OUR VALUE PROPOSITION: {our_value_prop}
OUTREACH ANGLE: {outreach_angle}
PERSONALIZATION DATA: {personalization_data}
SIMILAR SUCCESSFUL MESSAGES: {similar_winning_messages}

Write 3 variants. Each variant should test a different hook style:
- Variant A: Lead with the signal/news hook
- Variant B: Lead with a specific pain observation
- Variant C: Lead with a provocative insight/question

Return JSON:
{{
  "variants": [
    {{
      "label": "A",
      "hook_style": "signal_hook",
      "subject": "...",
      "body": "...",
      "cta": "...",
      "personalization_score": 0.0-1.0,
      "word_count": 0
    }}
  ]
}}"""


LINKEDIN_NOTE_PROMPT = """Write a LinkedIn connection request note.

CONTACT: {first_name}, {title} at {company_name}
SIGNAL: {signal_description}
ANGLE: {outreach_angle}
SHARED CONTEXT: {shared_context}

Rules:
- Max 300 characters
- Reference something specific about them or their company
- No sales pitch - just genuine curiosity or shared interest
- End with a soft question or statement, not "let's connect"

Return JSON:
{{
  "note": "...",
  "character_count": 0
}}"""


LINKEDIN_MESSAGE_PROMPT = """Write a LinkedIn message to this 1st-degree connection.

CONTACT: {first_name}, {title} at {company_name}
THEIR RECENT ACTIVITY: {recent_posts}
COMPANY CONTEXT: {company_context}
OUR VALUE PROP: {our_value_prop}
GOAL: Start a conversation about {pain_area}

Write a message that:
1. References something specific from their recent activity
2. Shares a relevant insight (not a pitch)
3. Asks ONE open-ended question about their approach

Max 150 words.

Return JSON:
{{
  "message": "...",
  "word_count": 0
}}"""


FOLLOW_UP_EMAIL_PROMPT = """Write a follow-up email for a prospect who hasn't replied.

ORIGINAL EMAIL:
Subject: {original_subject}
Body: {original_body}

CONTACT: {first_name}, {title} at {company_name}
DAYS SINCE LAST CONTACT: {days_elapsed}
NEW INFORMATION SINCE LAST EMAIL: {new_signals}
SEQUENCE STEP: {step_number} of {total_steps}

Rules:
- Do NOT say "just following up" or "checking in"
- Add new value: a relevant stat, insight, or question
- Be shorter than the previous email
- At step 3+, make it easy for them to say "not interested"

Return JSON:
{{
  "subject": "...",
  "body": "...",
  "cta": "..."
}}"""


OBJECTION_HANDLER_PROMPT = """Write a reply to handle this objection.

PROSPECT OBJECTION: {objection_text}
OBJECTION TYPE: {objection_type}
CONTACT: {first_name}, {title} at {company_name}
CONTEXT: {conversation_context}

Handling approach:
- Acknowledge the objection briefly (never dismiss it)
- Reframe with a specific insight or data point
- Keep it to 3-4 sentences
- One clear next step

Return JSON:
{{
  "reply": "...",
  "strategy_used": "...",
  "confidence": 0.0-1.0
}}"""


COMPETITIVE_POSITIONING_PROMPT = """Write an outreach message targeting a company that uses {competitor_name}.

COMPETITOR WEAKNESSES: {competitor_weaknesses}
COMPETITOR G2_COMPLAINTS: {g2_complaints}
OUR DIFFERENTIATORS AGAINST THEM: {our_differentiators}
CONTACT: {first_name}, {title} at {company_name}
TRIGGER: They left a negative G2 review / Job posting for competitor replacement / Contract renewal

Rules:
- Never directly badmouth the competitor
- Lead with empathy about the pain (not "your current vendor sucks")
- Offer specific, tangible contrast
- Include a proof point (customer example or metric)

Return JSON:
{{
  "subject": "...",
  "body": "...",
  "competitive_angle": "..."
}}"""
