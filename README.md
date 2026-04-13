# StudyRoute AI — готовый проект с LangChain агентом

Это минимальный готовый проект на **Python + FastAPI + LangChain + OpenAI**.

Что уже есть:
- текстовый чат на сайте;
- голосовой режим в отдельном окне;
- LangChain-агент на backend;
- инструменты для ответов о поступлении, направлениях, навигации по сайту;
- подбор направления по интересам;
- генерация коротких маркетинговых постов;
- личный кабинет абитуриента;
- специальные возможности: skip-link, высокий контраст, увеличение шрифта, уменьшение анимации, подчёркивание ссылок, более читабельный шрифт;
- простая память диалога по `session_id`.

---

## 1. Что нужно установить

- Python 3.10+
- OpenAI API key

---

## 2. Как запустить проект

### Windows

Открой папку проекта в терминале и выполни:

```bash
py -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

Потом создай `.env` на основе `.env.example`:

```env
OPENAI_API_KEY=твoй_ключ
OPENAI_MODEL=gpt-4.1-mini
APP_HOST=127.0.0.1
APP_PORT=8000
```

Запуск:

```bash
python main.py
```

Или просто дважды нажми на `start.bat`.

---

### macOS / Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python main.py
```

---

## 3. Где откроется сайт

После запуска открой в браузере:

```text
http://127.0.0.1:8000
```

---

## 4. Структура проекта

```text
studyroute_langchain_agent/
  data/
    site_data.json
  static/
    index.html
    applicant-cabinet.html
    applicants.html
    career-guidance.html
    faq.html
    content-system.html
    voice-call.html
    style-v2.css
    app-v2.js
    dashboard-v2.js
    ui-v2.js
    voice-v2.js
    voice-launcher-v2.js
    voice-popup-v2.js
    accessibility.js
  .env.example
  agent.py
  knowledge_base.py
  main.py
  README.md
  requirements.txt
  start.bat
  start.sh
```

---

## 5. Что можно спрашивать у бота

Примеры:
- Какие есть направления?
- Что нужно для поступления?
- Мне нравится дизайн и соцсети, что мне подойдет?
- Где на сайте будет FAQ?
- Напиши пост про поступление для Instagram.

---

## 6. Как улучшить дальше

### Подключить реальные данные
Сейчас база знаний хранится в `data/site_data.json`.
Потом можно подключить:
- PostgreSQL;
- SQLite;
- CMS;
- Google Sheets;
- RAG по документам.

### Развивать голосовой модуль
Сейчас в проекте уже есть отдельное окно голосового чата. Дальше можно добавить:
- переключение голоса и скорости речи;
- настройки микрофона прямо в интерфейсе;
- отдельные статусы качества соединения;
- серверное логирование звонков и ошибок.

### Добавить авторизацию и историю
Сейчас история чата хранится временно в памяти сервера. Для полноценного проекта лучше вынести её в базу.

---

## 7. Если появляется ошибка про API key

Проверь:
1. Создан ли файл `.env`
2. Есть ли в нем `OPENAI_API_KEY`
3. Активировано ли виртуальное окружение
4. Установились ли зависимости из `requirements.txt`

---

## 8. Идея проекта

Этот шаблон удобно использовать как основу для сайта:
- университета;
- колледжа;
- платформы профориентации;
- AI-помощника абитуриента.

