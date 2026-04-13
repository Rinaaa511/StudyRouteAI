from __future__ import annotations

import json
import os
import shutil
import uuid
from collections import defaultdict
from datetime import datetime
from json import JSONDecodeError
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

try:
    from livekit import api as lkapi
except ImportError:  # pragma: no cover
    lkapi = None

try:
    from agent import run_agent
    AGENT_IMPORT_ERROR: Exception | None = None
except Exception as exc:  # pragma: no cover
    run_agent = None
    AGENT_IMPORT_ERROR = exc

from link_router import build_college_links_reply, wants_college_links

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
DATA_DIR = BASE_DIR / "data"
UPLOADS_DIR = BASE_DIR / "uploads"
CONSULTATIONS_PATH = DATA_DIR / "consultation_requests.json"
DASHBOARD_PATH = DATA_DIR / "applicant_dashboard.json"

load_dotenv(BASE_DIR / ".env")

app = FastAPI(title="StudyRouteAI", version="6.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=UPLOADS_DIR), name="uploads")

SESSION_HISTORY: dict[str, list[dict[str, str]]] = defaultdict(list)
MAX_HISTORY_MESSAGES = 12
MAX_UPLOAD_SIZE_BYTES = 10 * 1024 * 1024
ALLOWED_UPLOAD_EXTENSIONS = {".pdf", ".jpg", ".jpeg", ".png", ".webp", ".doc", ".docx"}
PAGE_MAP = {
    "career-guidance": "career-guidance.html",
    "applicants": "applicants.html",
    "content-system": "content-system.html",
    "faq": "faq.html",
    "applicant-cabinet": "applicant-cabinet.html",
    "voice-call": "voice-call.html",
    # aliases
    "directions": "career-guidance.html",
    "admission": "applicants.html",
    "dashboard": "applicant-cabinet.html",
}


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=3000)
    session_id: str | None = None


class ChatResponse(BaseModel):
    answer: str
    session_id: str


class ClearChatRequest(BaseModel):
    session_id: str | None = None


class LiveKitTokenRequest(BaseModel):
    room_name: str | None = None
    participant_identity: str | None = None
    participant_name: str | None = None
    participant_metadata: str | None = None
    participant_attributes: dict[str, str] | None = None
    room_config: dict[str, Any] | None = None


