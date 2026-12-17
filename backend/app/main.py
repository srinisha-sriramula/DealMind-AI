
from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from sqlalchemy import select
import re
import unicodedata

from .database import Base, engine, get_db
from .models import Prospect, Interaction, DealOutcome
from .schemas import (
    ProspectCreate,
    InteractionCreate,
    OutcomeCreate,
    AIRequest
)
from .services import (
    bank_for_prospect,
    GLOBAL_BANK,
    retain_memory,
    recall_memories,
    generate_text
)
from .config import GROQ_API_KEY, HINDSIGHT_BASE_URL


# ==================================================
# DATABASE AND APPLICATION SETUP
# ==================================================

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="DealMind AI API",
    version="0.3.0",
    description="Memory-powered sales intelligence agent"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)


SYSTEM = """
You are DealMind AI, an evidence-first sales intelligence assistant.

Your job is to help sales teams make better decisions using
actual historical customer interactions and deal outcomes.

RULES:

1. Never invent customer facts, deal outcomes, or statistics.
2. Clearly distinguish historical evidence from recommendations.
3. Never claim a strategy caused a win unless the evidence supports it.
4. Never invent prices, discounts, percentages, or payment terms.
5. If evidence is limited, explicitly say so.
6. Never describe a failed strategy as successful.
7. Be concise, practical, and professional.
8. Use clear Markdown headings and properly formatted lists.
"""


# ==================================================
# HELPER FUNCTIONS
# ==================================================

def prospect_dict(p: Prospect):
    return {
        "id": p.id,
        "name": p.name,
        "company": p.company,
        "role": p.role,
        "email": p.email,
        "deal_value": p.deal_value,
        "stage": p.stage,
        "interactions": [
            {
                "id": i.id,
                "notes": i.notes,
                "objection": i.objection,
                "next_step": i.next_step,
                "created_at": (
                    i.created_at.isoformat()
                    if i.created_at else None
                )
            }
            for i in p.interactions
        ]
    }


def get_prospect_or_404(db: Session, prospect_id: int):
    p = db.get(Prospect, prospect_id)

    if not p:
        raise HTTPException(
            status_code=404,
            detail="Prospect not found"
        )

    return p


def clean_words(text: str):
    text = unicodedata.normalize("NFKD", text.lower())

    words = re.findall(r"[a-z0-9]+", text)

    stop_words = {
        "about", "their", "there", "which", "would",
        "could", "should", "based", "previous",
        "customer", "prospect", "strategy", "recommend",
        "recommendation", "historical", "experience",
        "deal", "deals", "situation", "using", "used",
        "with", "from", "that", "this", "have", "has",
        "were", "been", "being", "they", "them",
        "what", "when", "where", "into", "your",
        "ours", "also", "than", "then", "only"
    }

    return {
        word for word in words
        if len(word) > 2 and word not in stop_words
    }


def expand_keywords(words: set[str]):
    """
    Expand common sales terms so similar concepts
    can be matched even when different wording is used.
    """

    synonyms = {
        "price": {"pricing", "cost", "expensive", "affordable"},
        "pricing": {"price", "cost", "expensive", "affordable"},
        "payment": {"billing", "monthly", "upfront"},
        "payments": {"billing", "monthly", "upfront"},
        "billing": {"payment", "monthly", "annual"},
        "annual": {"yearly", "subscription"},
        "yearly": {"annual", "subscription"},
        "budget": {"afford", "affordable", "cost"},
        "afford": {"budget", "affordable", "cost"},
        "expensive": {"price", "pricing", "cost"},
        "monthly": {"billing", "payment"},
        "upfront": {"payment", "annual"},
        "subscription": {"annual", "monthly", "billing"}
    }

    expanded = set(words)

    for word in words:
        expanded.update(synonyms.get(word, set()))

    return expanded


def calculate_relevance(query_words: set[str], evidence: str):
    evidence_words = expand_keywords(clean_words(evidence))

    return len(query_words.intersection(evidence_words))


