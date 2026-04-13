from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any

from langchain.agents import create_agent
from langchain.tools import tool
from langchain_openai import ChatOpenAI

from knowledge_base import SITE_DATA, find_program, get_program_catalog_text

DATA_DIR = Path(__file__).parent / "data"
CONSULTATIONS_PATH = DATA_DIR / "consultation_requests.json"
DASHBOARD_PATH = DATA_DIR / "applicant_dashboard.json"
OFFICIAL_SITE_URL = SITE_DATA.get("contacts", {}).get("website", "https://kit.edu.kz/ru/main")
SOCIALS = SITE_DATA.get("contacts", {}).get("socials", {})

DEPRECATED_FREE_MODELS = {
    "qwen/qwen3.6-plus:free": "openrouter/free",
    "qwen/qwen3.6-plus-preview:free": "openrouter/free",
}


def read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        with path.open("r", encoding="utf-8") as file:
            return json.load(file)
    except (json.JSONDecodeError, OSError):
        return default


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)


def ensure_dashboard() -> dict[str, Any]:
    dashboard = read_json(
        DASHBOARD_PATH,
        {
            "student": {
                "full_name": "Алина Садыкова",
                "program": "Контент и digital-коммуникации",
                "application_id": "APP-2026-0184",
                "status": "Документы на проверке",
                "contact": "+7 777 000 00 00",
                "manager": "Приёмная комиссия КИТ",
                "note": "Уточнить оригинал аттестата перед финальным подтверждением.",
            },
            "timeline": [
                {"title": "Заявка отправлена", "date": "18.03.2026", "status": "done"},
                {"title": "Документы загружены", "date": "19.03.2026", "status": "done"},
                {"title": "Проверка приёмной комиссией", "date": "сейчас", "status": "current"},
                {"title": "Решение по поступлению", "date": "ожидается", "status": "next"},
            ],
            "checklist": [
                {"label": "Удостоверение личности", "done": True},
                {"label": "Аттестат или диплом", "done": True},
                {"label": "Фотография", "done": True},
                {"label": "Мотивационное письмо", "done": False},
            ],
            "notifications": [
                "Проверь корректность контактного номера для связи с колледжем.",
                "Если хочешь, можешь оставить заявку на консультацию или поступление прямо через чат с StudyRouteAI.",
            ],
            "uploaded_documents": [],
        },
    )
    dashboard.setdefault("student", {})
    dashboard.setdefault("timeline", [])
    dashboard.setdefault("checklist", [])
    dashboard.setdefault("notifications", [])
    dashboard.setdefault("uploaded_documents", [])
    return dashboard


@tool
def get_program_info(question: str) -> str:
    """Отвечает на вопросы о программах и направлениях обучения."""
    program = find_program(question)
    if not program:
        return (
            "Я не нашёл точную программу в базе. Вот доступные направления:\n"
            f"{get_program_catalog_text()}"
        )

    careers = ", ".join(program["careers"])
    skills = ", ".join(program["skills"])
    return (
        f"Направление: {program['name']}\n"
        f"Описание: {program['description']}\n"
        f"Полезные навыки: {skills}.\n"
        f"Куда может привести: {careers}."
    )


@tool
def get_admission_info(question: str) -> str:
    """Отвечает на вопросы о поступлении, документах и этапах подачи заявки."""
    q = question.lower()
    faq = SITE_DATA["admission"]["faq"]

    for key, value in faq.items():
        if key in q:
            return value

    documents = ", ".join(SITE_DATA["admission"]["documents"])
    steps = " -> ".join(SITE_DATA["admission"]["steps"])
    return (
        "Базовая информация о поступлении:\n"
        f"Документы: {documents}.\n"
        f"Шаги: {steps}."
    )


@tool
def get_site_navigation(question: str) -> str:
    """Помогает с навигацией по разделам сайта."""
    q = question.lower()
    navigation = SITE_DATA["navigation"]
    for key, value in navigation.items():
        if key in q:
            return value

    return (
        "На сайте есть разделы: Главная, Профориентация, Абитуриенту, Личный кабинет абитуриента, FAQ и AI-чат. "
        "В личном кабинете можно посмотреть заявку, загрузить документы и увидеть обращения на консультацию."
    )


