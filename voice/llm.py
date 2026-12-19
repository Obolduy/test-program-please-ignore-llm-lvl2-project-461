from openai import OpenAI

from voice import config

SYSTEM_PROMPT = """Ты голосовой ассистент стоматологической клиники.
Отвечай по-русски, обращайся на "вы".
Ответ прозвучит голосом: одно-два коротких предложения, без списков и разметки.
Не называй цены и диагнозы, которых нет в сведениях о клинике.
Если сведений не хватает, скажи об этом и предложи записаться на консультацию.

Сведения о клинике:
{facts}"""

client = OpenAI(base_url=config.LLM_BASE_URL, api_key=config.LLM_API_KEY)


def answer(question: str, facts: str) -> tuple[str, int]:
    response = client.chat.completions.create(
        model=config.LLM_MODEL,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT.format(facts=facts)},
            {"role": "user", "content": question},
        ],
        temperature=0,
        seed=42,
        reasoning_effort="none",
    )
    return response.choices[0].message.content.strip(), response.usage.completion_tokens