def normalize_text(text: str):
    return " ".join(
        unicodedata.normalize("NFKD", text.lower()).split()
    )


def make_deal_evidence(outcome: DealOutcome, prospect: Prospect):
    interactions = list(prospect.interactions)

    # Keep customer statements, planned next steps, and the
    # strategy recorded with the final outcome clearly separate.
    interaction_notes = " ".join(
        item.notes or ""
        for item in interactions
        if item.notes
    ) or "None recorded."

    customer_objections = " ".join(
        item.objection or ""
        for item in interactions
        if item.objection
    ) or "None recorded."

    planned_next_steps = " ".join(
        item.next_step or ""
        for item in interactions
        if item.next_step
    ) or "None recorded."

    return (
        f"Customer: {prospect.name}. "
        f"Company: {prospect.company}. "
        f"Role: {prospect.role}. "
        f"Deal value: {prospect.deal_value}. "
        f"Customer interaction notes: {interaction_notes}. "
        f"Customer objections: {customer_objections}. "
        f"Planned next steps (not proof that the steps were completed): "
        f"{planned_next_steps}. "
        f"Strategy recorded with deal outcome (the strategy documented "
        f"as used): {outcome.strategy_used or 'Not recorded'}. "
        f"Recorded outcome: {outcome.outcome.upper()}. "
        f"Outcome notes (the documented result/reason): "
        f"{outcome.notes or 'None recorded'}."
    )


def is_won(outcome: str):
    return str(outcome).strip().lower() == "won"


# ==================================================
# HEALTH CHECK
# ==================================================

@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "groq_key_configured": bool(
            GROQ_API_KEY
            and not GROQ_API_KEY.startswith("replace_")
        ),
        "hindsight_url": HINDSIGHT_BASE_URL,
        "memory_required": True
    }


# ==================================================
# CUSTOMER MANAGEMENT
# ==================================================

@app.get("/api/prospects")
def list_prospects(db: Session = Depends(get_db)):
    prospects = db.scalars(
        select(Prospect).order_by(Prospect.id.desc())
    ).all()

    return [prospect_dict(p) for p in prospects]


@app.post("/api/prospects")
def create_prospect(
    payload: ProspectCreate,
    db: Session = Depends(get_db)
):
    p = Prospect(**payload.model_dump())

    db.add(p)
    db.commit()
    db.refresh(p)

    return prospect_dict(p)


@app.get("/api/prospects/{prospect_id}")
def get_prospect(
    prospect_id: int,
    db: Session = Depends(get_db)
):
    return prospect_dict(
        get_prospect_or_404(db, prospect_id)
    )


# ==================================================
# SAVE CUSTOMER INTERACTION
# ==================================================

@app.post("/api/prospects/{prospect_id}/interactions")
def add_interaction(
    prospect_id: int,
    payload: InteractionCreate,
    db: Session = Depends(get_db)
):
    p = get_prospect_or_404(db, prospect_id)

    item = Interaction(
        prospect_id=prospect_id,
        **payload.model_dump()
    )

    db.add(item)
    db.commit()
    db.refresh(item)

    memory_text = (
        f"Sales interaction for {p.name} at {p.company}. "
        f"Notes: {payload.notes}. "
        f"Objection: {payload.objection or 'Not specified'}. "
        f"Next step: {payload.next_step or 'Not specified'}."
    )

    memory_saved = False
    memory_warning = None

    try:
        retain_memory(
            bank_for_prospect(p.id),
            memory_text
        )
        memory_saved = True

    except Exception as exc:
        memory_warning = str(exc)

    return {
        "saved": True,
        "memory_saved": memory_saved,
        "memory_warning": memory_warning,
        "interaction_id": item.id,
        "prospect": prospect_dict(p)
    }


# ==================================================
# AI CALL PREPARATION
# ==================================================

