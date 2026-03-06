# GTM Machine

> A self-improving AI-driven Go-To-Market engine that autonomously generates inbound and outbound pipeline — without SDRs or traditional marketing.

The system discovers buying signals, researches accounts, finds contacts, writes hyper-personalized outreach, executes campaigns, generates thought-leadership content, monitors competitors, and continuously improves its own messaging through experimentation and learning.

**The founder only intervenes when a meeting is booked or a strategic decision is required.**

---

## 1. High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────────────┐
│                          ORCHESTRATION LAYER                             │
│                    LangGraph Stateful Workflow Engine                    │
│              (outbound_graph  ·  response_graph  ·  scheduler)          │
└──────────┬──────────────────────────────────────────────────────────────┘
           │
           ▼
┌──────────────────────────────────────────────────────────────────────────┐
│                             AGENT LAYER                                   │
│                                                                           │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌─────────────┐ │
│  │ Signal Agent │  │ Account Res. │  │ Contact Disc.│  │ Message Gen.│ │
│  └──────────────┘  └──────────────┘  └──────────────┘  └─────────────┘ │
│                                                                           │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌─────────────┐ │
│  │Response Anal.│  │ Comp. Intel. │  │Content Engine│  │Founder Brief│ │
│  └──────────────┘  └──────────────┘  └──────────────┘  └─────────────┘ │
└──────────────────────────────────────────────────────────────────────────┘
           │
           ▼
┌──────────────────────────────────────────────────────────────────────────┐
│                           DATA / MEMORY LAYER                             │
│                                                                           │
│   PostgreSQL (structured) ·  pgvector (semantic memory)  ·  Redis (cache)│
└──────────────────────────────────────────────────────────────────────────┘
           │
           ▼
┌──────────────────────────────────────────────────────────────────────────┐
│                         EXPERIMENTATION LAYER                             │
│                                                                           │
│         A/B Engine ·  Statistical Significance ·  Playbook Updater       │
└──────────────────────────────────────────────────────────────────────────┘
           │
           ▼