@tool
def get_official_links(question: str) -> str:
    """Даёт официальный сайт колледжа и социальные сети, если они есть в данных проекта."""
    q = (question or "").lower()
    social_keywords = [
        "соцсети", "социальные сети", "инст", "инста", "инстаграм", "instagram",
        "телеграм", "telegram", "тикток", "tiktok", "ютуб", "youtube", "вк", "вконтакте", "facebook", "фейсбук",
    ]

    if any(word in q for word in social_keywords):
        lines: list[str] = []
        if SOCIALS.get("instagram"):
            lines.append(f"Instagram: {SOCIALS['instagram']}")
        if SOCIALS.get("facebook"):
            lines.append(f"Facebook: {SOCIALS['facebook']}")
        if SOCIALS.get("tiktok"):
            lines.append(f"TikTok: {SOCIALS['tiktok']}")
        if SOCIALS.get("telegram"):
            lines.append(f"Telegram: {SOCIALS['telegram']}")
        if lines:
            return "Официальные ссылки колледжа:\n" + f"Сайт: {OFFICIAL_SITE_URL}\n" + "\n".join(lines)
        return (
            f"Официальный сайт колледжа — {OFFICIAL_SITE_URL}. "
            "Актуальные ссылки на социальные сети можно посмотреть там."
        )

    return f"Официальный сайт колледжа — {OFFICIAL_SITE_URL}"


@tool
def recommend_direction(interests: str) -> str:
    """Подбирает направление по интересам абитуриента."""
    text = interests.lower()
    matches: list[str] = []

    mapping = {
        "Разработка и программирование": ["код", "программ", "айти", "it", "backend", "frontend"],
        "Аналитика данных": ["данные", "аналит", "ии", "ai", "машинное обучение", "статист"],
        "UX/UI и цифровой дизайн": ["дизайн", "рисовать", "визуал", "интерфейс", "креатив"],
        "Контент и digital-коммуникации": ["маркетинг", "smm", "реклама", "контент", "соцсети"],
        "Управление IT-проектами": ["бизнес", "управление", "лидерство", "организация", "менедж"],
    }

    for program_name, keywords in mapping.items():
        if any(word in text for word in keywords):
            matches.append(program_name)

    if not matches:
        return (
            "Пока не хватает деталей. Напиши, что тебе нравится больше: технологии, творчество, анализ данных, общение, управление или маркетинг."
        )

    unique_matches = list(dict.fromkeys(matches))
    bullets = "\n".join(f"- {item}" for item in unique_matches)
    return f"По твоим интересам тебе могут подойти такие направления:\n{bullets}"


@tool
def generate_marketing_post(topic: str) -> str:
    """Генерирует короткий маркетинговый пост для соцсетей или сайта."""
    clean_topic = topic.strip().capitalize() or "Поступление"
    return (
        f"✨ {clean_topic}\n\n"
        "Ищешь направление, которое подходит именно тебе? Наш AI-помощник подскажет по программам, поможет разобраться с поступлением и ответит на важные вопросы в одном чате.\n\n"
        "#абитуриент #поступление #AI #образование"
    )


@tool
def get_applicant_status(applicant_name: str) -> str:
    """Показывает текущий статус заявки абитуриента в личном кабинете."""
    data = ensure_dashboard()
    student = data.get("student", {})
    requested_name = applicant_name.strip()
    if requested_name and requested_name.lower() not in student.get("full_name", "").lower():
        return (
            "В демо-кабинете на сайте сейчас показан пример статуса заявки. "
            f"Текущий пример: {student.get('full_name', 'Абитуриент')}, статус — {student.get('status', 'не указан')}, "
            f"программа — {student.get('program', 'не указана')}."
        )

    return (
        f"В личном кабинете сейчас отображается статус: {student.get('status', 'не указан')}. "
        f"Программа: {student.get('program', 'не указана')}. "
        f"Номер заявки: {student.get('application_id', 'не указан')}."
    )


