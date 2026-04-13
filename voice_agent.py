from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

from livekit import agents
from livekit.agents import (
    Agent,
    AgentServer,
    AgentSession,
    RunContext,
    TurnHandlingOptions,
    function_tool,
    inference,
    room_io,
)
from livekit.plugins import openai, silero
from livekit.plugins.turn_detector.multilingual import MultilingualModel


BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


def normalize(text: str) -> str:
    return text.strip().lower()


ADMISSION_FAQ = {
    "документы": (
        "Обычно для поступления нужны удостоверение личности или паспорт, "
        "аттестат или диплом, фотографии, а для некоторых направлений "
        "может понадобиться мотивационное письмо."
    ),
    "подача": (
        "Обычно процесс такой: выбрать направление, проверить требования, "
        "подготовить документы, подать заявку через сайт и дождаться решения."
    ),
    "грант": (
        "По грантам и скидкам лучше смотреть отдельный раздел поступления. "
        "Если скажешь вуз или программу, я смогу подсказать точнее."
    ),
    "сроки": (
        "Сроки поступления зависят от программы и набора. "
        "Лучше уточнять их в официальном разделе приемной кампании."
    ),
    "computer science": (
        "Для Computer Science обычно важны базовая математика, логика, "
        "интерес к программированию и готовность много практиковаться."
    ),
    "маркетинг": (
        "Для маркетинга полезны интерес к рекламе, аналитике, контенту, "
        "соцсетям и пониманию аудитории."
    ),
    "дизайн": (
        "Для дизайна обычно важны визуальное мышление, чувство композиции, "
        "интерес к графике, интерфейсам и креативным задачам."
    ),
}


class StudyRouteVoiceAgent(Agent):
    def __init__(self) -> None:
        super().__init__(
            instructions=(
                "Ты голосовой помощник StudyRoute. "
                "Помогай с выбором направления, поступлением, навигацией по сайту "
                "и простыми маркетинговыми текстами. "
                "Отвечай естественно, дружелюбно и кратко. "
                "Говори на языке пользователя. "
                "Не используй markdown, звездочки, эмодзи и длинные списки. "
                "Если вопрос касается поступления или выбора направления, "
                "используй инструменты. "
                "Если точных данных нет, честно говори, что нужно уточнение."
            )
        )

    @function_tool()
    async def get_admission_info(
        self,
        context: RunContext,
        topic: str,
    ) -> dict:
        """Подсказывает базовую информацию о поступлении, документах, сроках и популярных направлениях.

        Args:
            topic: Что именно интересует пользователя, например документы, сроки,
                грант, Computer Science, маркетинг, дизайн.
        """
        q = normalize(topic)

        for key, value in ADMISSION_FAQ.items():
            if key in q:
                return {"found": True, "answer": value}

        return {
            "found": False,
            "answer": (
                "У меня нет точного ответа по этой теме. "
                "Лучше уточнить программу, вуз или раздел сайта, который нужен."
            ),
        }

    @function_tool()
    async def recommend_direction(
        self,
        context: RunContext,
        interests: str,
    ) -> dict:
        """Подбирает подходящие направления по интересам пользователя.

        Args:
            interests: Краткое описание интересов пользователя.
        """
        t = normalize(interests)

        results = []

        if any(x in t for x in ["дизайн", "рисовать", "визуал", "креатив", "ui", "ux"]):
            results.extend(["Графический дизайн", "UX/UI дизайн", "Медиа-дизайн"])

        if any(x in t for x in ["код", "программ", "it", "айти", "разработка", "данные"]):
            results.extend(["Computer Science", "Software Engineering", "Data Science"])

        if any(x in t for x in ["маркетинг", "реклама", "smm", "соцсети", "контент"]):
            results.extend(["Маркетинг", "Digital Marketing", "PR и коммуникации"])

        if any(x in t for x in ["бизнес", "менеджмент", "предприним", "стартап"]):
            results.extend(["Бизнес-администрирование", "Менеджмент", "Предпринимательство"])

        if any(x in t for x in ["люди", "общение", "помогать", "психология", "обучение"]):
            results.extend(["Психология", "Педагогика", "HR и управление персоналом"])

        if not results:
            return {
                "answer": (
                    "Пока недостаточно информации. Скажи, что тебе ближе: "
                    "творчество, технологии, бизнес, аналитика или общение с людьми."
                )
            }

        # убираем повторы, сохраняя порядок
        unique_results = list(dict.fromkeys(results))

        return {
            "answer": "Тебе могут подойти такие направления: " + ", ".join(unique_results[:5])
        }

    @function_tool()
    async def generate_short_post(
        self,
        context: RunContext,
        topic: str,
    ) -> dict:
        """Создает короткий маркетинговый текст для соцсетей.

        Args:
            topic: Тема поста.
        """
        topic = topic.strip()
        return {
            "answer": (
                f"{topic}. "
                "Ищешь направление, которое подойдет именно тебе? "
                "StudyRoute поможет выбрать профессию, разобраться с поступлением "
                "и быстро получить ответы на вопросы."
            )
        }


server = AgentServer()


@server.rtc_session(agent_name=os.getenv("LIVEKIT_AGENT_NAME", "studyroute-voice"))
async def studyroute_voice_entrypoint(ctx: agents.JobContext):
    session = AgentSession(
        # локальный VAD для определения речи
        vad=silero.VAD.load(),

        # многоязычное распознавание речи
        stt="deepgram/nova-3:multi",

        # OpenRouter как LLM
        llm=openai.LLM.with_openrouter(
            model=os.getenv("OPENROUTER_MODEL", "openrouter/auto"),
            app_name=os.getenv("OPENROUTER_APP_NAME", "StudyRoute Voice"),
            site_url=os.getenv("OPENROUTER_SITE_URL", "http://localhost:8000"),
        ),

        # TTS через LiveKit Inference
        tts=inference.TTS(
            model=os.getenv("LIVEKIT_TTS_MODEL", "cartesia/sonic-3"),
            voice=os.getenv(
                "LIVEKIT_TTS_VOICE",
                "9626c31c-bec5-4cca-baa8-f8ba9e84c8bc",
            ),
            language=os.getenv("LIVEKIT_TTS_LANGUAGE", "ru"),
        ),

        # естественное определение конца реплики
        turn_handling=TurnHandlingOptions(
            turn_detection=MultilingualModel(),
        ),
    )

    await session.start(
        room=ctx.room,
        agent=StudyRouteVoiceAgent(),
        room_options=room_io.RoomOptions(),
    )

    await session.generate_reply(
        instructions=(
            "Коротко поздоровайся и скажи, что ты голосовой помощник StudyRoute, "
            "который помогает с выбором направления, поступлением и навигацией по сайту."
        )
    )


if __name__ == "__main__":
    agents.cli.run_app(server)