┌──────────────────────────────────────────────────────────────────────────┐
│                          INTEGRATIONS LAYER                               │
│                                                                           │
│   Claude API  ·  HubSpot  ·  Smartlead  ·  Apollo  ·  Apify  ·  Slack   │
└──────────────────────────────────────────────────────────────────────────┘
```

---

## 2. System Components

### Signal Engine
**Purpose:** Continuously monitors external data sources to detect when a company is ready to buy.

| | |
|---|---|
| **Inputs** | Job posting feeds, news APIs, G2 reviews, LinkedIn activity, funding databases |
| **Outputs** | Qualified Signal objects with relevance_score and urgency_score |
| **Tools** | Apify actors, RSS feeds, Google News API |
| **Cadence** | Runs at 06:00 daily |

### Lead Intelligence Engine (Account Research)
**Purpose:** Deep-research an account before any outreach is attempted.

| | |
|---|---|
| **Inputs** | Company domain, detected signals |
| **Outputs** | Account profile with pain points, tech stack, ICP score, outreach angle |
| **Tools** | Playwright scraper, Apify, Claude API |
| **Cadence** | Triggered by qualified signals |

### Contact Discovery Engine
**Purpose:** Find the right person to contact at each account.

| | |
|---|---|
| **Inputs** | Researched account, target ICP titles |
| **Outputs** | Enriched contacts with persona profiles and buying roles |
| **Tools** | Apollo.io API, LinkedIn data |
| **Cadence** | Triggered after account research |

### Messaging Engine
**Purpose:** Generate hyper-personalized outreach that feels human.

| | |
|---|---|
| **Inputs** | Account research, contact persona, triggering signal, winning message history |
| **Outputs** | 3 A/B variants per prospect: cold email, LinkedIn note, follow-up sequence |
| **Tools** | Claude API (primary model), vector memory for similar winning messages |
| **Cadence** | Triggered after contact discovery |

### Outbound Execution Engine
**Purpose:** Deliver messages via email and LinkedIn at scale with deliverability controls.

| | |
|---|---|
| **Inputs** | Approved messages, contact email/LinkedIn |
| **Outputs** | Delivery status, open/click/reply tracking |
| **Tools** | Smartlead (email), LinkedIn automation |
| **Controls** | Daily caps (200 email, 50 LinkedIn), warm-up schedules |

### Response Intelligence Engine
**Purpose:** Classify every reply and determine the next best action.

| | |
|---|---|
| **Inputs** | Raw reply text, original message, contact/account context |
| **Outputs** | Classification, sentiment score, objection extraction, follow-up draft |
| **Routing** | Positive/meeting → founder alert; Objection → auto-handler; Unsubscribe → CRM update |

### Inbound Content Engine
**Purpose:** Generate consistent founder thought-leadership content.

| | |
|---|---|
| **Inputs** | Industry RSS feeds, trending topics, competitor news |
| **Outputs** | LinkedIn posts, blog articles, Twitter threads |
| **Cadence** | 1 LinkedIn post/day, 2 long-form pieces/week |

### Competitive Intelligence Engine
**Purpose:** Monitor competitors and generate counter-narratives and battle cards.

| | |
|---|---|
| **Inputs** | Competitor websites, G2 reviews, job postings, press releases |
| **Outputs** | Battle cards, counter-narratives, displacement campaign triggers |
| **Cadence** | Full scan every Monday; alert-based on change detection |

### Experimentation Engine
**Purpose:** Run continuous A/B tests on every message variable.

| | |
|---|---|
| **Variables** | Subject lines, hooks, pain framing, CTAs, personas, signals |
| **Method** | Fisher's exact test, minimum n=50 per variant |
| **Threshold** | p < 0.05 AND ≥10% relative lift to promote winner |

### Learning Engine
**Purpose:** Aggregate learnings across all campaigns and update playbooks.

| | |
|---|---|
| **Inputs** | Campaign stats, reply classifications, experiment results |
| **Outputs** | Updated playbooks (new version), top insights report |
| **Cadence** | Weekly learning cycle every Monday 18:00 |

---

## 3. Agent Definitions

### Market Signal Agent (`agents/signal_agent.py`)

```
Role:      Detect buying intent signals from external data sources
Inputs:    Keywords, competitor domains, target account list
Outputs:   Qualified Signal objects
Decision:  relevance_score >= 0.6 AND urgency_score >= 0.4 to qualify
Model:     claude-haiku (fast, low cost for classification)
```

**Example signal detection prompt:**
```
Analyze this content and determine if it contains a buying signal for
a security compliance automation product targeting B2B SaaS companies.

Signal detected: Company posted CISO role + Compliance Manager role
Signal type: job_posting
Strength: HIGH
Relevance: 0.92
```

---

### Account Research Agent (`agents/account_research_agent.py`)

```
Role:      Deep-research an account to enable hyper-personalization
Inputs:    Company domain, signals list
Outputs:   Account with pain_points, tech_stack, icp_score, outreach_angle
Decision:  ICP score < 0.6 → skip outreach; tier A (>0.8) → prioritize
Model:     claude-sonnet (primary, complex reasoning)
```

---

### Contact Discovery Agent (`agents/contact_discovery_agent.py`)

```
Role:      Find and enrich target contacts at a given account
Inputs:    Researched account, target ICP titles
Outputs:   Ranked contacts with persona profiles and buying roles
Decision:  Decision maker > Champion > Influencer (priority order)
Tools:     Apollo.io search + LinkedIn enrichment
```

---

### Message Generation Agent (`agents/message_generation_agent.py`)

```
Role:      Write hyper-personalized outreach messages
Inputs:    Account research, contact persona, signal, winning message history
Outputs:   3 A/B variants (email or LinkedIn)
Decision:  Score < 0.7 personalization → require human approval
Model:     claude-sonnet (primary for quality)
```

---

### Response Analysis Agent (`agents/response_analysis_agent.py`)

```
Role:      Classify replies and determine next best action
Inputs:    Original message, reply text, contact/account context
Outputs:   Classification, sentiment, objections, recommended action
Routing:
  POSITIVE / MEETING REQUEST  →  Immediate Slack alert to founder
  OBJECTION                   →  Auto-generate handler, send to founder for review
  OUT OF OFFICE               →  Schedule follow-up after return date
  UNSUBSCRIBE / NEGATIVE      →  Mark in CRM, end sequence