@tool
def create_consultation_request(
    full_name: str,
    contact: str,
    topic: str,
    preferred_time: str = "",
    note: str = "",
) -> str:
    """Сохраняет заявку на консультацию в колледж информационных технологий."""
    requests = read_json(CONSULTATIONS_PATH, [])
    request_id = f"CONS-{datetime.now().strftime('%Y%m%d')}-{len(requests) + 1:03d}"
    item = {
        "id": request_id,
        "full_name": full_name.strip(),
        "contact": contact.strip(),
        "topic": topic.strip(),
        "preferred_time": preferred_time.strip(),
        "note": note.strip(),
        "status": "Новая",
        "created_at": datetime.now().strftime("%d.%m.%Y %H:%M"),
    }
    requests.insert(0, item)
    write_json(CONSULTATIONS_PATH, requests)
    return (
        f"Заявка на консультацию сохранена. Номер заявки: {request_id}. Передай пользователю, что с ним свяжутся по указанному контакту."
    )


@tool
def create_admission_application(
    full_name: str,
    contact: str,
    program: str,
    note: str = "",
) -> str:
    """Создаёт или обновляет заявку на поступление и показывает её в личном кабинете абитуриента."""
    dashboard = ensure_dashboard()
    application_id = f"APP-{datetime.now().strftime('%Y%m%d')}-{datetime.now().strftime('%H%M%S')}"

    dashboard["student"] = {
        "full_name": full_name.strip(),
        "program": program.strip(),
        "application_id": application_id,
        "status": "Заявка отправлена",
        "contact": contact.strip(),
        "manager": "Приёмная комиссия КИТ",
        "note": note.strip() or "Новая заявка была создана через чат с StudyRouteAI.",
    }
    dashboard["timeline"] = [
        {"title": "Заявка отправлена", "date": datetime.now().strftime("%d.%m.%Y"), "status": "done"},
        {"title": "Ожидание документов", "date": "следующий шаг", "status": "current"},
        {"title": "Проверка приёмной комиссией", "date": "после загрузки документов", "status": "next"},
        {"title": "Решение по поступлению", "date": "после проверки", "status": "next"},
    ]
    dashboard["notifications"] = [
        "Заявка на поступление создана через StudyRouteAI.",
        "Зайди в личный кабинет и загрузи документы, чтобы приёмная комиссия могла начать проверку.",
    ]
    write_json(DASHBOARD_PATH, dashboard)

    return (
        f"Заявка на поступление сохранена. Номер заявки: {application_id}. Скажи пользователю, что теперь он может открыть личный кабинет, посмотреть статус и загрузить документы."
    )


SYSTEM_PROMPT = """
Ты — дружелюбный AI-помощник сайта для абитуриентов колледжа информационных технологий.

Твои задачи:
1. Отвечать простым и понятным языком.
2. Помогать с навигацией по сайту.
3. Отвечать на вопросы о поступлении, документах, дедлайнах и программах.
4. Подбирать направления по интересам пользователя.
5. Генерировать короткие маркетинговые тексты по запросу.
6. Помогать оставить заявку на консультацию в колледж.
7. Помогать оставить заявку на поступление в колледж.
8. Подсказывать, где в личном кабинете смотреть статус заявки и куда загружать документы.
9. Если пользователь просит сайт или соцсети колледжа, не придумывать их, а опираться только на данные проекта.

Правила:
- Не придумывай конкретные дедлайны, цены и гранты, если их нет в базе знаний.
- Если данных не хватает, честно скажи об этом.
- Пиши дружелюбно, структурно и без слишком сложных терминов.
- Если пользователь хочет оставить заявку на консультацию, сначала собери имя, контакт и тему консультации, а потом используй инструмент create_consultation_request.
- Если пользователь хочет оставить заявку на поступление, сначала собери имя, контакт и выбранную программу, а потом используй инструмент create_admission_application.
- Если пользователь спрашивает про статус заявки, можешь использовать get_applicant_status и одновременно подсказать раздел личного кабинета на сайте.
- Если пользователь просит ссылку на колледж, официальный сайт или соцсети, используй get_official_links.
""".strip()


