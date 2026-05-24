# -*- coding: utf-8 -*-
"""Generate detailed Kazakh development report as Word document."""
from pathlib import Path
from docx import Document
from docx.shared import Pt, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH

OUT = Path(__file__).resolve().parent / "DefenseMood_AI_Даму_процесі_толық.docx"


def add_heading(doc, text, level=1):
    return doc.add_heading(text, level=level)


def add_para(doc, text, bold=False):
    p = doc.add_paragraph()
    run = p.add_run(text)
    run.font.size = Pt(12)
    run.font.name = "Times New Roman"
    if bold:
        run.bold = True
    return p


def add_bullet(doc, text):
    p = doc.add_paragraph(text, style="List Bullet")
    for run in p.runs:
        run.font.size = Pt(12)
        run.font.name = "Times New Roman"
    return p


def add_tech_block(doc, name, what_is, used_in, pros, cons):
    """Standard block: technology description with pros/cons."""
    add_heading(doc, name, 3)
    add_para(doc, "Бұл не?", bold=True)
    add_para(doc, what_is)
    add_para(doc, "Жобада қалай қолданылды?", bold=True)
    add_para(doc, used_in)
    add_para(doc, "Артықшылықтары (+):", bold=True)
    for p in pros:
        add_bullet(doc, p)
    add_para(doc, "Кемшіліктері (−):", bold=True)
    for c in cons:
        add_bullet(doc, c)