```

---

### Competitive Intelligence Agent (`competitive_intel/monitor.py`)

```
Role:      Monitor competitors and generate strategic counter-intelligence
Inputs:    Competitor domains, G2 slugs, RSS feeds
Outputs:   Battle cards, counter-narratives, change alerts
Detection: Diff positioning/features vs previous scan → alert if severity=HIGH
```

---

### Content Creation Agent (`content_engine/engine.py`)

```
Role:      Generate founder thought-leadership content
Inputs:    Trending topics, RSS headlines, performance data from previous posts
Outputs:   LinkedIn posts, blog drafts, newsletter content
Voice:     Direct, opinionated, practitioner-first, contrarian when warranted
```

---

### Founder Briefing Agent (`agents/founder_briefing_agent.py`)

```
Role:      Compile daily executive brief for the founder
Inputs:    All daily metrics, signals, experiments, competitor alerts
Outputs:   Slack message with key wins, attention items, and recommended actions
Cadence:   Daily at 18:00
```

---

## 4. Data Models

### Account
```json
{
  "id": "uuid",
  "name": "Acme Corp",
  "domain": "acme.com",
  "industry": "fintech",
  "employee_count": 250,
  "icp_score": 0.87,
  "pain_points": ["manual compliance evidence", "audit prep overhead"],
  "tech_stack": [{"category": "monitoring", "tools": ["Datadog", "PagerDuty"]}],
  "research_summary": "Fast-growing fintech with recent SOC2 compliance requirement...",
  "outreach_angle": "Lead with their recent SOC2 audit announcement",
  "competitors_used": ["Drata"],
  "crm_id": "hubspot_123"
}
```

### Contact
```json
{
  "id": "uuid",
  "account_id": "uuid",
  "first_name": "Jane",
  "last_name": "Smith",
  "email": "jane@acme.com",
  "title": "VP of Security",
  "seniority": "vp",
  "buying_role": "decision_maker",
  "persona_label": "Compliance-Stressed VP Security",
  "persona_summary": "Jane leads a 3-person security team... spending 60% of time on audit prep...",
  "linkedin_url": "https://linkedin.com/in/janesmith"
}
```

### Signal
```json
{
  "id": "uuid",
  "account_id": "uuid",
  "signal_type": "job_posting",
  "strength": "high",
  "title": "Acme Corp hiring CISO",
  "description": "Posted senior CISO role, indicating security investment...",
  "relevance_score": 0.92,
  "urgency_score": 0.85,
  "detected_at": "2024-01-15T06:12:00Z"
}
```

### Message
```json
{
  "id": "uuid",
  "account_id": "uuid",
  "contact_id": "uuid",
  "signal_id": "uuid",
  "channel": "email",
  "sequence_step": 1,
  "variant_id": "v_b",
  "subject": "Saw you're hiring a CISO, Jane",
  "body": "Hi Jane, noticed Acme just posted a CISO role...",
  "personalization_score": 0.91,
  "status": "sent",
  "reply_classification": "positive",
  "sentiment_score": 0.75
}
```

### Experiment
```json
{
  "id": "uuid",
  "name": "Subject line: curiosity vs specificity",
  "hypothesis": "Specific subject lines get +15% more replies from VP Security",
  "variable_tested": "subject_line",
  "status": "completed",
  "variants": [
    {"label": "A", "sample_size": 87, "conversions": 7, "conversion_rate": 0.080, "is_control": true},
    {"label": "B", "sample_size": 91, "conversions": 17, "conversion_rate": 0.187, "is_winner": true}
  ],
  "significance": 0.0043,
  "winner_variant_id": "v_b"
}
```

---

## 5. Workflows

### Daily Outbound Pipeline

```
06:00  ┌─────────────────────────────────────────┐
       │  Signal Detection                         │
       │  • Scan job boards for ICP hiring signals │
       │  • Scan news for funding/leadership change│
       │  • Check G2 for competitor churn signals  │
       └────────────────────┬────────────────────┘
                            │ qualified signals