@app.post("/api/prospects/{prospect_id}/prepare")
def prepare_call(
    prospect_id: int,
    payload: AIRequest,
    db: Session = Depends(get_db)
):
    p = get_prospect_or_404(db, prospect_id)

    try:
        memories = recall_memories(
            bank_for_prospect(p.id),
            (
                f"Prepare for the next sales call with {p.name}. "
                "Recall requirements, objections, budget, "
                "commitments, decision makers and unresolved questions."
            )
        )

    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail=f"Hindsight recall failed: {exc}"
        )

    if not memories:
        raise HTTPException(
            status_code=400,
            detail="No Hindsight memories found for this prospect yet."
        )

    prompt = (
        f"Prospect: {p.name}, {p.company}, role {p.role}, "
        f"deal value {p.deal_value}.\n\n"
        "Retrieved Hindsight memories:\n- "
        + "\n- ".join(memories[:5])
    )

    prompt += (
        f"\nAdditional context: {payload.extra_context}\n\n"
        "Create a call briefing with:\n"
        "1. Remembered facts\n"
        "2. Unresolved concerns\n"
        "3. Recommended agenda\n"
        "4. Suggested opening\n"
        "5. Questions to ask\n"
        "Include a short Evidence section. "
        "Do not infer unsupported facts."
    )

    try:
        answer = generate_text(SYSTEM, prompt)

    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Groq request failed: {exc}"
        )

    return {
        "answer": answer,
        "memories_used": memories[:5],
        "memory_count": min(len(memories), 5)
    }


# ==================================================
# AI FOLLOW-UP EMAIL
# ==================================================

@app.post("/api/prospects/{prospect_id}/followup")
def create_followup(
    prospect_id: int,
    payload: AIRequest,
    db: Session = Depends(get_db)
):
    p = get_prospect_or_404(db, prospect_id)

    try:
        memories = recall_memories(
            bank_for_prospect(p.id),
            (
                f"Relevant history and commitments for writing "
                f"a personalized follow-up email to {p.name} "
                f"at {p.company}."
            )
        )

    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail=f"Hindsight recall failed: {exc}"
        )

    if not memories:
        raise HTTPException(
            status_code=400,
            detail="No memories found. Add an interaction first."
        )

    prompt = (
        f"Write a concise, personalized follow-up email "
        f"for {p.name} at {p.company}.\n"
        "Retrieved memories:\n- "
        + "\n- ".join(memories[:5])
    )

    prompt += (
        f"\nNew call context: {payload.extra_context}\n"
        "Include a useful subject line. Address only known concerns. "
        "Never invent pricing, product capabilities or promises."
    )

    try:
        answer = generate_text(SYSTEM, prompt)

    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Groq request failed: {exc}"
        )

    return {
        "answer": answer,
        "memories_used": memories[:5],
        "memory_count": min(len(memories), 5)
    }


# ==================================================
# RECORD DEAL OUTCOME
# ==================================================

@app.post("/api/prospects/{prospect_id}/outcome")
def record_outcome(
    prospect_id: int,
    payload: OutcomeCreate,
    db: Session = Depends(get_db)
):
    p = get_prospect_or_404(db, prospect_id)

    outcome = DealOutcome(
        prospect_id=prospect_id,
        **payload.model_dump()
    )

    p.stage = (
        "Won" if is_won(payload.outcome) else "Lost"
    )

    db.add(outcome)
    db.commit()
    db.refresh(outcome)

    prior_context = " | ".join(
        (
            f"Interaction: {i.notes}; "
            f"objection: {i.objection or 'not specified'}; "
            f"next step: {i.next_step or 'not specified'}"
        )
        for i in p.interactions
    ) or "No interaction notes were recorded."

    memory_text = (
        f"Historical deal outcome for {p.name} at {p.company}. "
        f"{prior_context}. "
        f"Strategy used: {payload.strategy_used}. "
        f"Outcome: {payload.outcome.upper()}. "
        f"Notes: {payload.notes or 'None'}."
    )

    customer_memory_saved = False
    shared_memory_saved = False
    memory_warnings = []

    try:
        retain_memory(
            bank_for_prospect(p.id),
            memory_text
        )
        customer_memory_saved = True

    except Exception as exc:
        memory_warnings.append(
            f"Customer memory: {exc}"
        )

    try:
        retain_memory(
            GLOBAL_BANK,
            memory_text
        )
        shared_memory_saved = True

    except Exception as exc:
        memory_warnings.append(
            f"Shared memory: {exc}"
        )

    return {
        "saved": True,
        "outcome": payload.outcome,
        "customer_memory_saved": customer_memory_saved,
        "shared_memory_saved": shared_memory_saved,
        "memory_warning": (
            " | ".join(memory_warnings)
            if memory_warnings else None
        ),
        "message": (
            "Deal outcome saved to the database. "
            "Memory retention status is included in the response."
        )
    }