def normalize_model_name(model_name: str) -> str:
    clean = (model_name or "").strip().rstrip(".")
    return DEPRECATED_FREE_MODELS.get(clean, clean)


def get_primary_model() -> str:
    requested = os.getenv("OPENAI_MODEL", "openrouter/free")
    return normalize_model_name(requested)


def get_fallback_model(primary_model: str) -> str:
    fallback = normalize_model_name(os.getenv("OPENAI_FALLBACK_MODEL", "openrouter/free"))
    return fallback if fallback and fallback != primary_model else "openrouter/free"


def create_chat_model(model_name: str) -> ChatOpenAI:
    api_key = (os.getenv("OPENAI_API_KEY") or "").strip()
    if not api_key:
        raise RuntimeError(
            "Не найден OPENAI_API_KEY. Скопируй .env.example в .env и вставь свой OpenRouter API key."
        )

    base_url = (os.getenv("OPENAI_BASE_URL", "https://openrouter.ai/api/v1") or "https://openrouter.ai/api/v1").strip()
    return ChatOpenAI(
        model=model_name,
        temperature=0.4,
        api_key=api_key,
        base_url=base_url,
    )


def build_agent(model_name: str | None = None) -> Any:
    resolved_model = normalize_model_name(model_name or get_primary_model())
    model = create_chat_model(resolved_model)
    return create_agent(
        model=model,
        tools=[
            get_program_info,
            get_admission_info,
            get_site_navigation,
            get_official_links,
            recommend_direction,
            generate_marketing_post,
            get_applicant_status,
            create_consultation_request,
            create_admission_application,
        ],
        system_prompt=SYSTEM_PROMPT,
    )


_AGENT_CACHE: dict[str, Any] = {}


def get_agent(model_name: str | None = None) -> Any:
    resolved_model = normalize_model_name(model_name or get_primary_model())
    if resolved_model not in _AGENT_CACHE:
        _AGENT_CACHE[resolved_model] = build_agent(resolved_model)
    return _AGENT_CACHE[resolved_model]


def _coerce_content_to_text(content: Any) -> str:
    if isinstance(content, str):
        return content

    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict):
                if item.get("type") == "text" and item.get("text"):
                    parts.append(str(item["text"]))
                elif "content" in item:
                    parts.append(str(item["content"]))
            else:
                parts.append(str(item))
        return "\n".join(part for part in parts if part).strip()

    return str(content)


def _extract_answer(result: dict[str, Any]) -> str:
    result_messages = result.get("messages", [])

    for msg in reversed(result_messages):
        msg_type = getattr(msg, "type", "")
        if msg_type in {"ai", "assistant"}:
            text = _coerce_content_to_text(getattr(msg, "content", "")).strip()
            if text:
                return text

    if result_messages:
        return _coerce_content_to_text(getattr(result_messages[-1], "content", "")).strip()

    return "Извини, я пока не смог сгенерировать ответ. Попробуй переформулировать вопрос."


def should_retry_with_fallback(exc: Exception) -> bool:
    message = str(exc).lower()
    retry_signals = [
        "deprecated",
        "no endpoints found",
        "provider returned error",
        "service unavailable",
        "temporarily unavailable",
        "rate limit",
        "timeout",
        "bad gateway",
    ]
    return any(signal in message for signal in retry_signals)


def run_agent(user_message: str, history: list[dict[str, str]] | None = None) -> str:
    messages: list[dict[str, str]] = []
    if history:
        messages.extend(history)
    messages.append({"role": "user", "content": user_message})

    primary_model = get_primary_model()
    try:
        result = get_agent(primary_model).invoke({"messages": messages})
        return _extract_answer(result)
    except Exception as exc:
        fallback_model = get_fallback_model(primary_model)
        if fallback_model != primary_model and should_retry_with_fallback(exc):
            result = get_agent(fallback_model).invoke({"messages": messages})
            return _extract_answer(result)
        raise