07:00  ┌────────────────────▼────────────────────┐
       │  Account Research (parallel)              │
       │  • Scrape website + about + pricing       │
       │  • Collect recent news + job postings     │
       │  • Score ICP fit (skip if < 0.6)          │
       └────────────────────┬────────────────────┘
                            │ researched accounts
08:00  ┌────────────────────▼────────────────────┐
       │  Contact Discovery                        │
       │  • Apollo.io query by ICP titles          │
       │  • Verify emails                          │
       │  • Generate contact personas              │
       │  • Rank by buying role                    │
       └────────────────────┬────────────────────┘
                            │ contacts with personas
09:00  ┌────────────────────▼────────────────────┐
       │  Message Generation                       │
       │  • Retrieve similar winning messages      │
       │  • Generate 3 A/B variants                │
       │  • Score personalization                  │
       │  • Flag if approval required              │
       └────────────────────┬────────────────────┘
                            │
10:00  ┌────────────────────▼────────────────────┐
       │  Approval Gate                            │
       │  • Auto-send if score ≥ 0.9               │
       │  • Slack approval for borderline messages │
       └────────────────────┬────────────────────┘
                            │ approved messages
       ┌────────────────────▼────────────────────┐
       │  Outbound Execution                       │
       │  • Add to Smartlead campaign              │
       │  • Respect daily send caps                │
       │  • Record in CRM + DB                     │
       └─────────────────────────────────────────┘

14:00  ┌─────────────────────────────────────────┐
       │  Response Analysis                        │
       │  • Classify all new replies               │
       │  • Route: positive → founder alert        │
       │  • Route: objection → handler draft       │
       │  • Store winning messages in vector DB    │
       └─────────────────────────────────────────┘

17:00  ┌─────────────────────────────────────────┐
       │  Learning Loop (weekly)                   │
       │  • Aggregate campaign stats               │
       │  • Extract messaging learnings            │
       │  • Update playbooks with winning patterns │
       │  • Retire underperforming sequences       │
       └─────────────────────────────────────────┘

18:00  ┌─────────────────────────────────────────┐
       │  Founder Brief                            │
       │  • Metrics (sent, replies, meetings)      │
       │  • Top signals today                      │
       │  • Experiment results                     │
       │  • Competitor alerts                      │
       │  • Items requiring founder decision       │
       └─────────────────────────────────────────┘
```

### Inbound Content Pipeline

```
Morning ──► Trend Detection (RSS + News + LinkedIn trending)
         ──► Identify 5 content opportunities
         ──► Generate 2 posts (LinkedIn) + 1 long-form (weekly)
         ──► Send to founder via Slack for approval
         ──► Schedule approved content

Weekly  ──► Analyze engagement metrics on published posts
         ──► Identify highest-performing hooks and topics
         ──► Update content strategy based on patterns
```

### Competitive Intelligence Pipeline

```
Monday  ──► Scrape all competitor websites (diff vs last week)
         ──► Collect new G2/Capterra reviews
         ──► Analyze job postings for strategic signals
         ──► Detect changes in positioning or features
         ──► Alert founder if severity = HIGH
         ──► Update battle cards
         ──► Refresh counter-narratives
         ──► Trigger displacement campaigns if applicable
```

### Experiment Lifecycle

```
New Campaign → create_experiment(variants=[A, B])
             → record_exposure() per send
             → record_conversion() per positive reply
             → analyze() when n ≥ 50 per variant
             → If p < 0.05 AND lift ≥ 10%: promote_winner_to_playbook()
             → Notify founder of result
             → Old playbook version archived
             → New playbook version activated
```

---

## 6. Prompt Templates

### Cold Email (3 Variants)

```
Variant A – Signal Hook:
"Subject: Saw Acme just posted a CISO role

Hi Jane,
Noticed you're building out a security leadership function at Acme.
Companies at your stage typically hit a wall right before their
first enterprise sale – when SOC2 prep goes from a checkbox
to a 6-month nightmare.

We help teams like yours cut audit prep time by 70% without
hiring a compliance team.