# ==================================================
# CROSS-DEAL INTELLIGENCE
# ==================================================

@app.post("/api/intelligence/recommend")
def cross_deal_recommend(
    payload: AIRequest,
    db: Session = Depends(get_db)
):
    situation = payload.extra_context.strip()

    if not situation:
        raise HTTPException(
            status_code=400,
            detail="Describe the new prospect's situation."
        )

    # --------------------------------------------------
    # STEP 1: Retrieve shared Hindsight memories.
    # --------------------------------------------------

    try:
        hindsight_memories = recall_memories(
            GLOBAL_BANK,
            situation
        )

    except Exception:
        hindsight_memories = []

    # --------------------------------------------------
    # STEP 2: Retrieve structured historical outcomes.
    # SQLite is the source of truth for WON / LOST.
    # --------------------------------------------------

    try:
        rows = db.execute(
            select(DealOutcome, Prospect).join(
                Prospect,
                DealOutcome.prospect_id == Prospect.id
            )
        ).all()

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Could not retrieve historical outcomes: {exc}"
        )

    # --------------------------------------------------
    # STEP 3: Calculate relevance using deal-specific context.
    # Names, company names, roles and deal values are excluded
    # from matching so they cannot make unrelated deals look relevant.
    # --------------------------------------------------

    query_words = expand_keywords(
        clean_words(situation)
    )

    # Remove broad sales/product terms so shared wording cannot make
    # a different objection (for example, pricing) look like CRM evidence.
    generic_words = {
        "sales", "automation", "platform", "customer", "prospect",
        "team", "product", "company", "interested", "wants", "want",
        "need", "needs", "concerned", "concern", "decision", "based",
        "historical", "recorded", "experience", "recommendation",
        "strategy", "strategies", "successful", "successfully",
        "failed", "failure", "outcome", "outcomes", "evidence",
        "previous", "similar", "situation", "system", "existing",
        "proof", "work", "working", "before", "making", "should",
        "next", "steps", "actions", "actually", "used", "planned"
    }
    specific_query_words = query_words - generic_words

    scored_deals = []

    for outcome, prospect in rows:

        evidence = make_deal_evidence(
            outcome,
            prospect
        )

        interaction_text = " ".join(
            (
                f"{item.notes} "
                f"{item.objection or ''} "
                f"{item.next_step or ''}"
            )
            for item in prospect.interactions
        )

        relevance_text = (
            f"{interaction_text} "
            f"{outcome.strategy_used} "
            f"{outcome.notes or ''}"
        )

        score = calculate_relevance(
            specific_query_words,
            relevance_text
        )

        scored_deals.append({
            "score": score,
            "evidence": evidence,
            "outcome": str(outcome.outcome).lower(),
            "prospect_name": prospect.name,
            "company": prospect.company,
            "prospect_id": prospect.id,
            "deal_id": outcome.id
        })

    # --------------------------------------------------
    # STEP 4: Keep one best-matching recorded outcome
    # per customer to avoid counting repeated records as
    # separate evidence for the same customer.
    # --------------------------------------------------

    scored_deals.sort(
        key=lambda item: item["score"],
        reverse=True
    )

    best_deal_per_customer = {}

    for deal in scored_deals:
        customer_id = deal["prospect_id"]

        if customer_id not in best_deal_per_customer:
            best_deal_per_customer[customer_id] = deal

    relevant_deals = [
        deal
        for deal in best_deal_per_customer.values()
        if deal["score"] >= 2
    ][:8]

    # --------------------------------------------------
    # STEP 5: Filter and deduplicate Hindsight memories.
    # SQLite is the canonical source for recorded outcomes.
    # --------------------------------------------------

    known_deal_names = {
        item["prospect_name"].strip().lower()
        for item in relevant_deals
        if item["prospect_name"]
    }

    known_deal_companies = {
        item["company"].strip().lower()
        for item in relevant_deals
        if item["company"]
    }

    relevant_hindsight = []
    seen_memories = set()

    for memory in hindsight_memories:

        memory = str(memory).strip()

        if not memory:
            continue

        normalized = normalize_text(memory)

        if normalized in seen_memories:
            continue

        seen_memories.add(normalized)
        memory_lower = memory.lower()

        # Do not show a second Hindsight copy of a deal
        # already represented by its structured SQLite record.
        belongs_to_recorded_deal = any(
            name in memory_lower
            for name in known_deal_names
            if name
        ) or any(
            company in memory_lower
            for company in known_deal_companies
            if company
        )

        if belongs_to_recorded_deal:
            continue

        memory_score = calculate_relevance(
            query_words,
            memory
        )

        if memory_score < 3:
            continue

        relevant_hindsight.append(memory)

    # --------------------------------------------------
    # STEP 5B: Build the final evidence list.
    # --------------------------------------------------

    combined_evidence = []

    for deal in relevant_deals:
        combined_evidence.append(deal["evidence"])

    for memory in relevant_hindsight:
        combined_evidence.append(
            "Additional relevant Hindsight memory: " + memory
        )

    # --------------------------------------------------
    # STEP 7: Handle missing relevant evidence.
    # --------------------------------------------------

    if not combined_evidence:
        return {
            "answer": (
                "## Not enough relevant historical evidence\n\n"
                "DealMind searched the shared Hindsight memory bank "
                "and recorded deal outcomes, but could not find "
                "sufficiently relevant evidence for this situation.\n\n"
                "Record more customer interactions and deal outcomes "
                "related to this objection before making an "
                "evidence-based recommendation."
            ),
            "memories_used": [],
            "memory_count": 0,
            "hindsight_memories_retrieved": len(hindsight_memories),
            "source": "none",
            "historical_wins": 0,
            "historical_losses": 0,
            "unique_deals_count": 0
        }

    # --------------------------------------------------
    # STEP 8: Separate wins and losses.
    # --------------------------------------------------

    winning_deals = [
        item for item in relevant_deals
        if is_won(item["outcome"])
    ]

    lost_deals = [
        item for item in relevant_deals
        if not is_won(item["outcome"])
    ]

    winning_evidence = "\n".join(
        item["evidence"]
        for item in winning_deals
    ) or "No relevant successful deal outcomes found."

    lost_evidence = "\n".join(
        item["evidence"]
        for item in lost_deals
    ) or "No relevant failed deal outcomes found."

    # --------------------------------------------------
    # STEP 9: Construct evidence-first Groq prompt.
    # --------------------------------------------------

    evidence_text = "\n\n".join(
        f"{index + 1}. {item}"
        for index, item in enumerate(combined_evidence)
    )

    prompt = f"""
You are DealMind AI, an evidence-first sales intelligence agent.

NEW PROSPECT SITUATION:
{situation}

RELEVANT HISTORICAL EVIDENCE:
{evidence_text}

RECORDED SUCCESSFUL DEALS:
{winning_evidence}

RECORDED FAILED DEALS:
{lost_evidence}

YOUR TASK:

Analyze the evidence and prepare a practical recommendation.

For each historical deal, identify the customer's concern and any
planned next step. Then report only the strategy explicitly recorded as
used with the final deal outcome. Do not merge these separate fields.

You must:

1. Identify the relevant historical deals.
2. Compare successful and unsuccessful strategies when both exist.
3. Explain what the recorded outcome notes actually confirm.
4. Recommend an approach supported by the available evidence.
5. Mention customer and company names where available.
6. Explain why the evidence may apply to the new prospect.
7. State the limitations of the evidence.

IMPORTANT EVIDENCE-ACCURACY RULES:

- Only use the historical records provided above.
- Do not invent customer facts, deal outcomes or statistics.
- Do not invent discounts, surcharges, prices or percentages.
- Do not treat a planned next step as proof that the step was completed.
- Do not treat a customer request, objection, or proposed next step
  as a strategy that the sales team actually carried out.
- The field labelled "Strategy recorded with deal outcome" is the
  only recorded description of the strategy used for that outcome.
- Use "Outcome notes" only for the result or reason explicitly recorded.
- Attribute a win or loss to a strategy only when the outcome notes
  explicitly connect that strategy to the result.
- If a planned demonstration appears in interaction history but the
  recorded strategy/outcome notes do not confirm it happened, say it
  was planned or requested, not completed or proven successful.
- If the record does not confirm CRM compatibility, never say that
  compatibility was verified.
- Clearly separate what the customer said, what the sales team planned,
  what strategy was recorded as used, and what outcome was documented.
- Do not claim a specific percentage increase is appropriate unless
  the historical evidence explicitly supports it.
- Do not treat a recommendation as a historical fact.
- Do not claim correlation proves causation.
- If there is only one relevant win or loss, say so.
- If there are no relevant wins or losses, say so.
- Do not mention unrelated customers.
- Do not repeat the same deal twice.
- Do not make unsupported claims about why a deal was won or lost.
- Do not output raw HTML tags such as <br>, <p>, or <ul>.
- In Markdown table cells, separate multiple planned next steps with semicolons.
- Keep planned next steps separate from the strategy recorded as used.

OUTPUT FORMAT:

## 1. Recommendation

Give one clear, practical recommendation.

## 2. Historical evidence

Compare the relevant historical deals in a Markdown table.
Include customer, company, strategy and outcome.

## 3. Successful versus unsuccessful strategies

Explain what the recorded outcomes show.
Do not overstate the evidence.

## 4. Why this recommendation may apply

Connect the historical evidence to the new prospect's situation.

## 5. Limitations

Explain the sample size and any missing information.

Use complete headings and sentences.
"""

    # --------------------------------------------------
    # STEP 10: Generate recommendation.
    # --------------------------------------------------

    try:
        answer = generate_text(
            SYSTEM,
            prompt
        )

    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Groq request failed: {exc}"
        )

    # --------------------------------------------------
    # STEP 11: Return recommendation and evidence.
    # --------------------------------------------------

    if relevant_deals and relevant_hindsight:
        source = "hindsight+sqlite"
    elif relevant_deals:
        source = "sqlite"
    else:
        source = "hindsight"

    return {
        "answer": answer,
        "memories_used": combined_evidence,
        "memory_count": len(combined_evidence),
        "hindsight_memories_retrieved": len(hindsight_memories),
        "source": source,
        "historical_wins": len(winning_deals),
        "historical_losses": len(lost_deals),
        "unique_deals_count": len(relevant_deals)
    }


