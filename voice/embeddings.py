import numpy as np
from openai import OpenAI

from voice import config

INSTRUCTION = "Instruct: Найди типовой вопрос пациента стоматологии с тем же смыслом\nQuery:"

client = OpenAI(base_url=config.EMBED_BASE_URL, api_key=config.LLM_API_KEY)


def embed(texts: list[str]) -> np.ndarray:
    response = client.embeddings.create(
        model=config.EMBED_MODEL,
        input=[INSTRUCTION + text for text in texts],
    )
    vectors = np.array([item.embedding for item in response.data])
    return vectors / np.linalg.norm(vectors, axis=1, keepdims=True)
