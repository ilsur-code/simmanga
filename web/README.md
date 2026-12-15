# simmanga — сайт

Next.js 16 (App Router) + TypeScript + Tailwind 4. Данные берёт из Python API (`../api`) через `/api/*`.

```bash
# в корне репо: API на :8000
pip install -r api/requirements.txt && uvicorn api.main:app --port 8000
# здесь: сайт на :3000
npm install && npm run dev
```

Переменные окружения — в `.env.example` (скопировать в `.env.local`).
