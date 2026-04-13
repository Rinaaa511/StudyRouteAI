from __future__ import annotations

import re
from typing import Any

from knowledge_base import SITE_DATA

CONTACTS: dict[str, Any] = SITE_DATA.get("contacts", {})
SOCIALS: dict[str, str] = CONTACTS.get("socials", {})

LINK_PATTERNS = [
    r"\bсайт\b",
    r"сайт колледжа",
    r"официальн(?:ый|ого) сайт",
    r"скинь.*сайт",
    r"дай.*сайт",
    r"ссылк[ауи].*сайт",
    r"где.*сайт",
    r"контакт",
    r"соц(?:сети| сети)",
    r"социальн(?:ые|ых) сети",
    r"инст(?:а|аграм)",
    r"instagram",
    r"facebook",
    r"фейсбук",
    r"тг",
    r"telegram",
]


def wants_college_links(text: str) -> bool:
    query = text.lower().strip()
    return any(re.search(pattern, query) for pattern in LINK_PATTERNS)


def _social_lines() -> list[str]:
    lines: list[str] = []
    if SOCIALS.get("instagram"):
        lines.append(f"- Instagram: {SOCIALS['instagram']}")
    if SOCIALS.get("facebook"):
        lines.append(f"- Facebook: {SOCIALS['facebook']}")
    if SOCIALS.get("tiktok"):
        lines.append(f"- TikTok: {SOCIALS['tiktok']}")
    if SOCIALS.get("telegram"):
        lines.append(f"- Telegram: {SOCIALS['telegram']}")
    return lines


def build_college_links_reply(text: str) -> str:
    query = text.lower().strip()
    website = CONTACTS.get("website", "")
    phone = CONTACTS.get("admissions_phone", "")
    email = CONTACTS.get("email", "")
    address = CONTACTS.get("address", "")
    social_lines = _social_lines()

    if any(token in query for token in ["инст", "instagram", "facebook", "фейсбук", "соц"]):
        social_block = "\n".join(social_lines) if social_lines else "- Соцсети пока не заполнены в настройках проекта."
        return (
            "Вот официальные соцсети колледжа:\n\n"
            f"{social_block}\n\n"
            f"Сайт колледжа: {website}"
        ).strip()

    base_lines = [
        "Вот официальные ссылки и контакты колледжа:",
        "",
        f"- Сайт: {website}",
    ]
    if phone:
        base_lines.append(f"- Приёмная комиссия: {phone}")
    if email:
        base_lines.append(f"- Email: {email}")
    if address:
        base_lines.append(f"- Адрес: {address}")

    if social_lines:
        base_lines.extend(["", "Социальные сети:", *social_lines])

    return "\n".join(base_lines).strip()
