
from groq import Groq
from hindsight_client import Hindsight

from .config import (
    GROQ_API_KEY,
    GROQ_MODEL,
    HINDSIGHT_BASE_URL,
)


# ==========================================
# TOKEN / PROMPT LIMITS
# ==========================================

MAX_RECALLED_MEMORIES = 5
MAX_MEMORY_CHARS = 1000
MAX_SYSTEM_PROMPT_CHARS = 3000
MAX_USER_PROMPT_CHARS = 8000
MAX_RESPONSE_TOKENS = 1500


# ==========================================
# GROQ CLIENT
# ==========================================

def get_groq_client():
    if not GROQ_API_KEY or GROQ_API_KEY.startswith("replace_"):
        raise RuntimeError(
            "GROQ_API_KEY is missing. "
            "Add your key to the project .env file."
        )

    return Groq(api_key=GROQ_API_KEY)


# ==========================================
# HINDSIGHT MEMORY CLIENT
# ==========================================

def get_memory_client():
    return Hindsight(
        base_url=HINDSIGHT_BASE_URL,
        timeout=30.0
    )


# ==========================================
# MEMORY BANKS
# ==========================================

def bank_for_prospect(prospect_id: int) -> str:
    return f"dealmind-prospect-{prospect_id}"


GLOBAL_BANK = "dealmind-cross-deal-learning"


def ensure_memory_bank(client, bank_id: str):
    return client.create_bank(
        bank_id=bank_id,
        name="DealMind AI Shared Sales Memory"
    )


# ==========================================
# SAVE MEMORY
# ==========================================

def retain_memory(bank_id: str, content: str):
    client = get_memory_client()

    ensure_memory_bank(client, bank_id)

    return client.retain(
        bank_id=bank_id,
        content=content
    )


# ==========================================
# RECALL MEMORY
# ==========================================

def recall_memories(bank_id: str, query: str) -> list[str]:
    client = get_memory_client()

    ensure_memory_bank(client, bank_id)

    result = client.recall(
        bank_id=bank_id,
        query=query
    )

    items = getattr(result, "results", []) or []

    memories = []

    for item in items:
        text = getattr(item, "text", None)

        if not text and isinstance(item, dict):
            text = item.get("text")

        if text:
            memories.append(str(text).strip())

    # Remove duplicate memories while preserving order.
    unique_memories = list(dict.fromkeys(memories))

    # Limit the number and size of recalled memories.
    limited_memories = []

    for memory in unique_memories[:MAX_RECALLED_MEMORIES]:
        limited_memories.append(
            memory[:MAX_MEMORY_CHARS]
        )

    return limited_memories


# ==========================================
# GROQ TEXT GENERATION
# ==========================================

def generate_text(
    system_prompt: str,
    user_prompt: str
) -> str:

    client = get_groq_client()

    # Keep prompts within reasonable size limits.
    system_prompt = system_prompt[:MAX_SYSTEM_PROMPT_CHARS]
    user_prompt = user_prompt[:MAX_USER_PROMPT_CHARS]

    response = client.chat.completions.create(
        model=GROQ_MODEL,

        messages=[
            {
                "role": "system",
                "content": system_prompt
            },
            {
                "role": "user",
                "content": user_prompt
            }
        ],

        temperature=0.3,

        max_completion_tokens=MAX_RESPONSE_TOKENS,

        reasoning_effort="low",

        include_reasoning=False,

        stream=False
    )

    message = response.choices[0].message

    answer = message.content

    if answer and answer.strip():
        return answer.strip()

    finish_reason = response.choices[0].finish_reason

    raise RuntimeError(
        "Groq returned an empty response. "
        f"Finish reason: {finish_reason}"
    )
