import statistics
import time
import uuid

import httpx
import yaml

from voice.config import API_PORT, DATA, STAND_URL

API_URL = f"http://127.0.0.1:{API_PORT}"
STAGES = ["asr", "route", "llm", "tts", "total"]
WAIT_SECONDS = 40


def get_background(api: httpx.Client, session_id: str) -> list[dict]:
    messages = api.get(f"/sessions/{session_id}/messages").json()
    return [message for message in messages if message["kind"] == "background"]


def wait_background(api: httpx.Client, session_id: str, count: int) -> str:
    deadline = time.time() + WAIT_SECONDS
    while time.time() < deadline:
        messages = get_background(api, session_id)
        if len(messages) >= count:
            return messages[count - 1]["text"]
        time.sleep(0.2)
    return "фоновое сообщение не пришло"


def run_turn(api: httpx.Client, session_id: str, turn: dict) -> dict:
    heard = len(get_background(api, session_id))
    wav = (DATA / "scenarios" / turn["audio"]).read_bytes()
    reply = api.post("/turns", data={"session_id": session_id}, files={"audio": wav})
    reply.raise_for_status()
    log = api.get(f"/turns/{reply.json()['turn_id']}").json()

    result = "совпал" if log["source"] == turn["source"] else f"ожидался {turn['source']}"
    print(f"{turn['audio']}: {log['source']} ({result}), {log['latency_ms']['total']} мс")
    print(f"  пациент: {log['transcript']}")
    print(f"  ассистент: {log['text']}")
    if log["source"] == "action":
        print(f"  фон: {wait_background(api, session_id, heard + 1)}")
    return log


def print_summary(logs: list[dict], matched: int) -> None:
    templates = sum(log["source"] == "template" for log in logs)
    print(f"\nИсточник совпал: {matched} из {len(logs)}")
    print(f"Ответы из заготовок: {templates} из {len(logs)} ({templates / len(logs):.0%})")

    print("Задержка по ходам, где этап был:")
    for stage in STAGES:
        values = [log["latency_ms"][stage] for log in logs if log["latency_ms"].get(stage)]
        if values:
            median = statistics.median(values)
            print(f"  {stage}: медиана {median:.0f} мс, максимум {max(values)} мс")

    tokens = [log["llm_tokens"] for log in logs if log["source"] == "generated"]
    if tokens:
        print(f"Токенов LLM на сгенерированный ответ: {statistics.mean(tokens):.0f}")


def main() -> None:
    scenarios = yaml.safe_load((DATA / "scenarios.yaml").read_text(encoding="utf-8"))
    httpx.post(f"{STAND_URL}/reset").raise_for_status()
    logs = []
    matched = 0
    with httpx.Client(base_url=API_URL, timeout=120) as api:
        for scenario in scenarios:
            print(f"\n{scenario['name']}")
            session_id = f"scenario-{uuid.uuid4().hex[:8]}"
            for turn in scenario["turns"]:
                log = run_turn(api, session_id, turn)
                logs.append(log)
                matched += log["source"] == turn["source"]
    print_summary(logs, matched)


if __name__ == "__main__":
    main()