Worth a 20-min call this week?

[First name]"
```

```
Variant B – Pain Observation:
"Subject: The SOC2 problem every Series B fintech hits

Hi Jane,
Fintech companies at Acme's scale almost always face the same
bottleneck: security controls are documented once, then drift.
Evidence collection becomes someone's full-time job.

We automate that entire layer – continuous monitoring, evidence
collection, and audit-ready reports. Permanently.

15 minutes to show you what that looks like for a company your size?

[First name]"
```

```
Variant C – Provocative Insight:
"Subject: Hiring more engineers won't fix this

Hi Jane,
Counter-intuitive take: adding security headcount typically
makes compliance harder, not easier. More systems = more
evidence to collect manually.

The teams that scale fastest right now are the ones that automated
evidence collection before they hired their 10th engineer.

Happy to share exactly how they did it.

[First name]"
```

### LinkedIn Connection Request (< 300 chars)

```
"Hi Jane – saw Acme just posted a CISO role. I work with
security teams at Series B fintechs navigating their first
enterprise audits. Curious what's been your biggest friction
point going into SOC2?"
```

### Objection Handler (Timing)

```
OBJECTION: "We're not looking at this until Q3."

REPLY: "Totally fair – Q3 is when most teams start scrambling.
The ones I've seen struggle are the ones who start the audit
process and realize their control gaps in week 1.

If you're open to a quick diagnostic now, I can tell you in
20 minutes whether you'd actually face issues in Q3.
No pitch. Just useful."
```

---

## 7. Competitive Intelligence System

### What Gets Monitored

| Source | What We Extract |
|--------|----------------|
| Competitor homepage | Positioning statement, ICP claims, feature hierarchy |
| /pricing page | Pricing model, tiers, enterprise vs SMB focus |
| Blog/announcements | New features, partnerships, customer wins |
| Job postings | Engineering focus areas = roadmap signals |
| G2/Capterra reviews | Customer complaints, switching intent, use cases |
| LinkedIn news | Funding, headcount growth, leadership hires |

### Change Detection Logic

```
Every Monday:
1. Scrape fresh data → compare against stored snapshot
2. LLM diff analysis → identify what changed
3. Severity scoring:
   - HIGH: Pricing change, new ICP, major new feature
   - MEDIUM: Messaging shift, minor feature update
   - LOW: Blog post, minor copy change
4. HIGH severity → immediate Slack alert to founder
5. All changes → update battle card
```

### Battle Card Structure

```
vs [CompetitorName]

THEIR POSITIONING: "All-in-one GRC platform for enterprise"
OUR COUNTER: "They built for compliance teams. We built for engineering teams."

TOP 3 WHY WE WIN:
1. Native integrations vs CSV imports
   Proof: "98% of our customers go live in <1 week"
   Demo: Show integration setup taking 3 minutes

2. Continuous monitoring vs point-in-time snapshots
   Proof: "Customers detect control drift 14 days before audits"
   Demo: Show real-time monitoring dashboard

3. Developer-friendly API vs compliance-team UI
   Proof: "Average 4.2 hours saved per engineer per week"
   Demo: Show API docs and Slack integration

TRAP QUESTIONS TO PLANT:
- "How does [Competitor] handle control drift between audits?"
- "What's their average implementation time for a company your size?"
- "Do they integrate with [their specific tool]?"

LANDMINES:
- Ask about implementation timeline (theirs is 6-12 weeks)
- Ask about engineer workflow (their UI requires compliance team)
```

---

## 8. Inbound Content Engine

### Content Principles

1. **Hook first**: Line 1 makes people stop scrolling
2. **Teach before pitching**: Every post teaches something real
3. **Contrarian when backed by data**: Challenge conventional wisdom
4. **Short sentences**: Maximum 12 words per sentence
5. **No jargon**: Write like you're texting a smart friend
6. **End with engagement bait**: Question or bold statement that drives comments

### Content Calendar Structure

| Day | Format | Theme |
|-----|--------|-------|
| Monday | Hot take post | Challenge conventional security wisdom |
| Tuesday | Research finding | Data-backed insight about the market |
| Wednesday | Story | A specific company's compliance journey |
| Thursday | List post | Tactical tips (e.g., "5 things before your SOC2") |
| Friday | Engagement question | What's your biggest compliance headache? |

### Sample Posts by Type

**Hot Take:**
```
Most CISOs are solving the wrong problem.

