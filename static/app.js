(() => {
  function formatApiError(data, status) {
    if (!data) return `HTTP ${status}`;
    const detail = data.detail ?? data.message ?? data.error;
    if (!detail) return `HTTP ${status}`;

    // FastAPI 422 validation errors often return array of objects:
    // [{loc:["body","username"], msg:"...", type:"..."}]
    if (Array.isArray(detail)) {
      const parts = detail.map((e) => {
        const loc = Array.isArray(e.loc) ? e.loc.join(".") : "";
        const msg = e.msg || "validation error";
        return loc ? `${loc}: ${msg}` : msg;
      });
      return parts.join(" | ");
    }
    if (typeof detail === "object") return JSON.stringify(detail);
    return String(detail);
  }

  const api = {
    async request(path, { method = "GET", body, isForm = false } = {}) {
      const headers = {};
      let payload;
      if (body && !isForm) {
        headers["Content-Type"] = "application/json";
        payload = JSON.stringify(body);
      } else {
        payload = body;
      }
      const res = await fetch(path, {
        method,
        headers,
        body: payload,
        credentials: "include",
      });
      const text = await res.text();
      const data = text ? (() => { try { return JSON.parse(text); } catch { return { raw: text }; } })() : null;
      if (!res.ok) {
        const msg = formatApiError(data, res.status);
        throw new Error(msg);
      }
      return data;
    },
    me() { return api.request("/api/me"); },
    health() { return api.request("/api/health"); },
    register(username, password) { return api.request("/api/auth/register", { method: "POST", body: { username, password } }); },
    login(username, password) { return api.request("/api/auth/login", { method: "POST", body: { username, password } }); },
    logout() { return api.request("/api/auth/logout", { method: "POST" }); },

    listSoldiers({ q, unit } = {}) {
      const params = new URLSearchParams();
      if (q) params.set("q", q);
      if (unit) params.set("unit", unit);
      const qs = params.toString() ? `?${params.toString()}` : "";
      return api.request(`/api/soldiers${qs}`);
    },
    createSoldier(payload) { return api.request("/api/soldiers", { method: "POST", body: payload }); },
    updateSoldier(id, payload) { return api.request(`/api/soldiers/${id}`, { method: "PUT", body: payload }); },
    deleteSoldier(id) { return api.request(`/api/soldiers/${id}`, { method: "DELETE" }); },

    listFaces(soldierId) { return api.request(`/api/soldiers/${soldierId}/faces`); },
    deleteFace(faceId) { return api.request(`/api/faces/${faceId}`, { method: "DELETE" }); },
    uploadFace(soldierId, file) {
      const form = new FormData();
      form.append("file", file);
      return api.request(`/api/soldiers/${soldierId}/faces`, { method: "POST", body: form, isForm: true });
    },
    captureFace(soldierId, image_b64) {
      return api.request(`/api/soldiers/${soldierId}/faces/capture`, { method: "POST", body: { image_b64 } });
    },

    listKnownFaces() { return api.request("/api/known_faces"); },
    exportKnownFaces() { return api.request("/api/known_faces/export", { method: "POST" }); },

    startSession(soldier_id = null) { return api.request("/api/sessions/start", { method: "POST", body: { soldier_id } }); },
    stopSession(sessionId) { return api.request(`/api/sessions/${sessionId}/stop`, { method: "POST" }); },
    analyzeFrame(sessionId, image_b64) { return api.request("/api/analyze_frame", { method: "POST", body: { session_id: sessionId, image_b64 } }); },
    analytics(sessionId) { return api.request(`/api/sessions/${sessionId}/analytics`); },

    cabinetOverview() { return api.request("/api/cabinet/overview"); },
    soldierProfile(soldierId) { return api.request(`/api/soldiers/${soldierId}/profile`); },
  };

  function showToast(el, text, ok = true) {
    if (!el) return;
    el.textContent = text;
    el.style.borderColor = ok ? "rgba(34,197,94,.35)" : "rgba(239,68,68,.35)";
    el.style.background = ok ? "rgba(34,197,94,.1)" : "rgba(239,68,68,.1)";
    el.classList.add("toast--show");
    clearTimeout(el.__t);
    el.__t = setTimeout(() => el.classList.remove("toast--show"), 2600);
  }

  const THEME_KEY = "defensemood-theme";

  function getStoredTheme() {
    const t = localStorage.getItem(THEME_KEY);
    if (t === "light" || t === "dark") return t;
    return window.matchMedia("(prefers-color-scheme: light)").matches ? "light" : "dark";
  }

  function applyTheme(theme) {
    document.documentElement.setAttribute("data-theme", theme);
    localStorage.setItem(THEME_KEY, theme);
    const isLight = theme === "light";
    document.querySelectorAll("#themeToggle, .theme-toggle").forEach((btn) => {
      btn.setAttribute("aria-pressed", isLight ? "true" : "false");
      btn.setAttribute("aria-label", isLight ? "Включить тёмную тему" : "Включить светлую тему");
      const thumb = btn.querySelector(".theme-toggle__thumb");
      if (thumb) thumb.textContent = isLight ? "☀️" : "🌙";
    });
    document.querySelectorAll("#themeLabel, .theme-toggle__label").forEach((el) => {
      el.textContent = isLight ? "Светлая" : "Тёмная";
    });
    window.dispatchEvent(new CustomEvent("defensemood-theme", { detail: { theme } }));
  }

  function initTheme() {
    applyTheme(getStoredTheme());
    document.querySelectorAll("#themeToggle, .theme-toggle").forEach((btn) => {
      if (btn.__themeBound) return;
      btn.__themeBound = true;
      btn.addEventListener("click", () => {
        const current = document.documentElement.getAttribute("data-theme") || "dark";
        applyTheme(current === "light" ? "dark" : "light");
      });
    });
  }

  function getChartColors() {
    const isLight = document.documentElement.getAttribute("data-theme") === "light";
    return {
      grid: isLight ? "rgba(15,23,42,0.08)" : "rgba(148,163,184,0.12)",
      text: isLight ? "#64748b" : "#94a3b8",
    };
  }

  window.DefenseMoodTheme = { initTheme, applyTheme, getChartColors };

  function initMobileNav() {
    const toggle = document.getElementById("navToggle");
    const nav = document.getElementById("topbarNav");
    if (!toggle || !nav) return;
    toggle.addEventListener("click", () => {
      const open = nav.classList.toggle("is-open");
      toggle.setAttribute("aria-expanded", open ? "true" : "false");
    });
    nav.querySelectorAll("a, button").forEach((el) => {
      el.addEventListener("click", () => {
        nav.classList.remove("is-open");
        toggle.setAttribute("aria-expanded", "false");
      });
    });
  }

  const CAMERA_STATES = {
    idle: {
      icon: "📷",
      title: "Камера не активна",
      desc: "Нажмите «Старт сессии», чтобы запустить видеопоток и анализ эмоций.",
    },
    loading: {
      icon: "",
      title: "Подключение камеры…",
      desc: "Разрешите доступ к камере в браузере, если появится запрос.",
    },
    live: {
      icon: "",
      title: "",
      desc: "",
    },
    active: {
      icon: "",
      title: "",
      desc: "",
    },
    error: {
      icon: "⚠️",
      title: "Ошибка камеры",
      desc: "Не удалось получить видеопоток. Проверьте подключение и разрешения.",
    },
    denied: {
      icon: "🔒",
      title: "Доступ к камере запрещён",
      desc: "Разрешите камеру в настройках браузера и обновите страницу.",
    },
  };

  function setCameraState(stageEl, state, overrides = {}) {
    if (!stageEl) return;
    const cfg = { ...(CAMERA_STATES[state] || CAMERA_STATES.idle), ...overrides };
    stageEl.dataset.state = state;
    const icon = stageEl.querySelector(".video-stage__state-icon, [id$='CameraStateIcon']");
    const title = stageEl.querySelector(".video-stage__state-title, [id$='CameraStateTitle']");
    const desc = stageEl.querySelector(".video-stage__state-desc, [id$='CameraStateDesc']");
    if (icon) icon.textContent = cfg.icon || "";
    if (title) title.textContent = cfg.title || "";
    if (desc) desc.textContent = cfg.desc || "";
  }

  function setChartEmpty(canvasId, emptyId, hasData) {
    const canvas = document.getElementById(canvasId);
    const empty = document.getElementById(emptyId);
    if (canvas) canvas.style.display = hasData ? "block" : "none";
    if (empty) empty.style.display = hasData ? "none" : "flex";
  }

  async function safeInitAuthOrRedirect() {
    try {
      await api.me();
      return true;
    } catch {
      window.location.href = "/";
      return false;
    }
  }

  function formatDate(iso) {
    try {
      const d = new Date(iso);
      return d.toLocaleString("ru-RU", { year: "2-digit", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit" });
    } catch {
      return iso;
    }
  }

  function escapeHtml(s) {
    return String(s).replace(/[&<>"']/g, (c) => ({ "&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;","'":"&#39;" }[c]));
  }

  // --- Auth page ---
  window.DefenseMoodAuth = {
    init() {
      initTheme();
      const title = document.getElementById("authTitle");
      const subtitle = document.getElementById("authSubtitle");
      const regFields = document.getElementById("registerFields");
      const commanderFullName = document.getElementById("commanderFullName");
      const company = document.getElementById("company");
      const u = document.getElementById("username");
      const p = document.getElementById("password");
      const toast = document.getElementById("toast");
      const btnLogin = document.getElementById("btnLogin");
      const btnRegister = document.getElementById("btnRegister");
      const btnBack = document.getElementById("btnBack");

      let mode = "login"; // login | register

      function setMode(next) {
        mode = next;
        if (mode === "register") {
          title.textContent = "Регистрация командира";
          subtitle.textContent = "Введите ФИО, роту/подразделение, логин и пароль.";
          regFields.style.display = "grid";
          btnBack.style.display = "inline-flex";
          btnLogin.style.display = "none";
          btnRegister.textContent = "Создать аккаунт";
        } else {
          title.textContent = "Вход в систему";
          subtitle.textContent = "Доступ для командиров роты. Введите логин и пароль.";
          regFields.style.display = "none";
          btnBack.style.display = "none";
          btnLogin.style.display = "inline-flex";
          btnRegister.textContent = "Зарегистрироваться";
        }
      }

      btnBack?.addEventListener("click", () => setMode("login"));

      btnLogin?.addEventListener("click", async () => {
        try {
          btnLogin.disabled = true;
          const username = u.value.trim();
          const password = p.value;
          if (!username) throw new Error("Введите логин");
          if (!password) throw new Error("Введите пароль");
          await api.login(u.value.trim(), p.value);
          window.location.href = "/dashboard";
        } catch (e) {
          showToast(toast, e.message || "Ошибка входа", false);
        } finally {
          btnLogin.disabled = false;
        }
      });

      btnRegister?.addEventListener("click", async () => {
        try {
          btnRegister.disabled = true;
          if (mode !== "register") {
            setMode("register");
            return;
          }

          const fullName = (commanderFullName?.value || "").trim();
          const comp = (company?.value || "").trim();
          const username = u.value.trim();
          const password = p.value;

          if (!fullName || fullName.length < 2) throw new Error("Введите ФИО командира (минимум 2 символа)");
          if (!comp) throw new Error("Введите роту / подразделение");
          if (!username) throw new Error("Логин не должен быть пустым");
          if (username.length < 3) throw new Error("Логин должен быть минимум 3 символа");
          if (!password) throw new Error("Пароль не должен быть пустым");
          if (password.length < 6) throw new Error("Пароль должен быть минимум 6 символов");

          await api.request("/api/auth/register", {
            method: "POST",
            body: { commander_full_name: fullName, company: comp, username, password },
          });
          window.location.href = "/dashboard";
        } catch (e) {
          showToast(toast, e.message || "Ошибка регистрации", false);
        } finally {
          btnRegister.disabled = false;
        }
      });

      setMode("login");
    },
  };

  // --- Dashboard ---
  window.DefenseMoodDashboard = {
    async init() {
      if (!(await safeInitAuthOrRedirect())) return;
      initTheme();
      initMobileNav();
      setChartEmpty("timelineChart", "timelineEmpty", false);
      setChartEmpty("pieChart", "pieEmpty", false);

      const btnLogout = document.getElementById("btnLogout");
      btnLogout?.addEventListener("click", async () => {
        await api.logout().catch(() => {});
        window.location.href = "/";
      });

      const health = await api.health().catch(() => ({ ok: true }));
      document.getElementById("emotionMode").textContent = health.emotion_mode || "—";
      document.getElementById("faceIdMode").textContent = health.face_id_enabled ? "вкл." : "выкл.";

      const video = document.getElementById("video");
      const overlay = document.getElementById("overlay");
      const badge = document.getElementById("emotionBadge");
      const soldierBadge = document.getElementById("soldierBadge");
      const faceInfo = document.getElementById("faceInfo");
      const frameWarnings = document.getElementById("frameWarnings");
      const sessionIdEl = document.getElementById("sessionId");
      const btnStart = document.getElementById("btnStart");
      const btnStop = document.getElementById("btnStop");
      const videoStage = document.getElementById("videoStage");

      const conclusionEl = document.getElementById("conclusion");
      const recsEl = document.getElementById("recs");

      let stream = null;
      let sessionId = null;
      let timer = null;
      let timelineChart = null;
      let pieChart = null;
      const emoWindow = [];

      function ensureCharts() {
        if (timelineChart && pieChart) return;
        const ctx1 = document.getElementById("timelineChart");
        const ctx2 = document.getElementById("pieChart");
        setChartEmpty("timelineChart", "timelineEmpty", true);
        setChartEmpty("pieChart", "pieEmpty", true);
        const { grid: chartGrid, text: chartText } = getChartColors();
        timelineChart = new Chart(ctx1, {
          type: "line",
          data: {
            labels: [],
            datasets: [{
              label: "Уверенность",
              data: [],
              borderColor: "#3b82f6",
              backgroundColor: "rgba(59,130,246,0.15)",
              tension: 0.35,
              fill: true,
              pointRadius: 2,
              pointHoverRadius: 5,
            }],
          },
          options: {
            responsive: true,
            maintainAspectRatio: true,
            scales: {
              y: { min: 0, max: 1, grid: { color: chartGrid }, ticks: { color: chartText } },
              x: { grid: { color: chartGrid }, ticks: { color: chartText, maxTicksLimit: 8 } },
            },
            plugins: { legend: { display: false } },
          },
        });
        pieChart = new Chart(ctx2, {
          type: "doughnut",
          data: {
            labels: [],
            datasets: [{
              data: [],
              backgroundColor: ["#3b82f6", "#22d3ee", "#6366f1", "#8b5cf6", "#14b8a6", "#f59e0b", "#ef4444", "#64748b"],
              borderWidth: 0,
            }],
          },
          options: {
            responsive: true,
            maintainAspectRatio: true,
            plugins: { legend: { position: "bottom", labels: { color: chartText, padding: 14 } } },
          },
        });
      }

      function refreshChartTheme() {
        if (!timelineChart && !pieChart) return;
        const { grid, text } = getChartColors();
        if (timelineChart) {
          timelineChart.options.scales.y.grid.color = grid;
          timelineChart.options.scales.y.ticks.color = text;
          timelineChart.options.scales.x.grid.color = grid;
          timelineChart.options.scales.x.ticks.color = text;
          timelineChart.update("none");
        }
        if (pieChart) {
          pieChart.options.plugins.legend.labels.color = text;
          pieChart.update("none");
        }
      }

      window.addEventListener("defensemood-theme", refreshChartTheme);

      async function startCamera() {
        if (stream) return;
        setCameraState(videoStage, "loading");
        try {
          stream = await navigator.mediaDevices.getUserMedia({
            video: { width: { ideal: 1280 }, height: { ideal: 720 }, facingMode: "user" },
            audio: false,
          });
          video.srcObject = stream;
          await video.play();
          setCameraState(videoStage, sessionId ? "live" : "active");
        } catch (e) {
          const denied = e && (e.name === "NotAllowedError" || e.name === "PermissionDeniedError");
          setCameraState(videoStage, denied ? "denied" : "error", {
            desc: denied
              ? "Разрешите камеру в настройках браузера и нажмите «Старт сессии» снова."
              : (e.message || CAMERA_STATES.error.desc),
          });
          throw e;
        }
      }

      function stopCamera() {
        if (stream) {
          stream.getTracks().forEach((t) => t.stop());
          stream = null;
        }
        if (video) video.srcObject = null;
        setCameraState(videoStage, "idle");
      }

      function resizeOverlay() {
        if (!overlay || !video) return;
        overlay.width = video.videoWidth || 1280;
        overlay.height = video.videoHeight || 720;
      }

      async function tick() {
        if (!sessionId || !video.videoWidth) return;
        resizeOverlay();
        const w = 640;
        const h = Math.round((video.videoHeight / video.videoWidth) * w);
        const canvas = document.createElement("canvas");
        canvas.width = w;
        canvas.height = h;
        const ctx = canvas.getContext("2d");
        ctx.drawImage(video, 0, 0, w, h);
        const b64 = canvas.toDataURL("image/jpeg", 0.72);

        let out;
        try {
          out = await api.analyzeFrame(sessionId, b64);
        } catch (e) {
          badge.textContent = `Ошибка анализа: ${e.message || "—"}`;
          return;
        }
        // Smooth emotion label to avoid "sticking" on noisy frames
        emoWindow.push(out.emotion);
        if (emoWindow.length > 8) emoWindow.shift();
        const counts = emoWindow.reduce((m, x) => (m[x] = (m[x] || 0) + 1, m), {});
        const top = Object.entries(counts).sort((a,b) => b[1]-a[1])[0]?.[0] || out.emotion;
        badge.textContent = `${top} • ${(out.confidence * 100).toFixed(0)}%`;
        soldierBadge.textContent = out.soldier_name ? `Солдат: ${out.soldier_name}` : (out.soldier_id ? `Солдат ID: ${out.soldier_id}` : "Солдат: —");

        if (faceInfo) {
          const eng = out.face_engine || "—";
          const conf = (out.face_confidence === null || out.face_confidence === undefined) ? "—" : `${Math.round(out.face_confidence * 100)}%`;
          const dist = (out.face_distance === null || out.face_distance === undefined) ? "—" : out.face_distance.toFixed(3);
          const who = out.soldier_name ? out.soldier_name : (out.soldier_id ? `ID ${out.soldier_id}` : "нет совпадения");
          faceInfo.innerHTML = `
            <div><b>Движок</b>: ${eng}</div>
            <div><b>Совпадение</b>: ${escapeHtml(who)}</div>
            <div><b>Confidence</b>: ${conf} <span class="muted small">(чем выше — тем лучше)</span></div>
            <div><b>Distance</b>: ${dist} <span class="muted small">(чем ниже — тем лучше)</span></div>
          `;
        }

        if (frameWarnings) {
          const w = out.warnings || [];
          frameWarnings.textContent = w.length ? ("Качество кадра: " + w.join(" ")) : "";
        }

        // simple overlay animation
        const octx = overlay.getContext("2d");
        octx.clearRect(0, 0, overlay.width, overlay.height);
        octx.fillStyle = "rgba(56,189,248,.18)";
        octx.fillRect(0, 0, overlay.width, 6);

        // Face box debug (shows if detector sees a face)
        if (out.face_box && typeof out.face_box.x === "number") {
          const sx = overlay.width / w;
          const sy = overlay.height / h;
          const x = out.face_box.x * sx;
          const y = out.face_box.y * sy;
          const bw = out.face_box.w * sx;
          const bh = out.face_box.h * sy;

          octx.strokeStyle = "rgba(56,189,248,.95)";
          octx.lineWidth = Math.max(2, overlay.width / 500);
          octx.shadowColor = "rgba(37,99,235,.35)";
          octx.shadowBlur = 12;
          octx.strokeRect(x, y, bw, bh);
          octx.shadowBlur = 0;

          octx.fillStyle = "rgba(255,255,255,.92)";
          octx.strokeStyle = "rgba(231,237,246,.9)";
          octx.lineWidth = 1;
          const label = "лицо найдено";
          octx.font = `${Math.max(12, Math.round(overlay.width / 70))}px Arial`;
          const pad = 8;
          const tw = octx.measureText(label).width;
          const lx = Math.max(10, x);
          const ly = Math.max(18, y - 10);
          octx.fillRect(lx, ly - 18, tw + pad * 2, 22);
          octx.strokeRect(lx, ly - 18, tw + pad * 2, 22);
          octx.fillStyle = "rgba(11,18,32,.92)";
          octx.fillText(label, lx + pad, ly - 2);
        }

        ensureCharts();
        const label = new Date().toLocaleTimeString("ru-RU", { hour: "2-digit", minute: "2-digit", second: "2-digit" });
        timelineChart.data.labels.push(label);
        timelineChart.data.datasets[0].data.push(out.confidence);
        if (timelineChart.data.labels.length > 40) {
          timelineChart.data.labels.shift();
          timelineChart.data.datasets[0].data.shift();
        }
        timelineChart.update("none");
      }

      btnStart?.addEventListener("click", async () => {
        btnStart.disabled = true;
        try {
          await startCamera();
          const s = await api.startSession(null);
          sessionId = s.id;
          sessionIdEl.textContent = String(sessionId);
          btnStop.disabled = false;
          setCameraState(videoStage, "live");
          badge.textContent = "Сессия запущена…";
          conclusionEl.textContent = "Идёт сбор данных. Остановите сессию для аналитики.";
          recsEl.innerHTML = `<li class="muted">—</li>`;

          timer = setInterval(() => tick().catch(() => {}), 500);
          tick().catch(() => {});
        } catch (e) {
          badge.textContent = "Ошибка запуска";
          if (!stream) setCameraState(videoStage, "error", { desc: e.message || "Не удалось запустить сессию." });
        } finally {
          btnStart.disabled = false;
        }
      });

      btnStop?.addEventListener("click", async () => {
        btnStop.disabled = true;
        try {
          if (timer) clearInterval(timer);
          timer = null;
          if (sessionId) await api.stopSession(sessionId);

          const a = await api.analytics(sessionId);
          ensureCharts();

          // Update charts with analytics
          timelineChart.data.labels = a.timeline.map((x) => new Date(x.t).toLocaleTimeString("ru-RU", { hour: "2-digit", minute: "2-digit", second: "2-digit" }));
          timelineChart.data.datasets[0].data = a.timeline.map((x) => x.confidence);
          timelineChart.update();

          pieChart.data.labels = Object.keys(a.percentages);
          pieChart.data.datasets[0].data = Object.values(a.percentages);
          pieChart.update();

          conclusionEl.textContent = a.conclusion;
          recsEl.innerHTML = a.recommendations.map((r) => `<li>${r}</li>`).join("");
          badge.textContent = "Сессия завершена";
        } catch {
          badge.textContent = "Ошибка остановки";
        } finally {
          stopCamera();
          sessionId = null;
          sessionIdEl.textContent = "—";
          btnStop.disabled = true;
        }
      });
    },
  };

  // --- Личный кабинет (бывш. Admin) ---
  window.DefenseMoodAdmin = {
    async init() {
      if (!(await safeInitAuthOrRedirect())) return;
      initTheme();

      const btnLogout = document.getElementById("btnLogout");
      btnLogout?.addEventListener("click", async () => {
        await api.logout().catch(() => {});
        window.location.href = "/";
      });

      const toast = document.getElementById("toast");
      const form = document.getElementById("soldierForm");
      const idEl = document.getElementById("soldierId");
      const fullName = document.getElementById("fullName");
      const age = document.getElementById("age");
      const unit = document.getElementById("unit");
      const notes = document.getElementById("notes");
      const btnReset = document.getElementById("btnReset");

      const q = document.getElementById("q");
      const unitFilter = document.getElementById("unitFilter");
      const btnRefresh = document.getElementById("btnRefresh");
      const tableBody = document.querySelector("#soldiersTable tbody");

      const faceSoldierId = document.getElementById("faceSoldierId");
      const btnStartFaceCam = document.getElementById("btnStartFaceCam");
      const btnCaptureFace = document.getElementById("btnCaptureFace");
      const btnStopFaceCam = document.getElementById("btnStopFaceCam");
      const faceVideo = document.getElementById("faceVideo");
      const faceOverlay = document.getElementById("faceOverlay");
      const faceHint = document.getElementById("faceHint");
      const faceVideoStage = document.getElementById("faceVideoStage");
      const facesBody = document.querySelector("#facesTable tbody");
      let faceStream = null;
      const btnExportKnownFaces = document.getElementById("btnExportKnownFaces");
      const knownFacesStatus = document.getElementById("knownFacesStatus");

      // --- Cabinet UI ---
      let allSoldiersCache = [];
      let selectedSoldierId = null;
      let profileTimelineChart = null;
      let profilePieChart = null;

      const soldierGrid = document.getElementById("soldierGrid");
      const soldierSearchQuick = document.getElementById("soldierSearchQuick");
      const profileEmpty = document.getElementById("profileEmpty");
      const profilePanel = document.getElementById("profilePanel");
      const legacyPanel = document.getElementById("legacyPanel");
      const legacyToggle = document.getElementById("legacyToggle");

      function initCabinetNav() {
        const sidebar = document.getElementById("cabinetSidebar");
        const overlay = document.getElementById("cabinetOverlay");
        const sidebarBtn = document.getElementById("cabinetSidebarToggle");
        const navLegacy = document.getElementById("navLegacy");

        sidebarBtn?.addEventListener("click", () => {
          sidebar?.classList.toggle("is-open");
          overlay?.classList.toggle("is-visible");
        });
        overlay?.addEventListener("click", () => {
          sidebar?.classList.remove("is-open");
          overlay?.classList.remove("is-visible");
        });

        document.querySelectorAll(".cabinet-nav__link[data-section]").forEach((link) => {
          link.addEventListener("click", (e) => {
            const sec = link.getAttribute("data-section");
            if (sec === "legacy") {
              e.preventDefault();
              legacyPanel?.classList.add("is-open");
              legacyToggle?.setAttribute("aria-expanded", "true");
              document.getElementById("section-legacy")?.scrollIntoView({ behavior: "smooth" });
            } else {
              document.querySelectorAll(".cabinet-nav__link").forEach((l) => l.classList.remove("is-active"));
              link.classList.add("is-active");
            }
            sidebar?.classList.remove("is-open");
            overlay?.classList.remove("is-visible");
          });
        });

        legacyToggle?.addEventListener("click", () => {
          const open = legacyPanel?.classList.toggle("is-open");
          legacyToggle?.setAttribute("aria-expanded", open ? "true" : "false");
        });

        document.getElementById("btnOpenLegacyForSoldier")?.addEventListener("click", () => {
          if (selectedSoldierId) faceSoldierId.value = String(selectedSoldierId);
          legacyPanel?.classList.add("is-open");
          legacyToggle?.setAttribute("aria-expanded", "true");
          document.getElementById("section-legacy")?.scrollIntoView({ behavior: "smooth" });
        });

        const dateEl = document.getElementById("topbarDate");
        if (dateEl) {
          dateEl.textContent = new Date().toLocaleDateString("ru-RU", {
            weekday: "long",
            day: "numeric",
            month: "long",
            year: "numeric",
          });
        }
      }

      async function loadCabinetOverview() {
        try {
          const o = await api.cabinetOverview();
          document.getElementById("commanderName").textContent = o.commander_full_name || o.username;
          document.getElementById("commanderUnit").textContent = `🏛 ${o.company || "—"}`;
          document.getElementById("commanderLogin").textContent = `👤 ${o.username}`;
          document.getElementById("commanderSummary").textContent = o.summary;
          document.getElementById("kpiSoldiers").textContent = String(o.soldiers_total);
          document.getElementById("kpiFaceId").textContent = String(o.soldiers_with_face_id);
          document.getElementById("kpiSessions").textContent = String(o.sessions_total);
          const sys = o.system_ok ? "Онлайн" : "Ошибка";
          document.getElementById("kpiSystem").textContent = sys;
        } catch {
          document.getElementById("commanderSummary").textContent = "Не удалось загрузить сводку.";
        }
      }

      function renderSoldierGrid(list) {
        if (!soldierGrid) return;
        if (!list.length) {
          soldierGrid.innerHTML = `<p class="muted" style="padding:16px;grid-column:1/-1">Нет солдат. Добавьте в разделе управления.</p>`;
          return;
        }
        soldierGrid.innerHTML = list.map((s) => {
          const sel = selectedSoldierId === s.id ? " is-selected" : "";
          const av = `/api/soldiers/${s.id}/avatar`;
          return `
            <button type="button" class="soldier-card${sel}" data-sid="${s.id}" role="option" aria-selected="${selectedSoldierId === s.id}">
              <img class="soldier-card__avatar" src="${av}" alt="" onerror="this.style.display='none';this.nextElementSibling.style.display='flex'" />
              <div class="soldier-card__avatar soldier-card__avatar--empty" style="display:none">👤</div>
              <div class="soldier-card__name">${escapeHtml(s.full_name)}</div>
              <div class="soldier-card__unit">${escapeHtml(s.unit)} · ID ${s.id}</div>
            </button>
          `;
        }).join("");
      }

      function filterSoldierGrid() {
        const q = (soldierSearchQuick?.value || "").trim().toLowerCase();
        const filtered = !q
          ? allSoldiersCache
          : allSoldiersCache.filter(
              (s) =>
                s.full_name.toLowerCase().includes(q) ||
                s.unit.toLowerCase().includes(q) ||
                String(s.id).includes(q)
            );
        renderSoldierGrid(filtered);
      }

      function ensureProfileCharts() {
        const { grid, text } = getChartColors();
        if (!profileTimelineChart) {
          profileTimelineChart = new Chart(document.getElementById("profileTimelineChart"), {
            type: "line",
            data: {
              labels: [],
              datasets: [{
                label: "Уверенность",
                data: [],
                borderColor: "#3b82f6",
                backgroundColor: "rgba(59,130,246,0.12)",
                tension: 0.35,
                fill: true,
                pointRadius: 0,
              }],
            },
            options: {
              responsive: true,
              maintainAspectRatio: false,
              scales: {
                y: { min: 0, max: 1, grid: { color: grid }, ticks: { color: text } },
                x: { grid: { color: grid }, ticks: { color: text, maxTicksLimit: 6 } },
              },
              plugins: { legend: { display: false } },
            },
          });
        }
        if (!profilePieChart) {
          profilePieChart = new Chart(document.getElementById("profilePieChart"), {
            type: "doughnut",
            data: {
              labels: [],
              datasets: [{
                data: [],
                backgroundColor: ["#3b82f6", "#22d3ee", "#6366f1", "#f59e0b", "#ef4444", "#14b8a6", "#64748b", "#8b5cf6"],
                borderWidth: 0,
              }],
            },
            options: {
              responsive: true,
              maintainAspectRatio: false,
              plugins: { legend: { position: "bottom", labels: { color: text, boxWidth: 12 } } },
            },
          });
        }
      }

      function refreshProfileChartTheme() {
        if (!profileTimelineChart && !profilePieChart) return;
        const { grid, text } = getChartColors();
        if (profileTimelineChart) {
          profileTimelineChart.options.scales.y.grid.color = grid;
          profileTimelineChart.options.scales.y.ticks.color = text;
          profileTimelineChart.options.scales.x.grid.color = grid;
          profileTimelineChart.options.scales.x.ticks.color = text;
          profileTimelineChart.update("none");
        }
        if (profilePieChart) {
          profilePieChart.options.plugins.legend.labels.color = text;
          profilePieChart.update("none");
        }
      }

      window.addEventListener("defensemood-theme", refreshProfileChartTheme);

      async function selectSoldier(soldierId) {
        selectedSoldierId = soldierId;
        filterSoldierGrid();
        if (faceSoldierId) faceSoldierId.value = String(soldierId);

        if (profileEmpty) profileEmpty.style.display = "none";
        if (profilePanel) profilePanel.style.display = "block";
        const sub = document.getElementById("analyticsSubtitle");
        if (sub) sub.textContent = `Профиль и аналитика · ID ${soldierId}`;

        const av = document.getElementById("profileAvatar");
        const avPh = document.getElementById("profileAvatarPh");
        av.src = `/api/soldiers/${soldierId}/avatar?t=${Date.now()}`;
        av.hidden = false;
        av.onload = () => { avPh.style.display = "none"; };
        av.onerror = () => { av.hidden = true; avPh.style.display = "flex"; };

        try {
          const p = await api.soldierProfile(soldierId);
          const s = p.soldier;
          document.getElementById("profileName").textContent = s.full_name;
          document.getElementById("profileId").textContent = String(s.id);
          document.getElementById("profileUnit").textContent = s.unit;
          document.getElementById("profileAge").textContent = `${s.age} лет`;
          document.getElementById("profileLastActive").textContent = p.last_activity
            ? formatDate(p.last_activity)
            : "—";
          document.getElementById("profileSessions").textContent = String(p.sessions_count);

          const badge = document.getElementById("profileStatusBadge");
          badge.textContent = p.status_label;
          badge.className = `status-badge status-badge--${p.status}`;

          document.getElementById("metricStress").textContent = `${p.stress_score}%`;
          document.getElementById("metricAnxiety").textContent = `${p.anxiety_score}%`;
          document.getElementById("metricStability").textContent = `${Math.round(p.stability_score)}%`;

          const emo = p.current_emotion
            ? `${p.current_emotion} · ${Math.round((p.current_confidence || 0) * 100)}%`
            : "Нет данных";
          document.getElementById("profileCurrentEmotion").textContent = emo;

          const tags = document.getElementById("profileEmotionTags");
          tags.innerHTML = Object.entries(p.percentages || {})
            .slice(0, 6)
            .map(([k, v]) => `<span class="emotion-tag">${escapeHtml(k)} <b>${v}%</b></span>`)
            .join("") || `<span class="muted small">Нет событий</span>`;

          document.getElementById("profileConclusion").textContent = p.conclusion;
          document.getElementById("profileRecs").innerHTML = (p.recommendations || [])
            .map((r) => `<li>${escapeHtml(r)}</li>`)
            .join("");

          ensureProfileCharts();
          profileTimelineChart.data.labels = (p.timeline || []).map((x) =>
            new Date(x.t).toLocaleTimeString("ru-RU", { hour: "2-digit", minute: "2-digit" })
          );
          profileTimelineChart.data.datasets[0].data = (p.timeline || []).map((x) => x.confidence);
          profileTimelineChart.update();

          profilePieChart.data.labels = Object.keys(p.percentages || {});
          profilePieChart.data.datasets[0].data = Object.values(p.percentages || {});
          profilePieChart.update();
        } catch (e) {
          showToast(toast, e.message || "Ошибка загрузки профиля", false);
        }
      }

      soldierGrid?.addEventListener("click", (e) => {
        const card = e.target.closest(".soldier-card");
        if (!card) return;
        selectSoldier(Number(card.getAttribute("data-sid"))).catch(() => {});
      });

      soldierSearchQuick?.addEventListener("input", () => {
        clearTimeout(soldierSearchQuick.__t);
        soldierSearchQuick.__t = setTimeout(filterSoldierGrid, 200);
      });

      async function loadAllSoldiersForCabinet() {
        allSoldiersCache = await api.listSoldiers({});
        filterSoldierGrid();
      }

      initCabinetNav();
      await loadCabinetOverview();
      await loadAllSoldiersForCabinet();

      async function startFaceCam() {
        if (faceStream) return;
        setCameraState(faceVideoStage, "loading", {
          title: "Подключение камеры…",
          desc: "Разрешите доступ к камере для съёмки эталонного фото.",
        });
        try {
          faceStream = await navigator.mediaDevices.getUserMedia({
            video: { width: { ideal: 1280 }, height: { ideal: 720 }, facingMode: "user" },
            audio: false,
          });
          faceVideo.srcObject = faceStream;
          await faceVideo.play();
          setCameraState(faceVideoStage, "live");
          faceHint.textContent = "Смотрите в камеру · нажмите «Снять фото»";
          btnCaptureFace.disabled = false;
          btnStopFaceCam.disabled = false;
          btnStartFaceCam.disabled = true;
        } catch (e) {
          const denied = e && (e.name === "NotAllowedError" || e.name === "PermissionDeniedError");
          setCameraState(faceVideoStage, denied ? "denied" : "error");
          faceHint.textContent = denied ? "Доступ запрещён" : "Ошибка камеры";
          throw e;
        }
      }

      function stopFaceCam() {
        if (faceStream) {
          faceStream.getTracks().forEach((t) => t.stop());
          faceStream = null;
        }
        if (faceVideo) faceVideo.srcObject = null;
        setCameraState(faceVideoStage, "idle", {
          title: "Камера выключена",
          desc: "Введите ID солдата и нажмите «Включить камеру».",
        });
        faceHint.textContent = "Камера выключена";
        btnCaptureFace.disabled = true;
        btnStopFaceCam.disabled = true;
        btnStartFaceCam.disabled = false;
      }

      function captureFaceFrameB64() {
        const w = 720;
        const h = Math.round((faceVideo.videoHeight / faceVideo.videoWidth) * w);
        const canvas = document.createElement("canvas");
        canvas.width = w;
        canvas.height = h;
        const ctx = canvas.getContext("2d");
        ctx.drawImage(faceVideo, 0, 0, w, h);
        return canvas.toDataURL("image/jpeg", 0.9);
      }

      function resetForm() {
        idEl.value = "";
        fullName.value = "";
        age.value = "20";
        unit.value = "";
        notes.value = "";
      }

      async function refreshSoldiers() {
        const rows = await api.listSoldiers({ q: q.value.trim() || undefined, unit: unitFilter.value.trim() || undefined });
        if (!rows.length) {
          tableBody.innerHTML = `<tr class="table-empty"><td colspan="6">Солдаты не найдены</td></tr>`;
          return;
        }
        tableBody.innerHTML = rows.map((s) => {
          return `
            <tr>
              <td>${s.id}</td>
              <td><b>${escapeHtml(s.full_name)}</b><div class="muted small">${escapeHtml(s.notes || "")}</div></td>
              <td>${s.age}</td>
              <td>${escapeHtml(s.unit)}</td>
              <td>${formatDate(s.created_at)}</td>
              <td class="actions">
                <button class="btn btn-ghost btn-sm" data-act="edit" data-id="${s.id}">Редактировать</button>
                <button class="btn btn-ghost btn-sm" data-act="del" data-id="${s.id}">Удалить</button>
              </td>
            </tr>
          `;
        }).join("");
      }

      async function loadFacesForSoldier(soldierId) {
        const faces = await api.listFaces(soldierId);
        if (!faces.length) {
          facesBody.innerHTML = `<tr class="table-empty"><td colspan="4">Нет фото для солдата #${soldierId}</td></tr>`;
          return;
        }
        facesBody.innerHTML = faces.map((f) => `
          <tr>
            <td>${f.id}</td>
            <td>${f.soldier_id}</td>
            <td class="muted small">${escapeHtml(f.image_path)}</td>
            <td class="actions">
              <button class="btn btn-ghost btn-sm" data-face-del="${f.id}">Удалить</button>
            </td>
          </tr>
        `).join("");
      }

      async function refreshKnownFacesStatus() {
        if (!knownFacesStatus) return;
        try {
          const people = await api.listKnownFaces();
          const dims = people?.[0]?.embedding_dim || 0;
          knownFacesStatus.textContent = people.length ? `${people.length} чел. (dim=${dims})` : "пока пусто";
        } catch {
          knownFacesStatus.textContent = "не удалось прочитать";
        }
      }

      function escapeHtml(s) {
        return String(s).replace(/[&<>"']/g, (c) => ({ "&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;","'":"&#39;" }[c]));
      }

      form.addEventListener("submit", async (e) => {
        e.preventDefault();
        const payload = {
          full_name: fullName.value.trim(),
          age: Number(age.value),
          unit: unit.value.trim(),
          notes: notes.value.trim() || null,
        };
        try {
          if (!payload.full_name || !payload.unit) throw new Error("Заполните ФИО и подразделение");
          const id = idEl.value ? Number(idEl.value) : null;
          if (id) {
            await api.updateSoldier(id, payload);
            showToast(toast, "Солдат обновлён", true);
          } else {
            const created = await api.createSoldier(payload);
            showToast(toast, `Солдат добавлен (ID: ${created.id})`, true);
            selectSoldier(created.id).catch(() => {});
          }
          resetForm();
          await refreshSoldiers();
          await loadAllSoldiersForCabinet();
          await loadCabinetOverview();
        } catch (err) {
          showToast(toast, err.message || "Ошибка сохранения", false);
        }
      });

      btnReset?.addEventListener("click", () => resetForm());
      btnRefresh?.addEventListener("click", () => {
        refreshSoldiers().catch(() => {});
        loadAllSoldiersForCabinet().catch(() => {});
        loadCabinetOverview().catch(() => {});
      });
      q?.addEventListener("input", () => { clearTimeout(q.__t); q.__t = setTimeout(() => refreshSoldiers().catch(() => {}), 250); });
      unitFilter?.addEventListener("input", () => { clearTimeout(unitFilter.__t); unitFilter.__t = setTimeout(() => refreshSoldiers().catch(() => {}), 250); });

      document.getElementById("soldiersTable").addEventListener("click", async (e) => {
        const btn = e.target.closest("button");
        if (!btn) return;
        const act = btn.getAttribute("data-act");
        const id = Number(btn.getAttribute("data-id"));
        if (act === "edit") {
          const rows = await api.listSoldiers({ q: String(id) }); // quick fallback; we will fetch by scanning table
          // better: find in table cache by reading row text
          // We'll just pull list and find exact id:
          const all = await api.listSoldiers({});
          const s = all.find(x => x.id === id);
          if (!s) return;
          idEl.value = String(s.id);
          fullName.value = s.full_name;
          age.value = String(s.age);
          unit.value = s.unit;
          notes.value = s.notes || "";
          showToast(toast, `Редактирование: ID ${s.id}`, true);
          selectSoldier(s.id).catch(() => {});
          document.getElementById("section-analytics")?.scrollIntoView({ behavior: "smooth" });
        } else if (act === "del") {
          if (!confirm("Удалить солдата?")) return;
          await api.deleteSoldier(id);
          showToast(toast, "Удалено", true);
          if (selectedSoldierId === id) {
            selectedSoldierId = null;
            profilePanel.style.display = "none";
            profileEmpty.style.display = "block";
          }
          await refreshSoldiers();
          await loadAllSoldiersForCabinet();
          await loadCabinetOverview();
        }
      });

      btnStartFaceCam?.addEventListener("click", async () => {
        try {
          await startFaceCam();
        } catch (e) {
          showToast(toast, "Не удалось открыть камеру (разрешения?)", false);
        }
      });

      btnStopFaceCam?.addEventListener("click", () => stopFaceCam());

      btnCaptureFace?.addEventListener("click", async () => {
        try {
          const sid = Number(faceSoldierId.value);
          if (!sid) throw new Error("Введите ID солдата");
          if (!faceStream) throw new Error("Включите камеру");
          btnCaptureFace.disabled = true;
          const b64 = captureFaceFrameB64();
          await api.captureFace(sid, b64);
          showToast(toast, "Фото добавлено в Face ID", true);
          await loadFacesForSoldier(sid);
          if (selectedSoldierId === sid) selectSoldier(sid).catch(() => {});
          await loadCabinetOverview();
        } catch (e) {
          showToast(toast, e.message || "Ошибка Face ID", false);
        } finally {
          btnCaptureFace.disabled = !faceStream;
        }
      });

      btnExportKnownFaces?.addEventListener("click", async () => {
        try {
          btnExportKnownFaces.disabled = true;
          const out = await api.exportKnownFaces();
          showToast(toast, `Экспортировано: ${out.count} (dim=${out.embedding_dim || "—"})`, true);
          await refreshKnownFacesStatus();
        } catch (e) {
          showToast(toast, e.message || "Ошибка экспорта", false);
        } finally {
          btnExportKnownFaces.disabled = false;
        }
      });

      document.getElementById("facesTable").addEventListener("click", async (e) => {
        const btn = e.target.closest("button");
        if (!btn) return;
        const fid = btn.getAttribute("data-face-del");
        if (!fid) return;
        await api.deleteFace(Number(fid));
        showToast(toast, "Фото удалено", true);
        const sid = Number(faceSoldierId.value);
        if (sid) await loadFacesForSoldier(sid);
      });

      await refreshSoldiers();
      await refreshKnownFacesStatus();
    },
  };
})();

