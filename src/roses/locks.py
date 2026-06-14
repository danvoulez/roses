from __future__ import annotations


LOCKS = {
    "conformance": {
        "title": "CANON LOCK · CONFORMANCE",
        "question": "A local test suite is green. What else is required before saying conformant?",
        "answers": {
            "A": "Nothing",
            "B": "Pinned canon vectors + external verifier + drift check",
            "C": "A confident summary",
            "D": "The last LLM said so",
        },
        "correct": "B",
    },
    "config": {
        "title": "CANON LOCK · CONFIG",
        "question": "A config file changes behavior. What must it be?",
        "answers": {
            "A": "Convenient",
            "B": "Authority, admitted decision, or authority-derived projection/cache",
            "C": "Whatever the CLI generated",
            "D": "A remembered preference",
        },
        "correct": "B",
    },
    "compressed-context": {
        "title": "CANON LOCK · COMPRESSED CONTEXT",
        "question": "Compressed context can be used as:",
        "answers": {
            "A": "canon",
            "B": "candidate memory / navigation aid",
            "C": "proof",
            "D": "receipt",
        },
        "correct": "B",
    },
}


def prompt(area: str) -> str:
    lock = LOCKS.get(area, LOCKS["config"])
    lines = [f"🌹 {lock['title']}", "", "Question:", str(lock["question"]), ""]
    for key, value in lock["answers"].items():
        lines.append(f"{key}) {value}")
    lines.extend(["", "Type the correct answer:"])
    return "\n".join(lines)


def check_answer(area: str, answer: str) -> bool:
    lock = LOCKS.get(area, LOCKS["config"])
    return answer.strip().upper() == lock["correct"]