They hire. They buy tools. They write policies.

Then audit season hits and they're back to
copying screenshots into spreadsheets.

The issue isn't headcount.
The issue is every tool generates evidence differently
and someone has to reconcile it manually.

Until you fix that, you're just adding more
screenshots to collect.

What's your biggest evidence collection headache?
```

**Research Finding:**
```
We analyzed 200 SOC2 audit timelines.

The #1 predictor of audit failure wasn't missing controls.

It was this: companies that started gathering evidence
less than 8 weeks before their audit date.

The average time to collect and reconcile evidence?
11 weeks for companies with 50-200 employees.

What does your current evidence collection process look like?

#security #compliance #soc2
```

---

## 9. Experimentation & Learning Loop

### What Gets Tested

| Variable | Variants Tested | Primary Metric |
|----------|----------------|----------------|
| Subject lines | Curiosity vs Specific vs Question | Open rate |
| Email hooks | Signal / Pain / Insight / Story | Reply rate |
| Pain framing | Cost / Risk / Competitive / Status | Positive reply rate |
| CTA style | Soft ask / Direct ask / No ask | Meeting rate |
| Sequence length | 2 / 3 / 4 / 5 steps | Meeting rate / unsubscribe rate |
| Persona targeting | CISO / VP Eng / CEO | Reply rate by title |

### Statistical Approach

```python
# Fisher's exact test for conversion rate comparison
from scipy import stats

# Example: Control (A) vs Test (B)
# A: 87 sends, 7 replies (8.0%)
# B: 91 sends, 17 replies (18.7%)

table = [[7, 80], [17, 74]]
_, p_value = stats.fisher_exact(table, alternative="less")
# p_value = 0.0043 → SIGNIFICANT

lift = (0.187 - 0.080) / 0.080  # = 133% lift
# lift > 10% threshold → PROMOTE WINNER
```

### Playbook Update Flow

```
Experiment concludes → winner found
   │
   ├─ LLM extracts winning PRINCIPLE (not just the text)
   │  "Specific pain references outperform curiosity gaps for VP Security"
   │
   ├─ New playbook version created (version N+1)
   │  - Step 1 body_template updated with winning structure
   │  - Winning principle stored in playbook metadata
   │
   ├─ Old playbook version archived (is_active = False)
   │
   ├─ Winning message stored in vector memory
   │  (for future retrieval in similar contexts)
   │
   └─ Founder notified with lift stats and winning principle
```

---

## 10. Technology Stack

```
┌──────────────────────────────────────────────────────────────┐
│                      APPLICATION LAYER                        │
│  Python 3.11  ·  LangGraph 0.2  ·  Pydantic v2  ·  asyncio  │
└──────────────────────────────────────────────────────────────┘

┌──────────────────────────────────────────────────────────────┐
│                         AI / LLM                              │
│  Claude Sonnet 4.6 (reasoning)  ·  Claude Haiku 4.5 (fast)   │
│  Voyage AI (embeddings)                                        │
└──────────────────────────────────────────────────────────────┘

┌──────────────────────────────────────────────────────────────┐
│                        DATA LAYER                             │
│  PostgreSQL + pgvector  ·  Redis (caching/queue)              │
│  SQLAlchemy 2.0 (async ORM)  ·  Alembic (migrations)         │
└──────────────────────────────────────────────────────────────┘

┌──────────────────────────────────────────────────────────────┐
│                      OUTREACH TOOLS                           │
│  Smartlead (email sequences + deliverability)                  │
│  LinkedIn automation (cookie-based or Sales Nav API)           │
│  Apollo.io (contact discovery + enrichment)                    │
└──────────────────────────────────────────────────────────────┘

┌──────────────────────────────────────────────────────────────┐
│                      SCRAPING & DATA                          │
│  Apify (LinkedIn, G2, news, job boards)                        │
│  Playwright (JS-heavy sites)                                   │
│  BeautifulSoup4  ·  feedparser (RSS)                          │
└──────────────────────────────────────────────────────────────┘

