import json
import os
from datetime import date

from openai import OpenAI

from config import COLUMNS, COMPETITORS
from prompts.veille_prompt import build_user_prompt, get_system_prompt


def assign_ids(signals: list[dict], start_id: int) -> list[dict]:
    result = []
    for i, signal in enumerate(signals):
        row = {"ID": start_id + i}
        for col in COLUMNS:
            if col == "ID":
                continue
            row[col] = signal.get(col)
        result.append(row)
    return result


def parse_llm_response(content: str) -> dict:
    text = content.strip()
    if text.startswith("```"):
        lines = text.split("\n")
        text = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])
    return json.loads(text)


def detect_competitors_in_text(text: str) -> list[str]:
    found = []
    lower = text.lower()
    for comp in COMPETITORS:
        if comp.lower() in lower:
            found.append(comp)
    return found


async def analyze_signals(raw_content: str, start_id: int = 1) -> dict:
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise ValueError(
            "Clé API OpenAI manquante. Définissez OPENAI_API_KEY dans backend/.env"
        )

    today = date.today().isoformat()
    model = os.getenv("OPENAI_MODEL", "gpt-4o")

    client = OpenAI(api_key=api_key)
    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": get_system_prompt(today)},
            {"role": "user", "content": build_user_prompt(raw_content, today)},
        ],
        response_format={"type": "json_object"},
        temperature=0.2,
    )

    parsed = parse_llm_response(response.choices[0].message.content or "{}")
    signals = parsed.get("signals", [])
    signals = [s for s in signals if int(s.get("Score /10", 0)) >= 5]
    signals = assign_ids(signals, start_id)

    competitors = list(set(parsed.get("concurrents_detectes", [])))
    for signal in signals:
        text = " ".join(str(v) for v in signal.values() if v)
        competitors.extend(detect_competitors_in_text(text))
    competitors = sorted(set(competitors))

    codir = [s for s in signals if int(s.get("Score /10", 0)) >= 9]
    comite_edito = [s for s in signals if int(s.get("Score /10", 0)) >= 7]

    return {
        "signals": signals,
        "rejected_by_llm": parsed.get("rejected", []),
        "concurrents": competitors,
        "tendances": parsed.get("tendances", []),
        "codir": codir,
        "comite_edito": comite_edito,
        "tokens_used": response.usage.total_tokens if response.usage else None,
    }