class ConsultationRequestIn(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    contact: str = Field(..., min_length=3, max_length=200)
    topic: str = Field(..., min_length=2, max_length=200)
    preferred_time: str | None = Field(default="")
    note: str | None = Field(default="")


class AdmissionRequestIn(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    contact: str = Field(..., min_length=3, max_length=200)
    program: str = Field(..., min_length=2, max_length=200)
    note: str | None = Field(default="")


def require_env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise HTTPException(
            status_code=500,
            detail=f"Не найдена переменная окружения {name}. Проверь файл .env.",
        )
    return value



def read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        with path.open("r", encoding="utf-8") as file:
            return json.load(file)
    except (JSONDecodeError, OSError):
        return default



def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)



def file_response(filename: str) -> FileResponse:
    path = STATIC_DIR / filename
    if not path.exists():
        raise HTTPException(status_code=404, detail=f"Файл {filename} не найден.")
    return FileResponse(path)



def validate_uploaded_document(upload: UploadFile) -> None:
    extension = Path(upload.filename or "").suffix.lower()
    if extension not in ALLOWED_UPLOAD_EXTENSIONS:
        allowed = ", ".join(sorted(ALLOWED_UPLOAD_EXTENSIONS))
        raise HTTPException(
            status_code=400,
            detail=f"Неподдерживаемый тип файла. Разрешены: {allowed}",
        )

    upload.file.seek(0, os.SEEK_END)
    size = upload.file.tell()
    upload.file.seek(0)
    if size > MAX_UPLOAD_SIZE_BYTES:
        raise HTTPException(
            status_code=400,
            detail="Файл слишком большой. Максимальный размер — 10 МБ.",
        )



def build_room_config(request_room_config: dict[str, Any] | None):
    if lkapi is None:
        return None

    dispatches: list[lkapi.RoomAgentDispatch] = []
    if isinstance(request_room_config, dict):
        raw_agents = request_room_config.get("agents", [])
        if isinstance(raw_agents, list):
            for item in raw_agents:
                if not isinstance(item, dict):
                    continue
                agent_name = item.get("agent_name") or item.get("agentName")
                metadata = item.get("metadata", "website-voice-call")
                if agent_name:
                    dispatches.append(
                        lkapi.RoomAgentDispatch(agent_name=agent_name, metadata=metadata)
                    )

    if not dispatches:
        dispatches.append(
            lkapi.RoomAgentDispatch(
                agent_name=os.getenv("LIVEKIT_AGENT_NAME", "Jordan-260d"),
                metadata="website-voice-call",
            )
        )

    return lkapi.RoomConfiguration(agents=dispatches)



def list_consultation_requests() -> list[dict[str, Any]]:
    return read_json(CONSULTATIONS_PATH, [])



def create_consultation_request(
    *, full_name: str, contact: str, topic: str, preferred_time: str = "", note: str = ""
) -> dict[str, Any]:
    requests = list_consultation_requests()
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
    return item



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



def save_dashboard(dashboard: dict[str, Any]) -> None:
    write_json(DASHBOARD_PATH, dashboard)



def create_admission_request(*, full_name: str, contact: str, program: str, note: str = "") -> dict[str, Any]:
    dashboard = ensure_dashboard()
    application_id = f"APP-{datetime.now().strftime('%Y%m%d')}-{datetime.now().strftime('%H%M%S')}"
    dashboard["student"] = {
        "full_name": full_name.strip(),
        "program": program.strip(),
        "application_id": application_id,
        "status": "Заявка отправлена",
        "contact": contact.strip(),
        "manager": "Приёмная комиссия КИТ",
        "note": note.strip() or "Новая заявка создана через сайт StudyRouteAI.",
    }
    dashboard["timeline"] = [
        {"title": "Заявка отправлена", "date": datetime.now().strftime('%d.%m.%Y'), "status": "done"},
        {"title": "Ожидание документов", "date": "следующий шаг", "status": "current"},
        {"title": "Проверка приёмной комиссией", "date": "после загрузки документов", "status": "next"},
        {"title": "Решение по поступлению", "date": "после проверки", "status": "next"},
    ]
    dashboard["notifications"] = [
        "Заявка на поступление создана и доступна в личном кабинете.",
        "Загрузи документы, чтобы приёмная комиссия могла начать проверку.",
    ]
    save_dashboard(dashboard)
    return dashboard["student"]



def add_uploaded_document(label: str, upload: UploadFile) -> dict[str, Any]:
    dashboard = ensure_dashboard()
    extension = Path(upload.filename or "").suffix or ".bin"
    safe_name = f"{uuid.uuid4().hex}{extension}"
    target = UPLOADS_DIR / safe_name

    with target.open("wb") as file:
        shutil.copyfileobj(upload.file, file)

    item = {
        "id": uuid.uuid4().hex[:10],
        "label": label,
        "filename": safe_name,
        "original_name": upload.filename or safe_name,
        "uploaded_at": datetime.now().strftime("%d.%m.%Y %H:%M"),
        "url": f"/uploads/{safe_name}",
    }
    dashboard.setdefault("uploaded_documents", []).insert(0, item)

    for checklist_item in dashboard.get("checklist", []):
        if checklist_item.get("label", "").strip().lower() == label.strip().lower():
            checklist_item["done"] = True

    note = f"Документ «{label}» загружен и добавлен в личный кабинет."
    notifications = dashboard.setdefault("notifications", [])
    if note not in notifications:
        notifications.insert(0, note)

    save_dashboard(dashboard)
    return item



def get_dashboard_payload() -> dict[str, Any]:
    dashboard = ensure_dashboard()
    dashboard["consultations"] = list_consultation_requests()[:8]
    return dashboard


@app.get("/")
def index() -> FileResponse:
    return file_response("index.html")


@app.get("/health")
def health() -> dict[str, str]:
    return {
        "status": "ok",
        "model": os.getenv("OPENAI_MODEL", "не указана"),
        "fallback_model": os.getenv("OPENAI_FALLBACK_MODEL", "openrouter/free"),
        "voice_agent": os.getenv("LIVEKIT_AGENT_NAME", "Jordan-260d"),
        "livekit": "available" if lkapi is not None else "not installed",
    }


@app.get("/{page_name}")
def page(page_name: str) -> FileResponse:
    if page_name not in PAGE_MAP:
        raise HTTPException(status_code=404, detail="Страница не найдена.")
    return file_response(PAGE_MAP[page_name])


@app.get("/api/applicant/dashboard")
def applicant_dashboard() -> dict[str, Any]:
    return get_dashboard_payload()


@app.post("/api/applicant/application")
def applicant_application_create(payload: AdmissionRequestIn) -> dict[str, Any]:
    student = create_admission_request(
        full_name=payload.full_name,
        contact=payload.contact,
        program=payload.program,
        note=payload.note or "",
    )
    return {
        "status": "ok",
        "student": student,
        "message": f"Заявка {student['application_id']} сохранена. Открой личный кабинет, чтобы увидеть статус и загрузить документы.",
    }


@app.post("/api/applicant/documents")
async def applicant_documents_upload(
    label: str = Form(...),
    document: UploadFile = File(...),
) -> dict[str, Any]:
    if not document.filename:
        raise HTTPException(status_code=400, detail="Файл не был передан.")
    validate_uploaded_document(document)
    item = add_uploaded_document(label, document)
    return {
        "status": "ok",
        "item": item,
        "message": f"Документ «{item['label']}» загружен и добавлен в личный кабинет.",
    }


@app.get("/api/consultations")
def consultations() -> dict[str, Any]:
    return {"items": list_consultation_requests()}


@app.post("/api/consultations")
def consultations_create(payload: ConsultationRequestIn) -> dict[str, Any]:
    item = create_consultation_request(
        full_name=payload.full_name,
        contact=payload.contact,
        topic=payload.topic,
        preferred_time=payload.preferred_time or "",
        note=payload.note or "",
    )
    return {
        "status": "ok",
        "item": item,
        "message": f"Заявка {item['id']} сохранена. С колледжем можно связаться по указанному контакту.",
    }


@app.post("/api/chat", response_model=ChatResponse)
def chat(payload: ChatRequest) -> ChatResponse:
    session_id = payload.session_id or str(uuid.uuid4())
    user_message = payload.message.strip()

    if not user_message:
        raise HTTPException(status_code=400, detail="Пустое сообщение отправлять нельзя.")

    history = SESSION_HISTORY[session_id][-MAX_HISTORY_MESSAGES:]

    try:
        if wants_college_links(user_message):
            answer = build_college_links_reply(user_message)
        else:
            if run_agent is None:
                detail = "AI-агент недоступен. Установи зависимости из requirements.txt и проверь .env."
                if AGENT_IMPORT_ERROR is not None:
                    detail = f"{detail} Исходная ошибка: {AGENT_IMPORT_ERROR}"
                raise HTTPException(status_code=500, detail=detail)
            answer = run_agent(user_message=user_message, history=history)
    except HTTPException:
        raise
    except Exception as exc:
        message = str(exc)
        lowered = message.lower()
        if "deprecated" in lowered and "qwen/qwen3.6-plus:free" in lowered:
            raise HTTPException(
                status_code=502,
                detail=(
                    "Бесплатная модель qwen/qwen3.6-plus:free больше не поддерживается. "
                    "В .env поставь OPENAI_MODEL=openrouter/free или платный qwen/qwen3.6-plus."
                ),
            ) from exc
        if "no endpoints found" in lowered or "404" in lowered:
            raise HTTPException(
                status_code=502,
                detail=(
                    "Текстовая модель сейчас недоступна. Проверь OPENAI_MODEL в .env. "
                    "Самый безопасный вариант — openrouter/free."
                ),
            ) from exc
        if "402" in lowered or "out of credits" in lowered or "payment required" in lowered:
            raise HTTPException(
                status_code=502,
                detail=(
                    "Для выбранной текстовой модели не хватает кредитов. "
                    "Попробуй OPENAI_MODEL=openrouter/free или пополни баланс OpenRouter."
                ),
            ) from exc
        raise HTTPException(
            status_code=500,
            detail=f"Ошибка при работе AI-агента: {message}",
        ) from exc

    SESSION_HISTORY[session_id].append({"role": "user", "content": user_message})
    SESSION_HISTORY[session_id].append({"role": "assistant", "content": answer})
    SESSION_HISTORY[session_id] = SESSION_HISTORY[session_id][-MAX_HISTORY_MESSAGES:]

    return ChatResponse(answer=answer, session_id=session_id)


@app.post("/api/chat/clear")
def clear_chat(payload: ClearChatRequest) -> dict[str, str]:
    if payload.session_id and payload.session_id in SESSION_HISTORY:
        del SESSION_HISTORY[payload.session_id]
    return {"status": "ok", "message": "История чата очищена."}


@app.post("/api/livekit/token", status_code=201)
async def livekit_token(body: LiveKitTokenRequest) -> dict[str, str]:
    if lkapi is None:
        raise HTTPException(
            status_code=500,
            detail="Пакет livekit-api не установлен. Выполни: pip install livekit-api",
        )

    try:
        livekit_url = require_env("LIVEKIT_URL")
        livekit_api_key = require_env("LIVEKIT_API_KEY")
        livekit_api_secret = require_env("LIVEKIT_API_SECRET")

        room_name = body.room_name or f"studyroute-room-{uuid.uuid4().hex[:8]}"
        participant_identity = body.participant_identity or f"web-{uuid.uuid4().hex[:8]}"
        participant_name = body.participant_name or "Посетитель"

        token = (
            lkapi.AccessToken(livekit_api_key, livekit_api_secret)
            .with_identity(participant_identity)
            .with_name(participant_name)
            .with_grants(
                lkapi.VideoGrants(
                    room_join=True,
                    room=room_name,
                    can_publish=True,
                    can_subscribe=True,
                    can_publish_data=True,
                )
            )
        )

        if body.participant_metadata:
            token = token.with_metadata(body.participant_metadata)
        if body.participant_attributes:
            token = token.with_attributes(body.participant_attributes)

        room_config = build_room_config(body.room_config)
        if room_config is not None:
            token = token.with_room_config(room_config)

        return {
            "server_url": livekit_url,
            "participant_token": token.to_jwt(),
        }
    except HTTPException:
        raise
    except Exception as exc:
        print("LIVEKIT TOKEN ERROR:", repr(exc))
        raise HTTPException(
            status_code=500,
            detail=f"Не удалось создать токен LiveKit: {str(exc)}",
        ) from exc


if __name__ == "__main__":
    import uvicorn

    host = os.getenv("APP_HOST", "127.0.0.1")
    port = int(os.getenv("APP_PORT", "8000"))
    uvicorn.run("main:app", host=host, port=port, reload=True)