┌──────────────────────────────────────────────────────────────┐
│                      CRM & NOTIFICATIONS                      │
│  HubSpot CRM (companies, contacts, deals)                      │
│  Slack (founder alerts + approval gates)                       │
└──────────────────────────────────────────────────────────────┘

┌──────────────────────────────────────────────────────────────┐
│                       INFRASTRUCTURE                          │
│  Docker  ·  Celery (task queue)  ·  schedule (cron)           │
│  structlog (structured logging)  ·  tenacity (retry logic)    │
└──────────────────────────────────────────────────────────────┘
```

### Component Interaction

```
Scheduler triggers workflow
  → LangGraph StateGraph executes nodes
  → Each node calls an Agent
  → Agent uses LLM Client (Anthropic) for reasoning
  → Agent uses scraper/Apollo/Apify for data collection
  → Results stored in Postgres via SQLAlchemy
  → Personas/messages embedded and stored in pgvector
  → Messages queued in Smartlead via API
  → Approvals/alerts sent via Slack SDK
  → CRM synced via HubSpot API
```

---

## 11. Repository Structure

```
gtm-machine/
│
├── main.py                       # CLI entry point
├── pyproject.toml                # Dependencies
├── .env.example                  # Environment variables template
│
├── config/
│   ├── __init__.py
│   └── settings.py               # Pydantic settings (ICP, API keys, thresholds)
│
├── data_models/
│   ├── __init__.py
│   ├── schemas.py                # Pydantic data models (Account, Contact, Signal, ...)
│   └── database.py               # SQLAlchemy ORM + async session
│
├── agents/
│   ├── __init__.py
│   ├── base_agent.py             # Abstract base with LLM + memory access
│   ├── signal_agent.py           # Buying signal detection
│   ├── account_research_agent.py # Deep account research + ICP scoring
│   ├── contact_discovery_agent.py# Contact discovery + persona generation
│   ├── message_generation_agent.py# Personalized message writing
│   ├── response_analysis_agent.py# Reply classification + action routing
│   └── founder_briefing_agent.py # Daily executive brief
│
├── prompts/
│   ├── __init__.py
│   ├── account_research.py       # Account research prompts
│   ├── message_generation.py     # Email/LinkedIn writing prompts
│   ├── content_creation.py       # LinkedIn/blog content prompts
│   ├── competitive_intel.py      # Battle card + counter-narrative prompts
│   └── response_analysis.py      # Reply classification + brief prompts
│
├── tools/
│   ├── __init__.py
│   ├── llm_client.py             # Anthropic client with structured output
│   ├── scraper.py                # Web scraper + Apify client
│   ├── crm.py                    # HubSpot CRM integration
│   ├── outreach.py               # Smartlead + LinkedIn + Slack
│   └── memory.py                 # pgvector semantic memory store
│
├── workflows/
│   ├── __init__.py
│   └── outbound_workflow.py      # Step-by-step outbound pipeline
│
├── orchestration/
│   ├── __init__.py
│   ├── graph.py                  # LangGraph stateful workflow graphs
│   └── scheduler.py              # Daily cron orchestration
│
├── competitive_intel/
│   ├── __init__.py
│   └── monitor.py                # Competitor monitoring + battle card generation
│
├── content_engine/
│   ├── __init__.py
│   └── engine.py                 # Trend detection + content generation + scheduling
│
├── experiments/
│   ├── __init__.py
│   └── engine.py                 # A/B test lifecycle + playbook promotion
│
└── tests/
    ├── __init__.py
    ├── test_data_models.py        # Schema validation tests
    └── test_experiments.py        # Statistical engine tests