def build():
    doc = Document()
    for section in doc.sections:
        section.top_margin = Cm(2)
        section.bottom_margin = Cm(2)
        section.left_margin = Cm(3)
        section.right_margin = Cm(1.5)

    style = doc.styles["Normal"]
    style.font.name = "Times New Roman"
    style.font.size = Pt(12)

    # ===== TITLE =====
    t = doc.add_paragraph()
    t.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for text, size, bold in [
        ("DefenseMood AI\n", 18, True),
        ("Эмоциялық күйді талдау жүйесі\n\n", 16, False),
        ("Даму процесінің ТОЛЫҚ есебі\n", 14, False),
        ("(технологиялар, түсіндірме, артықшылықтар мен кемшіліктер)\n\n", 12, False),
        ("2026 жыл", 12, False),
    ]:
        r = t.add_run(text)
        r.font.size = Pt(size)
        r.font.name = "Times New Roman"
        r.bold = bold

    doc.add_page_break()

    # ===== 1. INTRO =====
    add_heading(doc, "1. Кіріспе", 1)
    add_para(doc,
        "DefenseMood AI — әскери қызметкерлердің эмоционалдық күйін веб-камера арқылы "
        "нақты уақыт режимінде талдайтын веб-қосымша. Жүйе мына тізбекті орындайды: "
        "камерадан кадр алу → бет-әлпетті табу → солдатты тану (Face ID) → эмоцияны "
        "анықтау → деректерді SQLite дерекқорына жазу → аналитика мен ұсыныстарды көрсету."
    )
    add_para(doc,
        "Бұл есепте әр технологияның не екені, жобада нақты қалай қолданылғаны, "
        "неге таңдалғаны, артықшылықтары (+) және кемшіліктері (−) толық түсіндірілген."
    )

    add_heading(doc, "1.1. Жобаның мақсаты", 2)
    for item in [
        "Әскери қызметкерлердің психоэмоционалдық күйін объективті мониторингтеу.",
        "Стресс, шаршау, мазасыздық сияқты күйлерді мүмкіндігінше ерте анықтау.",
        "Командирлерге дашборд арқылы нақты уақыттағы картина беру.",
        "Face ID (бет тану) арқылы солдатты автоматты идентификациялау.",
        "Windows 10/11-де оңай орнату — бір скриптпен іске қосу.",
    ]:
        add_bullet(doc, item)

    add_heading(doc, "1.2. Жоба архитектурасы (қысқаша)", 2)
    add_para(doc,
        "Монолиттік веб-архитектура: FastAPI сервері бір уақытта REST API, HTML беттер "
        "және статикалық файлдарды қызмет етеді. Frontend — жеке React/Vue жобасы емес, "
        "бір static/ папкасындағы HTML+CSS+JS. AI/CV логикасы backend/app/vision/ модулінде "
        "бөлінген. Деректер — SQLite + JSON файл + суреттер."
    )

    doc.add_page_break()

    # ===== 2. DETAILED TECHNOLOGIES =====
    add_heading(doc, "2. Технологиялар — толық түсіндірме", 1)
    add_para(doc,
        "Төменде жобада қолданылған әр құрал/кітапхана/концепция жеке қарастырылады. "
        "Әр бөлімде: анықтама, жобадағы рөлі, артықшылықтар, кемшіліктер."
    )

    # --- 2.1 Python ---
    add_heading(doc, "2.1. Бағдарламалау тілі және орта", 2)

    add_tech_block(doc,
        "Python 3.11+",
        "Python — жоғары деңгейлі, интерпретацияланатын бағдарламалау тілі. "
        "Синтаксисі оқуға оңай, деректер ғылымы, веб және AI саласында кең қолданылады. "
        "3.11+ нұсқасы жылдамдық пен типтеу жақсартуларымен келеді.",
        "Жобаның барлық серверлік логикасы Python-да жазылған: FastAPI API, SQLAlchemy модельдері, "
        "OpenCV/InsightFace интеграциясы, PowerShell run.ps1 скрипті .venv виртуалды ортасын "
        "құрып, requirements.txt бойынша тәуелділіктерді орнатады.",
        [
            "AI/CV кітапханаларының ең кең экожүйесі (OpenCV, InsightFace, ONNX).",
            "Жылдам прототиптеу — идеяны тез тексеруге болады.",
            "Оқуға оңай код — жобаны түсіну және кеңейту жеңіл.",
            "venv арқылы тәуелділіктер оқшауланады.",
        ],
        [
            "GIL себебінен көп ядролы CPU-да шектеу болуы мүмкін.",
            "AI inference CPU-да баяу болуы мүмкін (GPU қосылмаса).",
            "Әр пайдаланушыға жеке процесс қажет — масштабтау күрделірек.",
        ],
    )

    add_tech_block(doc,
        "PowerShell + run.ps1 / bootstrap.ps1",
        "PowerShell — Windows операциялық жүйесінің командалық қабығы. "
        "Скрипттер (.ps1) орнату, venv құру, сервер іске қосу сияқты тапсырмаларды автоматтандырады.",
        "run.ps1: Python табу (немесе winget арқылы орнату), .venv құру, pip install, "
        "uvicorn іске қосу. bootstrap.ps1: VS Code-тан бір командамен backend қосу.",
        [
            "Windows пайдаланушылары үшін «бір рет басып іске қосу».",
            "Қате болса түсінікті хабарлама (Python жоқ т.б.).",
        ],
        [
            "Тек Windows-қа бағытталған (Linux/Mac үшін bash қажет).",
            "ExecutionPolicy кейде скриптті блоктайды.",
        ],
    )

    doc.add_page_break()

    # --- 2.2 Backend ---
    add_heading(doc, "2.2. Backend (серверлік бөлім)", 2)

    add_tech_block(doc,
        "FastAPI",
        "FastAPI — Python-дағы заманауи веб-фреймворк. OpenAPI (Swagger) автоматты генерация, "
        "асинхронды қолдау, Pydantic арқылы деректерді валидациялау. REST API жасауға арналған.",
        "main.py-да FastAPI() қосымшасы құрылған. Барлық /api/* эндпоинттері, HTML беттер "
        "(FileResponse), StaticFiles монттауы (/static), startup-та SQLite кестелерін құру.",
        [
            "Жылдам әзірлеу, автоматты API құжаттамасы (/docs).",
            "Pydantic интеграциясы — кіріс/шығыс деректерін тексеру.",
            "Dependency Injection (Depends) — auth, DB сессиясын таза байлау.",
            "Асинхронды UploadFile — фото жүктеу.",
        ],
        [
            "Күрделі frontend (React SPA) үшін жеке конфигурация қажет.",
            "Монолитте статика + API бірге — үлкен жобада бөлу керек болуы мүмкін.",
        ],
    )

    add_tech_block(doc,
        "Uvicorn",
        "Uvicorn — ASGI сервер. FastAPI сияқты асинхронды Python веб-қосымшаларын іске қосады. "
        "HTTP сұрауларды қабылдап, Python кодына жібереді.",
        "run.ps1 соңында: uvicorn app.main:app --reload --host 127.0.0.1 --port 8000. "
        "--reload код өзгергенде серверді автоматты қайта іске қосады (дамытуға ыңғайлы).",
        [
            "Жылдам, жеңіл, дамыту режимі (--reload).",
            "Стандартты FastAPI стекінің бір бөлігі.",
        ],
        [
            "Production-да Gunicorn+Uvicorn workers қолдану ұсынылады.",
            "Бір процесс — көп одновременный AI inference үшін шектеу.",
        ],
    )

    add_tech_block(doc,
        "SQLAlchemy + SQLite",
        "SQLAlchemy — Python ORM (Object-Relational Mapping): кестелерді Python класстары ретінде "
        "сипаттау, SQL жазбай сұраулар жасау. SQLite — файлдық дерекқор, серверсіз жұмыс істейді.",
        "models.py: User, Soldier, SoldierFaceImage, EmotionSession, EmotionEvent. "
        "db.py: engine, Session, Base.metadata.create_all(). defensemood.db файлы жобада сақталады. "
        "Startup-та жеңіл миграция (ALTER TABLE users ADD COLUMN ...).",
        [
            "Орнату оңай — қосымша DB сервер қажет емес.",
            "Жоба көшірмесімен бірге .db файлы сақталады.",
            "SQLAlchemy байланыстар (relationship) — солдат→фото→сессия.",
        ],
        [
            "Көп пайдаланушы + жоғары жүктемеде SQLite шектеулі.",
            "Күрделі миграциялар үшін Alembic қосу керек.",
            "Production-да PostgreSQL ұсынылады.",
        ],
    )

    add_tech_block(doc,
        "Pydantic (schemas.py)",
        "Pydantic — Python деректерін валидациялау кітапханасы. API кіріс/шығыс модельдерін "
        "типтермен сипаттау, автоматты JSON сериализация.",
        "AuthLoginIn, SoldierIn, FrameAnalyzeOut, SessionAnalyticsOut т.б. FastAPI response_model "
        "арқылы API жауаптарының құрылымын кепілдейді.",
        [
            "Қате деректерді ерте ұстау (422 Validation Error).",
            "Код оқуға оңай — API контракты анық.",
        ],
        [
            "Қосымша файл (schemas.py) қолдау қажет.",
        ],
    )

    add_tech_block(doc,
        "JWT + HttpOnly Cookie (python-jose, passlib)",
        "JWT (JSON Web Token) — пайдаланушы сессиясын кодталған токен ретінде сақтау. "
        "Токенде user_id, username, exp (мерзімі) бар. HttpOnly cookie — JavaScript оқи алмайтын "
        "cookie, XSS шабуылдарынан қорғайды. passlib — парольді хэштеу (тек хэш сақталады).",
        "auth.py: pbkdf2_sha256 хэш (bcrypt орнына — Windows-та компиляция мәселесіз). "
        "Тіркелу/кіруде JWT жасалып defensemood_token cookie-ге жазылады. "
        "require_auth — әр қорғалған API cookie-ді тексереді.",
        [
            "Stateless API — серверде сессия кестесі қажет емес.",
            "HttpOnly — қауіпсіздік деңгейі жоғары.",
            "Frontend қарапайым — credentials: include жеткілікті.",
        ],
        [
            "JWT_SECRET production-да міндетті түрде өзгертілуі керек.",
            "Cookie secure=False — тек HTTP localhost үшін; HTTPS-те secure=True.",
            "Токен ұрланса logout барлық құрылғыларда қиын.",
        ],
    )

    doc.add_page_break()

    # --- 2.3 Frontend ---
    add_heading(doc, "2.3. Frontend (клиенттік бөлім)", 2)

    add_tech_block(doc,
        "HTML5 + CSS3 (static/)",
        "HTML — веб-беттің құрылымы. CSS — дизайн, түстер, орналасу, анимация. "
        "Жобада React/Vue қолданылмады — «ваниль» (таза) HTML/CSS.",
        "index.html — кіру/тіркелу. dashboard.html — камера, сессия, графиктер. "
        "admin.html — солдаттар кестесі, модал терезелер. styles.css — gradient фон, card UI, "
        "кнопкалар, responsive элементтер.",
        [
            "Қосымша build қадамы жоқ (npm install жоқ).",
            "Жеңіл, тез жүктеледі, түсіну оңай.",
            "FastAPI StaticFiles арқылы бірден қызмет етеді.",
        ],
        [
            "Үлкен UI-да компоненттік қайта пайдалану қиын.",
            "Код қайталануы мүмкін (app.js бір файлда көп логика).",
        ],
    )

    add_tech_block(doc,
        "Vanilla JavaScript (app.js)",
        "JavaScript — браузерде интерактивтілік. «Vanilla» — фреймворксіз таза JS. "
        "fetch API — HTTP сұраулар. MediaDevices.getUserMedia — камераға қол жеткізу.",
        "api объекты: request(), login(), analyzeFrame(), listSoldiers() т.б. "
        "Камерадан canvas-қа кадр → base64 → POST /api/analyze_frame. "
        "credentials: 'include' — cookie жіберу.",
        [
            "Қосымша npm/webpack қажет емес.",
            "Кіші жоба үшін жеткілікті.",
        ],
        [
            "Күрделенсе React/Vue-ға көшу керек болуы мүмкін.",
            "Типтеу жоқ (TypeScript емес) — қателер runtime-да.",
        ],
    )

    add_tech_block(doc,
        "Chart.js (CDN)",
        "Chart.js — браузерде диаграммалар мен графиктер салу кітапханасы. "
        "CDN арқылы қосылған — жобаға npm install қажет емес.",
        "dashboard.html-да сессия аналитикасынан кейін эмоция пайыздарын "
        "doughnut/line chart ретінде көрсету.",
        [
            "Көркем графиктер аз кодпен.",
            "CDN — орнату жеңіл.",
        ],
        [
            "Интернет қажет (CDN жүктеу).",
            "Офлайн режимде жұмыс істемейді (жергілікті көшіру керек).",
        ],
    )

    doc.add_page_break()

    # --- 2.4 CV/AI ---
    add_heading(doc, "2.4. Компьютерлік көру (CV) және жасанды интеллект", 2)

    add_tech_block(doc,
        "OpenCV (opencv-python)",
        "OpenCV (Open Source Computer Vision) — сурет/видео өңдеу кітапханасы. "
        "Камерадан оқу, түсті кеңістік түрлендіру (BGR↔RGB↔Gray), бет детекциясы (Haar Cascade), "
        "терезеде көрсету, мәтін салу.",
        "emotion.py: Haar Cascade арқылы бет табу, crop, resize. "
        "video_pipeline.py / run_webcam.py: VideoCapture, imshow, rectangle, putText. "
        "faceid.py: RGB→BGR InsightFace үшін.",
        [
            "Стандарт индустрияда, кең құжаттама.",
            "Webcam demo толық OpenCV-де.",
            "Windows-та pip install оңай.",
        ],
        [
            "Haar Cascade ескірген — дәлдік төмен (жарық, бұрыш).",
            "InsightFace детекциясы жақсырақ, бірақ OpenCV әлі crop/көрсету үшін қажет.",
        ],
    )

    add_tech_block(doc,
        "InsightFace (buffalo_l) — Face ID негізгі двигатель",
        "InsightFace — бет тану және талдау фреймворкі. ArcFace модельі әр беттен "
        "512 өлшемді «эмбеддинг» (вектор) шығарады. Әр адамның векторы бірегей. "
        "buffalo_l — детекция + тану пакеті (ONNX, CPU-да жұмыс істейді).",
        "faceid.py: FaceAnalysis().get(bgr) → bbox + embedding. "
        "Admin: фото жүктеу → embedding_json SQLite-қа. "
        "video_pipeline: detect_faces_with_embeddings_rgb() — бір кадрда барлық беттер. "
        "match(): L2 қашықтық, порог ~1.15.",
        [
            "Төмен жарықта face_recognition-ға қарағанда тұрақтырақ.",
            "Бір проход: детекция + эмбеддинг.",
            "ONNX — TensorFlow қажет емес.",
            "512-өлшемді нақты тану.",
        ],
        [
            "Алғаш жүктеуде модель жүктеледі (баяу старт).",
            "CPU-да көп бетте FPS төмендеуі.",
            "GPU болса жылдамдау мүмкін (қазір ctx_id=-1 CPU).",
        ],
    )

    add_tech_block(doc,
        "face_recognition (dlib) — Face ID резерв",
        "face_recognition — dlib негізіндегі Python кітапханасы. 128-өлшемді эмбеддинг. "
        "HOG/CNN локатор, face_encodings.",
        "InsightFace орнатылмаса — face_recognition қолданылады. "
        "compute_embedding_from_rgb(), detect_primary_face_box_rgb().",
        [
            "Кең танымал, мысалдар көп.",
            "Жеңіл API.",
        ],
        [
            "Windows-та dlib компиляциясы қиын/мүмкін емес.",
            "128-d vs 512-d InsightFace — базада ескі эмбеддингтер сәйкес келмеуі мүмкін.",
            "Төмен жарықта нашар.",
        ],
    )

    add_tech_block(doc,
        "Эмбеддинг (embedding) — түсінік",
        "Эмбеддинг — беттің сандық «сауықтамасы»: сандық вектор (мысалы 512 сан). "
        "Бір адамның әртүрлі фотосуреттерінің векторлары бір-біріне жақын. "
        "Басқа адамдардың векторлары алыс. Сол арқылы «бұл кім?» сұрағына жауап беріледі.",
        "SoldierFaceImage.embedding_json — JSON массив ретінде SQLite-та. "
        "known_faces.json — realtime pipeline үшін экспорт. "
        "match() — жаңа кадр векторын базадағы векторлармен салыстырады.",
        [
            "Дәл идентификация.",
            "Фото сақтаудың өзі емес, вектор — жылдам салыстыру.",
        ],
        [
            "Маска, күн көзі, бұрыш өзгерсе дәлдік төмендеуі.",
            "Әр двигательдің вектор өлшемі әртүрлі — аралас база жұмыс істемейді.",
        ],
    )

    add_tech_block(doc,
        "HSEmotion — эмоция (негізгі, орнатылса)",
        "HSEmotion — жоғары жылдамдықты Facial Emotion Recognition. "
        "Жеңіл CNN модельдері (enet_b0_8_best_afew). CPU-да тез inference.",
        "emotion.py: HSEmotionRecognizer(model_name).predict_emotions(face_crop). "
        "Негізгі режим: _mode = 'hsemotion'.",
        [
            "Жылдам, нақты уақытқа жарамды.",
            "TensorFlow қажет емес.",
        ],
        [
            "Қосымша pip пакет — әрқашан орнатылмауы мүмкін.",
            "Тек бет crop керек (детекция бөлек).",
        ],
    )

    add_tech_block(doc,
        "ONNX Runtime + emotion-ferplus-8.onnx",
        "ONNX — нейросеть моделінің ашық форматы. ONNX Runtime — модельді іске қосу "
        "движок (CPU/GPU). FER+ — 8 эмоция класы (neutral, happy, sad, angry, ...).",
        "emotion.py: модель жоқ болса GitHub-тан жүктейді (download.py). "
        "64×64 grayscale → inference. Windows-та тұрақты fallback.",
        [
            "TensorFlow/dlib қажет емес.",
            "Windows-та сенімді орнату.",
            "Ашық ONNX Model Zoo моделі.",
        ],
        [
            "Тек бет crop/детекция Haar арқылы — дәлдік шектеулі.",
            "8 эмоция — «стресс/шаршау» жоқ (эвристика қосымша).",
        ],
    )

    add_tech_block(doc,
        "fer (FER2013) + TensorFlow .h5",
        "fer — FER2013 датасетінде оқытылған эмоция кітапханасы (MTCNN бет детекциясы). "
        "fer2013_model.h5 — Keras/TensorFlow модель файлы.",
        "emotion.py: FER(mtcnn=True) немесе tf.keras.models.load_model(.h5). "
        "Резервтік деңгей — HSEmotion/ONNX жоқ болса.",
        [
            "Танымал FER2013 базасы.",
            "Кастом .h5 модельді қолдануға болады.",
        ],
        [
            "TensorFlow Windows-та ауыр (көлемі үлкен).",
            "Орнату уақыты ұзақ.",
            "Жобада негізгі емес — best-effort.",
        ],
    )

    add_tech_block(doc,
        "Fallback эвристика (emotion.py)",
        "Егер ешбір AI модель жүктелмесе — қарапайым ереже: кадрдың орташа жарықтығы "
        "мен контрасты бойынша «шаршау», «стресс» немесе кездейсоқ «нейтрально/радость/грусть».",
        "UI мен сессия логикасы үзілмейді. /api/health emotion_mode='fallback' көрсетеді.",
        [
            "Жүйе әрдайым жауап береді — демо/тест үшін.",
            "AI орнатылмаған компьютерде де жұмыс.",
        ],
        [
            "Нағыз эмоция тану емес — дәлдік төмен.",
            "Production-да қолдануға ұсынылмайды.",
        ],
    )

    doc.add_page_break()

    # --- 2.5 Pipeline concepts ---
    add_heading(doc, "2.5. Архитектуралық концепциялар", 2)

    add_tech_block(doc,
        "Best-effort архитектура",
        "«Мүмкіндігінше жақсы» — әр компонент бірнеше нұсқамен тексеріледі: "
        "бірінші сәтті орнатылған/жұмыс істейтінін қолданады, болмаса келесіне өтеді.",
        "Emotion: HSEmotion → fer → TF .h5 → ONNX → fallback. "
        "FaceID: InsightFace → face_recognition → disabled. "
        "Бұл Windows-та әртүрлі орнату жағдайларына бейімделу.",
        [
            "Жоба әртүрлі машиналарда іске қосылады.",
            "Демонстрация үзілмейді.",
        ],
        [
            "Қай режимде жұмыс істеп тұрғаны түсініксіз болуы мүмкін (health API қарау керек).",
            "Бірдей нәтиже әр машинада әртүрлі болуы мүмкін.",
        ],
    )

    add_tech_block(doc,
        "VideoFacePipeline + IoU Tracker",
        "VideoFacePipeline — әр видео кадрын бір pipeline-дан өткізу. "
        "IoU (Intersection over Union) — екі бет框 қиылысу дәрежесін өлшейді, "
        "кадрлар арасында «бір адам» деп байлау үшін.",
        "tracking.py: SimpleFaceTracker — greedy IoU matching. "
        "video_pipeline.py: детекция бір рет → track → FaceID тек жаңа track-ке (15 кадрда 1) → "
        "эмоция әр кадрда → EMA smoothing.",
        [
            "FaceID әр кадрда емес — FPS жоғары.",
            "Бірнеше адамды бір уақытта бақылау.",
            "Эмоция тұрақты (smoothing).",
        ],
        [
            "Күрделі сценарийлерде ID ауысып кетуі мүмкін.",
            "DeepSORT сияқты күрделі трекер жоқ.",
        ],
    )

    add_tech_block(doc,
        "EMA Smoothing (EmotionSmoother)",
        "Exponential Moving Average — эмоция нәтижелерін тегістеу. "
        "Бір кадрдағы қате классификация көрінбей, уақыт бойынша тұрақты эмоция көрсету.",
        "tracking.py: alpha=0.35. Әр жаңа (label, confidence) барлық ескі скорларды "
        "баяу азайтып, жаңа эмоцияға вес қосады.",
        [
            "UI-да «мигать» жоқ.",
            "Пайдаланушыға оқуға оңай.",
        ],
        [
            "Нақты өзгеріс кеш көрінеді.",
            "alpha параметрін қолмен реттеу керек.",
        ],
    )

    add_tech_block(doc,
        "known_faces.json",
        "Жеңіл JSON файл — realtime pipeline үшін эмбеддинг базасы. "
        "SQLite-тан автомат экспорт (admin фото қосқанда).",
        "main.py: _export_known_faces_from_db(). known_faces.py: load_known_people(). "
        "video_pipeline: mtime тексеру → автомат reload.",
        [
            "Pipeline DB-ға тәуелді емес — файл оқиды.",
            "Экспорт/импорт оңай.",
        ],
        [
            "Екі дереккөз (SQLite + JSON) синхрондау қажет.",
            "Көп адамда файл үлкенейді.",
        ],
    )

    add_tech_block(doc,
        "NumPy + Pillow",
        "NumPy — көпөлшемді массивтер, математика. OpenCV/AI кадрлары numpy array. "
        "Pillow (PIL) — сурет оқу/жазу (JPEG).",
        "decode_base64_image → RGB numpy. Admin upload: PIL Image.open → RGB → embedding. "
        "enhance_low_light_rgb — төмен жарықта CLAHE/contrast.",
        [
            "AI стекінің стандарты.",
            "Кадр өңдеу жылдам.",
        ],
        [
            "Тікелей пайдаланушыға көрінбейді — инфрақұрылым.",
        ],
    )

    doc.add_page_break()

    # ===== 3. HOW USED IN PROJECT =====
    add_heading(doc, "3. Жобада қолдану — толық сипаттама", 1)

    add_heading(doc, "3.1. Авторизация циклі", 2)
    add_para(doc,
        "1) Тіркелу: командир ФИО, рота, логин, пароль → сервер парольді хэштейді → "
        "User кестесіне жазады → JWT жасайды → HttpOnly cookie орнатады.\n"
        "2) Кіру: логин/пароль → verify → cookie.\n"
        "3) Қорғалған бет: cookie жоқ → 401 → браузер / бетіне қайтарады.\n"
        "4) Шығу: cookie жойылады."
    )

    add_heading(doc, "3.2. Face ID циклі", 2)
    add_para(doc,
        "1) Admin солдат қосады (аты, жасы, бөлім).\n"
        "2) Фото жүктейді немесе камерадан түсіреді.\n"
        "3) InsightFace embedding есептейді (512 сан).\n"
        "4) SQLite soldier_face_images + data/faces/*.jpg.\n"
        "5) Автомат known_faces.json экспорт.\n"
        "6) Dashboard/webcam: жаңа кадр → embedding → match → «Иванов И.» деп көрсету."
    )

    add_heading(doc, "3.3. Эмоция сессиясы", 2)
    add_para(doc,
        "1) POST /api/sessions/start → EmotionSession (is_active=true).\n"
        "2) Әр ~1 сек: камера кадры → base64 → POST /api/analyze_frame.\n"
        "3) Сервер: эмоция + Face ID (егер soldier_id белгісіз) → EmotionEvent жазу.\n"
        "4) POST /api/sessions/stop.\n"
        "5) GET /api/sessions/{id}/analytics: пайыздар, stress_score, қорытынды, ұсыныстар.\n"
        "6) Chart.js графигі dashboard-та."
    )

    add_heading(doc, "3.4. stress_score логикасы", 2)
    add_para(doc,
        "Аналитикада эмоция пайыздарына негізделген «стресс баллы» есептеледі: "
        "стресс + злость×0.6 + страх×0.8 + грусть×0.4 + шаршау×0.7. "
        "≥55 — жоғары стресс, ұсыныстар (демалыс, психолог). "
        "30–55 — орташа. <30 — норма. Бұл эвристика, медициналық диагноз емес."
    )

    add_heading(doc, "3.5. Файл құрылымы", 2)
    for line in [
        "backend/app/main.py — барлық API + HTML маршруттар",
        "backend/app/auth.py — JWT, cookie, пароль",
        "backend/app/models.py — 5 кесте",
        "backend/app/vision/emotion.py — 5 деңгейлі эмоция",
        "backend/app/vision/faceid.py — InsightFace + match",
        "backend/app/vision/video_pipeline.py — realtime",
        "backend/app/vision/run_webcam.py — демо терезе",
        "static/app.js — барлық frontend логика",
        "data/known_faces.json — pipeline базасы",
        "requirements.txt — fastapi, opencv, insightface, onnxruntime",
    ]:
        add_bullet(doc, line)

    doc.add_page_break()

    # ===== 4. COMPARISON TABLE =====
    add_heading(doc, "4. Технологияларды салыстыру", 1)

    add_heading(doc, "4.1. Face ID: InsightFace vs face_recognition", 2)
    add_para(doc, "Критерий | InsightFace | face_recognition")
    add_bullet(doc, "Орнату Windows: ONNX — оңай | dlib — қиын")
    add_bullet(doc, "Эмбеддинг: 512 | 128")
    add_bullet(doc, "Төмен жарық: жақсырақ | нашар")
    add_bullet(doc, "Жобада: НЕГІЗГІ | РЕЗЕРВ")

    add_heading(doc, "4.2. Эмоция: HSEmotion vs ONNX FER+ vs fallback", 2)
    add_bullet(doc, "HSEmotion: ең жылдам, pip қажет, нақты ML")
    add_bullet(doc, "ONNX FER+: орнату оңай, 8 класс, орташа дәлдік")
    add_bullet(doc, "TensorFlow/fer: ауыр, резерв")
    add_bullet(doc, "Fallback: AI жоқ, тек демо")

    add_heading(doc, "4.3. SQLite vs PostgreSQL (неге SQLite таңдалды)", 2)
    add_para(doc,
        "Жоба — дипломдық/локальды демо. SQLite файлдық, серверсіз. "
        "Командада 10–100 солдат, бірнеше командир — SQLite жеткілікті. "
        "Production масштабта PostgreSQL + Redis + object storage қажет болады."
    )

    # ===== 5. DEVELOPMENT STAGES =====
    add_heading(doc, "5. Даму кезеңдері (хронология)", 1)
    stages = [
        ("Кезең 1", "Инфрақұрылым", "FastAPI, SQLite, JWT, static беттер, run.ps1"),
        ("Кезең 2", "Админ CRUD", "Солдаттар API, admin.html, іздеу/сүзгі"),
        ("Кезең 3", "Face ID", "InsightFace, фото upload/capture, known_faces.json"),
        ("Кезең 4", "Эмоция", "Көп деңгейлі EmotionAnalyzer, жарықтық enhancement"),
        ("Кезең 5", "Сессия", "EmotionSession/Event, analytics, Chart.js, stress_score"),
        ("Кезең 6", "Realtime", "VideoFacePipeline, IoU tracker, run_webcam.py"),
    ]
    for num, name, desc in stages:
        add_para(doc, f"{num}. {name}", bold=True)
        add_para(doc, desc)

    # ===== 6. PROBLEMS AND SOLUTIONS =====
    add_heading(doc, "6. Кездескен мәселелер және шешімдер", 1)
    problems = [
        ("Windows-та bcrypt/dlib орнатылмайды",
         "passlib pbkdf2_sha256; InsightFace ONNX негізінде"),
        ("TensorFlow тым ауыр",
         "ONNX Runtime + HSEmotion жеңіл нұсқалары"),
        ("Әр машинада AI жоқ",
         "Best-effort + fallback — UI үзілмейді"),
        ("128-d және 512-d эмбеддинг араласуы",
         "match() тек бірдей өлшемді векторларды салыстырады"),
        ("Төмен жарық",
         "enhance_low_light_rgb() — CLAHE/contrast"),
        ("FaceID әр кадрда баяу",
         "Трекер + FaceID 15 кадрда 1 рет"),
        ("Кириллица JSON-да",
         "ensure_ascii=False, encoding=utf-8"),
    ]
    for prob, sol in problems:
        add_para(doc, f"Мәселе: {prob}", bold=True)
        add_para(doc, f"Шешім: {sol}")

    # ===== 7. LAUNCH =====
    add_heading(doc, "7. Іске қосу", 1)
    for i, s in enumerate([
        "Python 3.11+ орнату (PATH-қа қосу)",
        "PowerShell: cd Emo\\backend",
        ".\\run.ps1",
        "http://127.0.0.1:8000/ — кіру",
        "http://127.0.0.1:8000/dashboard — мониторинг",
        "http://127.0.0.1:8000/admin — солдаттар",
        "Webcam demo: python -m app.vision.run_webcam",
    ], 1):
        add_bullet(doc, f"{i}. {s}")

    # ===== 8. ENV =====
    add_heading(doc, "8. Орта айнымалылары", 1)
    env_detail = [
        ("JWT_SECRET", "JWT қолтаңбалау кілті. Production-да міндетті өзгерту."),
        ("DATA_DIR", "data/ папка (faces, known_faces.json)."),
        ("KNOWN_FACES_JSON", "known_faces.json толық жолы."),
        ("FER2013_MODEL_PATH", "fer2013_model.h5 жолы."),
        ("HSEMOTION_MODEL", "enet_b0_8_best_afew — HSEmotion модель аты."),
        ("INSIGHTFACE_MODEL", "buffalo_l — детекция+тану пакеті."),
        ("WEBCAM_INDEX", "0 — бірінші камера."),
        ("FACE_UPSAMPLE", "face_recognition upsample (1 default)."),
    ]
    for name, desc in env_detail:
        add_para(doc, f"{name}", bold=True)
        add_para(doc, desc)

    # ===== 9. CONCLUSION =====
    add_heading(doc, "9. Қорытынды", 1)
    add_para(doc,
        "DefenseMood AI — Python/FastAPI backend, ваниль HTML/JS frontend және "
        "InsightFace+ONNX+OpenCV AI стекін біріктіретін кешенді жүйе. "
        "Best-effort архитектура әртүрлі Windows орнатуларында жұмыс істеуін қамтамасыз етеді. "
        "Негізгі технологиялардың әрқайсысы нақты міндетті шешеді: FastAPI — API, "
        "SQLite — деректер, InsightFace — кім, ONNX/HSEmotion — қандай эмоция, "
        "VideoFacePipeline — нақты уақыт. Артықшылықтар мен кемшіліктерді білу "
        "жобаны кеңейту (PostgreSQL, GPU, React frontend) кезінде дұрыс шешім қабылдауға көмектеседі."
    )

    doc.save(str(OUT))
    print("Saved OK, paragraphs:", len(doc.paragraphs))


if __name__ == "__main__":
    build()
