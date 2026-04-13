Полный фикс 2026-04-10

1. Текстовый чат по умолчанию переведён на OPENAI_MODEL=openrouter/free, потому что qwen/qwen3.6-plus:free у OpenRouter снят с поддержки.
2. Если хочешь именно платный Qwen, поставь OPENAI_MODEL=qwen/qwen3.6-plus.
3. Добавлен fallback OPENAI_FALLBACK_MODEL=openrouter/free.
4. Добавлены режимы для дальтоников и слепых, а также исправлен неработавший colorblind CSS.
5. После замены .env перезапусти backend и обнови страницу через Ctrl+F5.