```

---

## 12. Implementation Roadmap

### Phase 1: Outbound Automation (Weeks 1-3)
**Goal:** Send 50 personalized emails/day automatically

- [x] Data models + PostgreSQL schema
- [x] Account research agent (website + news scraping)
- [x] Contact discovery via Apollo.io
- [x] Message generation agent (3 variants)
- [x] Smartlead integration
- [x] Slack approval gates
- [x] HubSpot CRM sync
- [ ] Smartlead webhook for delivery/open/reply tracking
- [ ] End-to-end test with real accounts

**Expected result:** 50-100 personalized emails/day, 10-15% reply rate with real personalization

---

### Phase 2: Signal Intelligence (Weeks 4-5)
**Goal:** Only reach out to accounts showing buying intent

- [x] Signal agent framework
- [x] Job posting signal detection (LinkedIn via Apify)
- [x] News signal detection (funding, leadership changes)
- [x] G2 competitor churn signals
- [ ] Intent data integration (Bombora or G2 Buyer Intent)
- [ ] Signal scoring model tuning
- [ ] Signal → account auto-trigger workflow

**Expected result:** 40% fewer emails sent, 25%+ higher reply rate (better timing)

---

### Phase 3: Learning Loop (Weeks 6-7)
**Goal:** System improves reply rates by 20% month-over-month through experimentation

- [x] Experiment engine (create, track, analyze)
- [x] Fisher's exact test for significance
- [x] Playbook versioning + winner promotion
- [x] Vector memory for winning message retrieval
- [ ] Campaign analytics dashboard
- [ ] Weekly learning reports
- [ ] Playbook A/B test campaigns in Smartlead

**Expected result:** Systematic 10-15% improvement in positive reply rate each month

---

### Phase 4: Inbound Content Engine (Weeks 8-10)
**Goal:** Consistent founder presence generating 5-10 inbound leads/month

- [x] Trend detection from RSS + news
- [x] LinkedIn post generation (founder voice)
- [x] Content approval workflow via Slack
- [ ] LinkedIn API / Buffer integration for scheduling
- [ ] Post performance tracking
- [ ] Content strategy learning loop
- [ ] 2 long-form pieces/week automation

**Expected result:** 500-2,000 LinkedIn impressions/day, 2-5 inbound inquiries/week

---

### Phase 5: Competitive Intelligence (Weeks 11-12)
**Goal:** Real-time awareness of competitor moves, displacement campaigns

- [x] Competitor website monitoring
- [x] G2 review analysis
- [x] Battle card generation
- [x] Counter-narrative generation
- [ ] Change diff storage + history
- [ ] Automated displacement campaign trigger
- [ ] Competitive positioning in outbound messages

**Expected result:** Win rate vs each competitor increases by 15-20% in competitive deals

---

## Getting Started

### Prerequisites
- Python 3.11+
- PostgreSQL 15+ with pgvector extension
- Redis 7+

### Setup

```bash
# Clone and install
git clone https://github.com/your-org/gtm-machine
cd gtm-machine
pip install -e ".[dev]"

# Configure
cp .env.example .env
# Edit .env with your API keys

# Initialize database
python -c "
import asyncio
from data_models.database import create_all_tables
asyncio.run(create_all_tables())
"

# Initialize vector memory
python -c "
import asyncio
from tools.memory import memory
asyncio.run(memory.initialize())
"

# Run tests
pytest tests/ -v

# Run the full pipeline once
python main.py run-once

# Start in production mode (continuous scheduling)
python main.py serve
```

### Environment Variables

See `.env.example` for all required configuration. At minimum you need:
- `ANTHROPIC_API_KEY` – for all AI reasoning
- `DATABASE_URL` – PostgreSQL connection string
- `SLACK_BOT_TOKEN` – for founder notifications

Everything else degrades gracefully: without Apollo you won't get contacts, without Smartlead emails won't be sent, etc.

---

## System Principles Checklist

- [x] **Signal-driven outbound** – only reach companies showing buying intent
- [x] **Deep research before outreach** – account research before first message
- [x] **Hyper-personalized messaging** – score ≥0.7 to auto-send
- [x] **Continuous A/B testing** – every campaign tests a variable
- [x] **Self-improving playbooks** – winners automatically promoted
- [x] **Narrative positioning vs competitors** – battle cards + counter-narratives
- [x] **Human approval gates** – Slack notifications for sensitive actions
- [x] **Modular agent architecture** – each agent has a single responsibility