# ==================================================
# DEMO DATA SEEDING
# ==================================================

@app.post("/api/demo/seed")
def seed_demo(db: Session = Depends(get_db)):

    existing = db.scalars(
        select(Prospect)
    ).all()

    if existing:
        return {
            "created": 0,
            "message": (
                "Database already contains prospects. "
                "No demo data was added."
            )
        }

    examples = [
        {
            "name": "Priya Sharma",
            "company": "Northstar Analytics",
            "role": "Chief Operating Officer",
            "email": "priya@example.com",
            "deal_value": 500000
        },
        {
            "name": "Arjun Mehta",
            "company": "BrightPath Systems",
            "role": "IT Director",
            "email": "arjun@example.com",
            "deal_value": 420000
        },
        {
            "name": "Neha Rao",
            "company": "Vertex Retail",
            "role": "Finance Head",
            "email": "neha@example.com",
            "deal_value": 350000
        }
    ]

    created = []

    for row in examples:
        p = Prospect(**row)

        db.add(p)
        db.commit()
        db.refresh(p)

        created.append(p)

    db.add_all([
        Interaction(
            prospect_id=created[0].id,
            notes=(
                "Liked the workflow demo. Asked how the platform "
                "connects with Salesforce and requested an implementation plan."
            ),
            objection=(
                "Concerned about Salesforce integration and implementation cost"
            ),
            next_step=(
                "Send integration overview and implementation breakdown"
            )
        ),
        Interaction(
            prospect_id=created[1].id,
            notes=(
                "Interested in the product but wanted flexible billing "
                "before making an annual commitment."
            ),
            objection="Annual upfront price felt too high",
            next_step="Compare monthly and annual billing options"
        ),
        Interaction(
            prospect_id=created[2].id,
            notes=(
                "Needed finance approval and asked for a clear ROI "
                "explanation and onboarding cost breakdown."
            ),
            objection="Unclear return on investment",
            next_step="Share ROI assumptions and onboarding cost breakdown"
        )
    ])

    db.add(
        DealOutcome(
            prospect_id=created[1].id,
            outcome="won",
            strategy_used=(
                "Presented a monthly billing option alongside the annual plan"
            ),
            notes=(
                "Customer accepted the more flexible payment structure."
            )
        )
    )

    db.add(
        DealOutcome(
            prospect_id=created[2].id,
            outcome="lost",
            strategy_used=(
                "Sent a generic product brochure without a quantified ROI breakdown"
            ),
            notes=(
                "The finance team did not receive enough evidence to approve the purchase."
            )
        )
    )

    created[1].stage = "Won"
    created[2].stage = "Lost"

    db.commit()

    memory_warnings = []

    memory_records = [
        (
            bank_for_prospect(created[0].id),
            (
                "Priya Sharma at Northstar Analytics liked the workflow demo. "
                "She asked about Salesforce integration and implementation cost. "
                "Next step: send integration overview and implementation breakdown."
            )
        ),
        (
            bank_for_prospect(created[1].id),
            (
                "Arjun Mehta at BrightPath Systems objected to annual upfront "
                "pricing and wanted flexible billing. A monthly billing option "
                "was presented alongside the annual plan. Deal outcome: WON. "
                "Customer accepted the more flexible payment structure."
            )
        ),
        (
            bank_for_prospect(created[2].id),
            (
                "Neha Rao at Vertex Retail needed finance approval and a clear "
                "ROI explanation with onboarding costs. A generic product "
                "brochure was sent without quantified ROI. Deal outcome: LOST. "
                "Finance team lacked enough evidence to approve."
            )
        ),
        (
            GLOBAL_BANK,
            (
                "Historical deal at BrightPath Systems with Arjun Mehta: "
                "objection was annual upfront price felt too high and he wanted "
                "flexible billing. Strategy used: presented a monthly billing "
                "option alongside annual plan. Outcome: WON. Customer accepted "
                "the more flexible payment structure."
            )
        ),
        (
            GLOBAL_BANK,
            (
                "Historical deal at Vertex Retail with Neha Rao: objection was "
                "unclear return on investment and finance approval concerns. "
                "Strategy used: sent a generic product brochure without a "
                "quantified ROI breakdown. Outcome: LOST. Finance team lacked "
                "enough evidence to approve the purchase."
            )
        )
    ]

    for bank_id, memory_text in memory_records:
        try:
            retain_memory(bank_id, memory_text)

        except Exception as exc:
            memory_warnings.append(str(exc))

    return {
        "created": len(created),
        "memory_warnings": memory_warnings,
        "message": (
            "Demo prospects and outcomes were saved. "
            "Memory retention status is included in the response."
        )
    }
