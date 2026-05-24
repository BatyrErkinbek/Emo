## DefenseMood AI

Современное веб‑приложение для анализа эмоционального состояния военнослужащих (камера → эмоции → аналитика) с админ‑панелью для базы солдат и Face ID.

### Стек

- **Backend**: Python + FastAPI, SQLite
- **Frontend**: HTML + CSS + JavaScript (SaaS‑UI)
- **CV**: OpenCV (зависимость), эмоции (best‑effort FER), Face ID (best‑effort `face_recognition`)
- **Графики**: Chart.js (CDN)

### Запуск (Windows 10/11)

1) Установите **Python 3.11+** и отметьте галочку **“Add Python to PATH”**.

2) В PowerShell откройте папку проекта и выполните:

```powershell
cd "C:\Users\Batyr\Desktop\Emotion Detect\Emo\backend"
.\run.ps1
```

3) Откройте в браузере:

- `http://127.0.0.1:8000/` — вход/регистрация
- `http://127.0.0.1:8000/dashboard` — dashboard
- `http://127.0.0.1:8000/admin` или `/cabinet` — личный кабинет командира

### Важно про FER2013 и Face ID

На Windows некоторые AI‑зависимости могут устанавливаться тяжело:

- **Эмоции**: backend пытается использовать библиотеку `fer` (FER2013). Если она не установлена/не работает — включается **fallback**, чтобы UI и сессии работали.
- **Face ID**: backend пытается использовать `face_recognition`. Если она не установлена — Face ID будет “выкл.”, но админ‑панель и эмоции продолжат работать.

### Файлы

- `backend/app/main.py` — API + страницы
- `backend/app/models.py` — SQLite модели
- `static/` — страницы и дизайн

