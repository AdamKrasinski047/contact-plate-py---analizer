/**
 * Contact-Plate-Py Breadboard AI Analyzer — Frontend Workbench Logic
 * - 1080p 60 FPS WebRTC Camera Capture + Live FPS Meter + Bounding-Box HUD
 * - "Pokaż element do kamery" (Show-to-Camera Inspector) & Full Breadboard Scene Analyzer
 * - Polish Voice Assistant (Web Speech TTS + STT Microphone)
 * - True-Geometry Interactive 830-Point Breadboard + Arduino Uno R3 / ESP32 SVG Renderer
 * - Few-Shot Live Camera ML Trainer & WebSocket USB Serial Voltage Telemetry
 */

const state = {
  catalog: [],
  catalogById: {},
  selectedComponentId: "potentiometer_10k",
  mcu: "arduino_uno_r3",
  voiceEnabled: true,
  lastSpokenText: "",
  cameraStream: null,
  cameraActive: false,
  currentSampleUrl: "/static/assets/samples/scene_potentiometer_uno.jpg",
  detections: [],
  currentPlan: null,
  activeWireStep: null, // null = show all wires, 1..N = highlight step
  autoScanTimer: null,
  serialConnected: false,
  telemetryWs: null,
};

const WIRE_COLORS = {
  red: "#ef4444",
  black: "#334155",
  blue: "#38bdf8",
  yellow: "#facc15",
  green: "#22c55e",
  orange: "#fb923c",
  purple: "#c084fc",
  white: "#e2e8f0",
};

// --- DOM Helpers ---
const $ = (id) => document.getElementById(id);

function escapeHtml(str) {
  return String(str || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function renderSimpleMarkdown(md) {
  let html = escapeHtml(md);
  html = html.replace(/^#### (.+)$/gm, "<h4>$1</h4>");
  html = html.replace(/^### (.+)$/gm, "<h3>$1</h3>");
  html = html.replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>");
  html = html.replace(/\*(.+?)\*/g, "<em>$1</em>");
  html = html.replace(/`([^`]+)`/g, "<code>$1</code>");
  html = html.replace(/\n/g, "<br />");
  return html;
}

// --- Polish Voice Assistant (TTS + STT) ---
function speakPolish(text, force = false) {
  if (!text) return;
  state.lastSpokenText = text;
  if (!state.voiceEnabled && !force) return;
  if (!("speechSynthesis" in window)) return;

  try {
    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(text);
    utter.lang = "pl-PL";
    utter.rate = 1.03;
    const voices = window.speechSynthesis.getVoices();
    const plVoice = voices.find((v) => v.lang && v.lang.toLowerCase().startsWith("pl"));
    if (plVoice) utter.voice = plVoice;
    window.speechSynthesis.speak(utter);
  } catch (_) {
    // Ignore autoplay restrictions
  }
}

function setupSpeechInput() {
  const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
  const micBtn = $("btn-mic-stt");
  if (!SpeechRec) {
    micBtn.title = "Rozpoznawanie mowy niedostępne w tej przeglądarce — wpisz tekst ręcznie";
    micBtn.addEventListener("click", () => $("chat-input").focus());
    return;
  }
  const rec = new SpeechRec();
  rec.lang = "pl-PL";
  rec.interimResults = false;

  micBtn.addEventListener("click", () => {
    try {
      micBtn.textContent = "Słucham...";
      rec.start();
    } catch (_) {
      micBtn.textContent = "Mikrofon";
    }
  });

  rec.onresult = (ev) => {
    const transcript = ev.results[0][0].transcript;
    $("chat-input").value = transcript;
    micBtn.textContent = "Mikrofon";
    $("chat-form").requestSubmit();
  };
  rec.onerror = () => {
    micBtn.textContent = "Mikrofon";
  };
  rec.onend = () => {
    micBtn.textContent = "Mikrofon";
  };
}

// --- Tabs ---
function switchTab(tabName) {
  for (const name of ["assistant", "schematic", "catalog"]) {
    const btn = $(`tab-btn-${name}`);
    const pane = $(`tab-pane-${name}`);
    const isTarget = name === tabName;
    btn.classList.toggle("active", isTarget);
    btn.setAttribute("aria-selected", isTarget ? "true" : "false");
    pane.classList.toggle("active", isTarget);
  }
}

// --- 1080p 60 FPS Camera Management & Frame Capture ---
async function populateCameraDevices() {
  if (!navigator.mediaDevices || !navigator.mediaDevices.enumerateDevices) return;
  try {
    const devices = await navigator.mediaDevices.enumerateDevices();
    const cams = devices.filter((d) => d.kind === "videoinput");
    const sel = $("select-camera-device");
    sel.innerHTML = "";
    if (cams.length === 0) {
      sel.innerHTML = '<option value="">Brak wykrytej kamery USB</option>';
      return;
    }
    cams.forEach((cam, idx) => {
      const opt = document.createElement("option");
      opt.value = cam.deviceId;
      opt.textContent = cam.label || `Kamera USB #${idx + 1} (1080p)`;
      sel.appendChild(opt);
    });
  } catch (_) {}
}

async function toggleCamera() {
  const video = $("camera-video");
  const img = $("preview-image");
  const btn = $("btn-start-camera");

  if (state.cameraActive && state.cameraStream) {
    state.cameraStream.getTracks().forEach((t) => t.stop());
    state.cameraStream = null;
    state.cameraActive = false;
    video.classList.add("hidden");
    img.classList.remove("hidden");
    btn.textContent = "Uruchom kamerę 1080p60";
    $("camera-spec-badge").textContent = "Kamera zatrzymana (tryb zdjęć)";
    drawDetectionsOverlay();
    return;
  }

  if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
    appendChatMessage("ai", "Przeglądarka nie udostępnia WebRTC `getUserMedia` (wymagane `localhost` lub HTTPS). Możesz korzystać z gotowych scen testowych lub wgrać zdjęcie z dysku.");
    return;
  }

  try {
    const chosenId = $("select-camera-device").value;
    const constraints = {
      audio: false,
      video: {
        width: { ideal: 1920 },
        height: { ideal: 1080 },
        frameRate: { ideal: 60, min: 30 },
        ...(chosenId ? { deviceId: { exact: chosenId } } : {}),
      },
    };
    const stream = await navigator.mediaDevices.getUserMedia(constraints);
    state.cameraStream = stream;
    state.cameraActive = true;
    video.srcObject = stream;
    await video.play();

    img.classList.add("hidden");
    video.classList.remove("hidden");
    btn.textContent = "Zatrzymaj kamerę";

    const track = stream.getVideoTracks()[0];
    const settings = track ? track.getSettings() : {};
    const rw = settings.width || video.videoWidth || 1920;
    const rh = settings.height || video.videoHeight || 1080;
    const rfps = settings.frameRate ? Math.round(settings.frameRate) : 60;
    $("camera-spec-badge").textContent = `LIVE ${rw}×${rh} @ ${rfps} FPS`;
    await populateCameraDevices();
    state.detections = [];
    drawDetectionsOverlay();
  } catch (err) {
    appendChatMessage("ai", `Nie udało się otworzyć kamery USB: <code>${escapeHtml(err.message)}</code>. Użyj scen testowych poniżej lub wgraj własne zdjęcie.`);
  }
}

function captureCurrentFrameBase64() {
  const video = $("camera-video");
  const img = $("preview-image");
  const offscreen = document.createElement("canvas");

  if (state.cameraActive && video.videoWidth > 0) {
    offscreen.width = video.videoWidth;
    offscreen.height = video.videoHeight;
    offscreen.getContext("2d").drawImage(video, 0, 0);
    return offscreen.toDataURL("image/jpeg", 0.9);
  }
  if (img.naturalWidth > 0) {
    offscreen.width = img.naturalWidth;
    offscreen.height = img.naturalHeight;
    offscreen.getContext("2d").drawImage(img, 0, 0);
    return offscreen.toDataURL("image/jpeg", 0.92);
  }
  return null;
}

// --- Bounding Box HUD Overlay ---
function drawDetectionsOverlay() {
  const canvas = $("overlay-canvas");
  const wrap = $("viewport-wrap");
  const rect = wrap.getBoundingClientRect();
  canvas.width = Math.max(1, Math.floor(rect.width));
  canvas.height = Math.max(1, Math.floor(rect.height));
  const ctx = canvas.getContext("2d");
  ctx.clearRect(0, 0, canvas.width, canvas.height);

  const video = $("camera-video");
  const img = $("preview-image");
  const srcW = state.cameraActive ? video.videoWidth : img.naturalWidth;
  const srcH = state.cameraActive ? video.videoHeight : img.naturalHeight;
  if (!srcW || !srcH) return;

  // Compute object-fit: contain box inside viewport
  const scale = Math.min(canvas.width / srcW, canvas.height / srcH);
  const drawW = srcW * scale;
  const drawH = srcH * scale;
  const offX = (canvas.width - drawW) / 2;
  const offY = (canvas.height - drawH) / 2;

  $("detection-count-badge").textContent = `${state.detections.length} wykrytych`;

  state.detections.forEach((det, idx) => {
    const [y0, x0, y1, x1] = det.box_2d || [100, 100, 900, 900];
    const px = offX + (x0 / 1000) * drawW;
    const py = offY + (y0 / 1000) * drawH;
    const pw = ((x1 - x0) / 1000) * drawW;
    const ph = ((y1 - y0) / 1000) * drawH;

    const palette = ["#1ec8c8", "#f59e0b", "#22c55e", "#38bdf8", "#fb7185"];
    const stroke = palette[idx % palette.length];

    ctx.strokeStyle = stroke;
    ctx.lineWidth = 2.4;
    ctx.strokeRect(px, py, pw, ph);

    // Corner brackets
    const cLen = Math.min(14, pw * 0.25, ph * 0.25);
    ctx.lineWidth = 3.5;
    ctx.beginPath();
    ctx.moveTo(px, py + cLen); ctx.lineTo(px, py); ctx.lineTo(px + cLen, py);
    ctx.moveTo(px + pw - cLen, py); ctx.lineTo(px + pw, py); ctx.lineTo(px + pw, py + cLen);
    ctx.stroke();

    const confPct = Math.round((det.confidence || 0.9) * 100);
    const cleanName = String(det.label_pl || "").replace(/\s*\([^)]*\)/g, "").trim();
    const shortName = cleanName.length > 26 ? `${cleanName.slice(0, 25)}…` : cleanName;
    const tag = `${shortName} (${confPct}%)`;
    ctx.font = "600 11.5px 'Space Grotesk', sans-serif";
    const textW = ctx.measureText(tag).width;
    const badgeW = textW + 12;
    const labelX = Math.max(4, Math.min(px, canvas.width - badgeW - 4));
    const labelY = py > 24 ? py - 21 : Math.min(canvas.height - 22, py + 4);
    ctx.fillStyle = "rgba(11, 17, 21, 0.9)";
    ctx.fillRect(labelX, labelY, badgeW, 19);
    ctx.fillStyle = stroke;
    ctx.fillText(tag, labelX + 6, labelY + 13.5);
  });
}

// --- Component Inspector Card ---
function renderComponentCard(comp) {
  if (!comp) return;
  state.selectedComponentId = comp.id;
  if ($("select-teach-component")) {
    $("select-teach-component").value = comp.id;
  }

  const pinsRows = (comp.pins || [])
    .map(
      (p) =>
        `<tr><td class="pin-code">${escapeHtml(p.name)}</td><td>${escapeHtml(p.description_pl)}</td></tr>`
    )
    .join("");

  const warningsHtml =
    comp.warnings_pl && comp.warnings_pl.length
      ? `<div class="warning-banner"><strong>Uwaga montażowa:</strong> ${escapeHtml(comp.warnings_pl[0])}</div>`
      : "";

  const thumbSrc = comp.thumb_data_url || (state.catalogById[comp.id] && state.catalogById[comp.id].thumb_data_url) || comp.image_url;

  $("component-inspector-container").innerHTML = `
    <article class="component-card">
      <img class="component-thumb" src="${escapeHtml(thumbSrc)}" alt="${escapeHtml(comp.name_pl)}" />
      <div class="component-meta">
        <div class="meta-badges">
          <span class="badge-voltage">${escapeHtml(comp.voltage)}</span>
          <span class="badge-esp">ESP32: ${escapeHtml(comp.esp32_compatible)}</span>
        </div>
        <h3>${escapeHtml(comp.name_pl)}</h3>
        <p style="margin:0; font-size:0.84rem; color:var(--ink-secondary);">${escapeHtml(comp.summary_pl)}</p>
        <table class="pinout-table">
          <thead><tr><th>Wyprowadzenie</th><th>Gdzie podłączyć na płytce</th></tr></thead>
          <tbody>${pinsRows}</tbody>
        </table>
        ${warningsHtml}
      </div>
    </article>
  `;

  // Populate quick project prompts for this exact component
  const prompts = [
    `Jak podłączyć ${comp.name_pl} na płytce stykowej krok po kroku?`,
    ...(comp.project_ideas_pl || []),
  ];
  const qRow = $("quick-prompts-row");
  qRow.innerHTML = "";
  prompts.slice(0, 3).forEach((pText) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "chip";
    btn.textContent = pText;
    btn.addEventListener("click", () => {
      $("chat-input").value = pText;
      $("chat-form").requestSubmit();
    });
    qRow.appendChild(btn);
  });
}

function appendChatMessage(role, htmlOrMarkdown, isRawHtml = false) {
  const log = $("chat-log");
  const div = document.createElement("div");
  div.className = `msg ${role === "user" ? "msg-user" : "msg-ai"}`;
  div.innerHTML = isRawHtml ? htmlOrMarkdown : renderSimpleMarkdown(htmlOrMarkdown);
  log.appendChild(div);
  log.scrollTop = log.scrollHeight;
}

// --- Core Vision Actions ---
async function identifyHeldComponent(sampleUrlOverride = null) {
  const btn = $("btn-identify-component");
  btn.disabled = true;
  $("viewport-status-text").textContent = "Rozpoznawanie pokazywanego elementu...";

  try {
    let resp;
    const sampleTarget = sampleUrlOverride || (!state.cameraActive ? state.currentSampleUrl : null);
    if (sampleTarget) {
      const qs = new URLSearchParams({ sample_url: sampleTarget });
      resp = await fetch(`/api/vision/identify?${qs.toString()}`);
    } else {
      resp = await fetch("/api/vision/identify", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ image_b64: captureCurrentFrameBase64() }),
      });
    }
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "Błąd identyfikacji obrazu");

    state.detections = [
      {
        component_id: data.component_id,
        label_pl: data.component.name_pl,
        confidence: data.confidence,
        box_2d: data.box_2d,
      },
    ];
    drawDetectionsOverlay();
    renderComponentCard(data.component);
    switchTab("assistant");

    $("active-backend-label").textContent = formatBackendName(data.backend_used);
    $("viewport-status-text").textContent = `Rozpoznano: ${data.component.name_pl} (${Math.round(data.confidence * 100)}%)`;

    appendChatMessage("ai", data.spoken_pl);
    speakPolish(data.spoken_pl);
  } catch (err) {
    appendChatMessage("ai", `Błąd rozpoznawania elementu: ${escapeHtml(err.message)}`);
  } finally {
    btn.disabled = false;
  }
}

async function analyzeWholeBreadboard(sampleUrlOverride = null) {
  const btn = $("btn-analyze-board");
  btn.disabled = true;
  $("viewport-status-text").textContent = "Analizuję płytkę stykową, przewody i mikrokontroler...";

  try {
    let resp;
    const sampleTarget = sampleUrlOverride || (!state.cameraActive ? state.currentSampleUrl : null);
    if (sampleTarget) {
      const qs = new URLSearchParams({ sample_url: sampleTarget });
      resp = await fetch(`/api/vision/analyze-board?${qs.toString()}`);
    } else {
      resp = await fetch("/api/vision/analyze-board", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ image_b64: captureCurrentFrameBase64() }),
      });
    }
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "Błąd analizy płytki");

    state.detections = data.detections || [];
    drawDetectionsOverlay();

    if (data.detected_mcu) {
      state.mcu = data.detected_mcu;
      $("select-mcu").value = data.detected_mcu;
    }

    const interesting = state.detections.find(
      (d) => !["breadboard_830", "jumper_wires_mm", "arduino_uno_r3", "esp32_devkit_v1"].includes(d.component_id)
    ) || state.detections[0];
    if (interesting && state.catalogById[interesting.component_id]) {
      renderComponentCard(state.catalogById[interesting.component_id]);
    }

    $("active-backend-label").textContent = formatBackendName(data.backend_used);
    $("viewport-status-text").textContent = `Analiza zakończona — wykryto ${state.detections.length} elementów układu.`;

    appendChatMessage("ai", data.analysis_pl);
    speakPolish(data.spoken_pl);
  } catch (err) {
    appendChatMessage("ai", `Błąd analizy płytki: ${escapeHtml(err.message)}`);
  } finally {
    btn.disabled = false;
  }
}

// --- Circuit Planning & Interactive 830-Point Breadboard SVG ---
async function submitCircuitGoal(ev) {
  ev.preventDefault();
  const input = $("chat-input");
  const msg = input.value.trim();
  if (!msg) return;
  input.value = "";

  appendChatMessage("user", msg);
  const btn = $("btn-send-chat");
  btn.disabled = true;

  try {
    let resp;
    if (state.cameraActive) {
      resp = await fetch("/api/chat/plan", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          message: msg,
          selected_component_id: state.selectedComponentId,
          mcu: state.mcu,
          image_b64: captureCurrentFrameBase64(),
        }),
      });
    } else {
      const qs = new URLSearchParams({
        message: msg,
        selected_component_id: state.selectedComponentId || "",
        mcu: state.mcu,
      });
      resp = await fetch(`/api/chat/plan?${qs.toString()}`);
    }
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "Błąd generowania schematu");

    $("active-backend-label").textContent = formatBackendName(data.backend_used);
    appendChatMessage("ai", data.reply_markdown_pl);
    speakPolish(data.spoken_pl);

    if (data.plan) {
      loadWiringPlan(data.plan);
      switchTab("schematic");
    }
  } catch (err) {
    appendChatMessage("ai", `Nie udało się wygenerować planu: ${escapeHtml(err.message)}`);
  } finally {
    btn.disabled = false;
  }
}

function loadWiringPlan(plan) {
  state.currentPlan = plan;
  state.activeWireStep = null;

  $("plan-mcu-badge").textContent =
    plan.mcu === "esp32_devkit_v1" ? "ESP32 DevKit V1 (3.3V)" : "Arduino Uno R3 (5V)";

  const drcBar = $("drc-status-bar");
  const issues = plan.drc_issues || [];
  if (plan.drc_passed) {
    drcBar.className = "drc-bar ok";
    const warnTxt = issues.length ? ` (${issues[0].message_pl})` : "";
    $("drc-status-text").textContent = `DRC OK — Brak zwarć zasilania i kolizji rzędów na płytce 830.${warnTxt}`;
  } else {
    drcBar.className = "drc-bar err";
    $("drc-status-text").textContent = issues.map((i) => i.message_pl).join(" | ");
  }

  $("arduino-code-pre").textContent = plan.arduino_code || "// Brak wygenerowanego kodu";
  $("code-title-label").textContent = `${plan.title_pl} — kod .ino`;

  renderWireStepsList();
  renderBreadboardSvg();
}

function renderWireStepsList() {
  const list = $("wire-steps-list");
  list.innerHTML = "";
  const plan = state.currentPlan;
  if (!plan || !plan.wires) return;

  if (state.activeWireStep === null) {
    $("step-counter-badge").textContent = `Wszystkie przewody (${plan.wires.length})`;
  } else {
    $("step-counter-badge").textContent = `Krok ${state.activeWireStep} z ${plan.wires.length}`;
  }

  plan.wires.forEach((w) => {
    const row = document.createElement("div");
    row.className = `wire-step-item ${state.activeWireStep === w.step ? "active" : ""}`;
    const hex = WIRE_COLORS[w.color] || "#38bdf8";
    row.innerHTML = `
      <span class="wire-swatch" style="background:${hex};"></span>
      <strong style="font-family:var(--font-mono); font-size:0.78rem;">#${w.step}</strong>
      <code style="font-family:var(--font-mono); font-size:0.77rem; color:hsl(36,95%,72%);">${escapeHtml(w.from_point)} &rarr; ${escapeHtml(w.to_point)}</code>
      <span style="color:var(--ink-secondary);">${escapeHtml(w.instruction_pl)}</span>
    `;
    row.addEventListener("click", () => {
      state.activeWireStep = w.step;
      renderWireStepsList();
      renderBreadboardSvg();
      speakPolish(`Krok ${w.step}. ${w.instruction_pl}`);
    });
    list.appendChild(row);
  });
}

// Coordinate mapper for 830-point breadboard + MCU header + external module pins
function resolveSvgCoords(point, mcuPinCoords, modPinCoords) {
  if (!point) return { x: 80, y: 80 };
  if (mcuPinCoords[point]) return mcuPinCoords[point];
  if (modPinCoords[point]) return modPinCoords[point];

  const bbLeft = 240;
  const colPitch = 10.2;
  const rowMap = {
    "TP+": 32,
    "TP-": 45,
    a: 74,
    b: 86,
    c: 98,
    d: 110,
    e: 122,
    f: 152,
    g: 164,
    h: 176,
    i: 188,
    j: 200,
    "BP+": 228,
    "BP-": 241,
  };

  // Terminal hole a1..j63
  const mHole = /^([a-j])(\d{1,2})$/i.exec(point);
  if (mHole) {
    const letter = mHole[1].toLowerCase();
    const num = Math.max(1, Math.min(63, parseInt(mHole[2], 10)));
    return { x: bbLeft + (num - 1) * colPitch, y: rowMap[letter] };
  }

  // Power rail TP+1..63, BP-1..63
  const mRail = /^(TP|BP)([+-])(\d{1,2})$/i.exec(point);
  if (mRail) {
    const key = `${mRail[1].toUpperCase()}${mRail[2]}`;
    const num = Math.max(1, Math.min(63, parseInt(mRail[3], 10)));
    return { x: bbLeft + (num - 1) * colPitch, y: rowMap[key] };
  }

  return { x: 180, y: 320 };
}

function renderBreadboardSvg() {
  const svg = $("breadboard-svg");
  const plan = state.currentPlan;
  const mcu = plan ? plan.mcu : state.mcu;
  const isEsp = mcu === "esp32_devkit_v1";

  const parts = [];
  // Background workbench mat
  parts.push(`<rect x="0" y="0" width="920" height="430" rx="10" fill="#0b1014" />`);

  // --- 1. Draw MCU Board on Left / Bottom-Left ---
  const mcuPinCoords = {};
  const mcuFill = isEsp ? "#1e2229" : "#0b5f7a";
  const mcuStroke = isEsp ? "#475569" : "#1693b5";
  const mcuTitle = isEsp ? "ESP32 DevKit V1 (3.3V)" : "ARDUINO UNO R3 (5V)";
  parts.push(`<rect x="16" y="24" width="194" height="382" rx="10" fill="${mcuFill}" stroke="${mcuStroke}" stroke-width="2" />`);
  parts.push(`<text x="30" y="48" fill="#f8fafc" font-family="JetBrains Mono, monospace" font-size="11.5" font-weight="700">${mcuTitle}</text>`);
  if (isEsp) {
    parts.push(`<rect x="55" y="60" width="92" height="58" rx="4" fill="#cbd5e1" stroke="#64748b" />`);
    parts.push(`<text x="76" y="93" fill="#1e293b" font-family="JetBrains Mono, monospace" font-size="11" font-weight="700">WROOM-32</text>`);
  } else {
    parts.push(`<rect x="16" y="62" width="32" height="42" rx="3" fill="#cbd5e1" />`);
    parts.push(`<rect x="66" y="135" width="38" height="125" rx="3" fill="#1e293b" />`);
  }

  const mcuPinsList = isEsp
    ? [
        "ESP32:3V3", "ESP32:VIN", "ESP32:GND",
        "ESP32:GPIO4", "ESP32:GPIO5", "ESP32:GPIO12", "ESP32:GPIO13", "ESP32:GPIO14",
        "ESP32:GPIO15", "ESP32:GPIO16", "ESP32:GPIO17", "ESP32:GPIO18", "ESP32:GPIO19",
        "ESP32:GPIO22", "ESP32:GPIO23", "ESP32:GPIO25", "ESP32:GPIO26", "ESP32:GPIO27",
        "ESP32:GPIO32", "ESP32:GPIO33", "ESP32:GPIO34", "ESP32:GPIO35",
      ]
    : [
        "UNO:5V", "UNO:3.3V", "UNO:GND", "UNO:VIN",
        "UNO:A0", "UNO:A1", "UNO:A2", "UNO:A3", "UNO:A4", "UNO:A5",
        "UNO:D2", "UNO:D3", "UNO:D4", "UNO:D5", "UNO:D6", "UNO:D7",
        "UNO:D8", "UNO:D9", "UNO:D10", "UNO:D11", "UNO:D12", "UNO:D13",
      ];

  mcuPinsList.forEach((pName, idx) => {
    const colIdx = idx < 11 ? 0 : 1;
    const rowIdx = idx < 11 ? idx : idx - 11;
    const px = colIdx === 0 ? 32 : 194;
    const py = 132 + rowIdx * 23;
    mcuPinCoords[pName] = { x: px, y: py };
    const shortLbl = pName.split(":")[1];
    const anchor = colIdx === 0 ? "start" : "end";
    const tx = colIdx === 0 ? px + 9 : px - 9;
    parts.push(`<circle cx="${px}" cy="${py}" r="4.2" fill="#0f172a" stroke="#f59e0b" stroke-width="1.5" />`);
    parts.push(`<text x="${tx}" y="${py + 3.5}" text-anchor="${anchor}" fill="#e2e8f0" font-family="JetBrains Mono, monospace" font-size="9.5">${shortLbl}</text>`);
  });

  // --- 2. Draw 830-Tie-Point Solderless Breadboard ---
  const bbX = 226;
  const bbY = 16;
  const bbW = 676;
  const bbH = 244;
  parts.push(`<rect x="${bbX}" y="${bbY}" width="${bbW}" height="${bbH}" rx="8" fill="#f1f5f9" stroke="#94a3b8" stroke-width="2" />`);
  // Power rail guide lines
  parts.push(`<line x1="${bbX + 12}" y1="26" x2="${bbX + bbW - 12}" y2="26" stroke="#ef4444" stroke-width="1.6" />`);
  parts.push(`<line x1="${bbX + 12}" y1="51" x2="${bbX + bbW - 12}" y2="51" stroke="#3b82f6" stroke-width="1.6" />`);
  parts.push(`<line x1="${bbX + 12}" y1="222" x2="${bbX + bbW - 12}" y2="222" stroke="#ef4444" stroke-width="1.6" />`);
  parts.push(`<line x1="${bbX + 12}" y1="248" x2="${bbX + bbW - 12}" y2="248" stroke="#3b82f6" stroke-width="1.6" />`);
  // Center DIP ravine
  parts.push(`<rect x="${bbX + 4}" y="131" width="${bbW - 8}" height="12" fill="#cbd5e1" />`);

  // Column numbers (1, 5, 10 .. 60) & row letters (a..j)
  const letters = [
    ["a", 74], ["b", 86], ["c", 98], ["d", 110], ["e", 122],
    ["f", 152], ["g", 164], ["h", 176], ["i", 188], ["j", 200],
  ];
  letters.forEach(([ltr, ly]) => {
    parts.push(`<text x="${bbX + 5}" y="${ly + 3}" fill="#475569" font-family="JetBrains Mono, monospace" font-size="8.5" font-weight="700">${ltr}</text>`);
  });

  for (let col = 1; col <= 63; col++) {
    const cx = 240 + (col - 1) * 10.2;
    if (col === 1 || col % 5 === 0) {
      parts.push(`<text x="${cx}" y="66" text-anchor="middle" fill="#64748b" font-family="JetBrains Mono, monospace" font-size="7.5">${col}</text>`);
      parts.push(`<text x="${cx}" y="213" text-anchor="middle" fill="#64748b" font-family="JetBrains Mono, monospace" font-size="7.5">${col}</text>`);
    }
    // Terminal holes
    letters.forEach(([, ly]) => {
      parts.push(`<rect x="${(cx - 1.6).toFixed(1)}" y="${ly - 1.6}" width="3.2" height="3.2" fill="#334155" />`);
    });
    // Power rail holes (grouped in 5s)
    if (col % 6 !== 0) {
      [32, 45, 228, 241].forEach((ry) => {
        parts.push(`<rect x="${(cx - 1.6).toFixed(1)}" y="${ry - 1.6}" width="3.2" height="3.2" fill="#334155" />`);
      });
    }
  }

  // --- 3. External Module Header Dock (bottom right, for Dupont M-F modules like ULN2003, Joystick, RTC) ---
  const modPinCoords = {};
  const modPins = [];
  if (plan) {
    (plan.placements || []).forEach((pl) => {
      (pl.pins || []).forEach((p) => {
        if (String(p.at).startsWith("MOD:") && !modPins.includes(p.at)) {
          modPins.push(p.at);
        }
      });
    });
    (plan.wires || []).forEach((w) => {
      [w.from_point, w.to_point].forEach((pt) => {
        if (String(pt).startsWith("MOD:") && !modPins.includes(pt)) {
          modPins.push(pt);
        }
      });
    });
  }

  if (modPins.length > 0) {
    parts.push(`<rect x="240" y="286" width="650" height="116" rx="8" fill="#17212b" stroke="#334155" stroke-width="1.5" />`);
    parts.push(`<text x="256" y="308" fill="#94a3b8" font-family="JetBrains Mono, monospace" font-size="10.5">MODUŁ ZEWNĘTRZNY (połączenie przewodami Męsko-Żeńskimi Dupont)</text>`);
    modPins.forEach((mp, idx) => {
      const mx = 270 + (idx % 6) * 105;
      const my = 336 + Math.floor(idx / 6) * 42;
      modPinCoords[mp] = { x: mx, y: my };
      const lbl = mp.replace(/^MOD:/, "");
      parts.push(`<circle cx="${mx}" cy="${my}" r="5" fill="#0f172a" stroke="#38bdf8" stroke-width="1.8" />`);
      parts.push(`<text x="${mx}" y="${my + 16}" text-anchor="middle" fill="#e2e8f0" font-family="JetBrains Mono, monospace" font-size="8.8">${escapeHtml(lbl)}</text>`);
    });
  } else {
    parts.push(`<text x="240" y="294" fill="#64748b" font-family="Space Grotesk, sans-serif" font-size="11.5">Kliknij dowolny krok poniżej, aby podświetlić dokładne otwory montażowe na płytce 830.</text>`);
  }

  // --- 4. Draw Placed Breadboard Components ---
  if (plan && plan.placements) {
    plan.placements.forEach((comp) => {
      const pts = (comp.pins || [])
        .filter((p) => !String(p.at).startsWith("MOD:"))
        .map((p) => ({ ...resolveSvgCoords(p.at, mcuPinCoords, modPinCoords), pin: p.pin, at: p.at }));
      if (pts.length === 0) return;

      const xs = pts.map((p) => p.x);
      const ys = pts.map((p) => p.y);
      const minX = Math.min(...xs);
      const maxX = Math.max(...xs);
      const minY = Math.min(...ys);
      const maxY = Math.max(...ys);

      if (comp.component_id.startsWith("resistor_") && pts.length === 2) {
        // Draw resistor leads + beige body between pin 0 and pin 1
        const [p0, p1] = pts;
        const midX = (p0.x + p1.x) / 2;
        const midY = (p0.y + p1.y) / 2;
        parts.push(`<line x1="${p0.x}" y1="${p0.y}" x2="${p1.x}" y2="${p1.y}" stroke="#94a3b8" stroke-width="2.4" />`);
        parts.push(`<rect x="${midX - 11}" y="${midY - 5}" width="22" height="10" rx="3" fill="#d6b88d" stroke="#78350f" stroke-width="1.2" />`);
        parts.push(`<text x="${midX}" y="${midY + 3}" text-anchor="middle" fill="#1e293b" font-family="JetBrains Mono, monospace" font-size="7" font-weight="700">${escapeHtml(comp.value || "R")}</text>`);
      } else if (comp.component_id.startsWith("led_")) {
        const ledFill =
          comp.component_id === "led_red" ? "#ef4444" : comp.component_id === "led_yellow" ? "#facc15" : "#22c55e";
        pts.forEach((p) => parts.push(`<circle cx="${p.x}" cy="${p.y}" r="3.2" fill="#475569" />`));
        const cx = (minX + maxX) / 2;
        const cy = (minY + maxY) / 2;
        parts.push(`<circle cx="${cx}" cy="${cy}" r="9" fill="${ledFill}" fill-opacity="0.88" stroke="#ffffff" stroke-width="1.4" />`);
        parts.push(`<text x="${cx}" y="${cy - 12}" text-anchor="middle" fill="#0f172a" font-family="JetBrains Mono, monospace" font-size="8" font-weight="700">LED</text>`);
      } else {
        const padX = 8;
        const padY = 7;
        parts.push(
          `<rect x="${minX - padX}" y="${minY - padY}" width="${Math.max(18, maxX - minX + padX * 2)}" height="${Math.max(16, maxY - minY + padY * 2)}" rx="4" fill="#1e293b" fill-opacity="0.88" stroke="#f59e0b" stroke-width="1.4" />`
        );
        pts.forEach((p) => {
          parts.push(`<circle cx="${p.x}" cy="${p.y}" r="3" fill="#f59e0b" />`);
        });
        const shortLbl = comp.label.slice(0, 18);
        const pillW = shortLbl.length * 5.2 + 10;
        const cxLbl = (minX + maxX) / 2;
        const cyLbl = minY + (maxY - minY) / 2;
        parts.push(`<rect x="${(cxLbl - pillW / 2).toFixed(1)}" y="${(cyLbl - 7).toFixed(1)}" width="${pillW.toFixed(1)}" height="14" rx="3" fill="#0f172a" stroke="#f59e0b" stroke-width="0.8" />`);
        parts.push(
          `<text x="${cxLbl.toFixed(1)}" y="${(cyLbl + 3).toFixed(1)}" text-anchor="middle" fill="#f8fafc" font-family="JetBrains Mono, monospace" font-size="7.8" font-weight="700">${escapeHtml(shortLbl)}</text>`
        );
      }
    });
  }

  // --- 5. Draw Jumper Wires (Curved Bézier paths + active step pulse rings) ---
  if (plan && plan.wires) {
    plan.wires.forEach((w) => {
      const isFocused = state.activeWireStep === null || state.activeWireStep === w.step;
      const opacity = isFocused ? 0.96 : 0.18;
      const width = state.activeWireStep === w.step ? 4.2 : 2.8;
      const hex = WIRE_COLORS[w.color] || "#38bdf8";

      const pA = resolveSvgCoords(w.from_point, mcuPinCoords, modPinCoords);
      const pB = resolveSvgCoords(w.to_point, mcuPinCoords, modPinCoords);
      const dx = pB.x - pA.x;
      const arcLift = Math.min(55, Math.max(18, Math.abs(dx) * 0.14));
      const cX = (pA.x + pB.x) / 2;
      const cY = Math.max(12, Math.min(pA.y, pB.y) - arcLift);

      parts.push(
        `<path d="M ${pA.x.toFixed(1)} ${pA.y.toFixed(1)} Q ${cX.toFixed(1)} ${cY.toFixed(1)} ${pB.x.toFixed(1)} ${pB.y.toFixed(1)}" fill="none" stroke="${hex}" stroke-width="${width}" stroke-linecap="round" opacity="${opacity}" />`
      );
      parts.push(`<circle cx="${pA.x.toFixed(1)}" cy="${pA.y.toFixed(1)}" r="3.6" fill="${hex}" opacity="${opacity}" />`);
      parts.push(`<circle cx="${pB.x.toFixed(1)}" cy="${pB.y.toFixed(1)}" r="3.6" fill="${hex}" opacity="${opacity}" />`);

      if (state.activeWireStep === w.step) {
        parts.push(`<circle class="svg-pulse" cx="${pA.x.toFixed(1)}" cy="${pA.y.toFixed(1)}" r="7" fill="none" stroke="#f59e0b" stroke-width="2.5" />`);
        parts.push(`<circle class="svg-pulse" cx="${pB.x.toFixed(1)}" cy="${pB.y.toFixed(1)}" r="7" fill="none" stroke="#1ec8c8" stroke-width="2.5" />`);
      }
    });
  }

  svg.innerHTML = parts.join("");
}

// --- Few-Shot Live ML Trainer ---
async function teachCurrentFrame() {
  const compId = $("select-teach-component").value;
  const b64 = captureCurrentFrameBase64();
  if (!b64 || !compId) return;

  const btn = $("btn-teach-ml");
  btn.disabled = true;
  try {
    const resp = await fetch("/api/vision/teach", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ image_b64: b64, component_id: compId }),
    });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "Błąd zapisu próbki ML");
    const compName = state.catalogById[compId] ? state.catalogById[compId].name_pl : compId;
    $("ml-samples-info").textContent = `Własne próbki ML: ${data.total_custom_samples}`;
    appendChatMessage(
      "ai",
      `Zapisano nowe próbki obrazu w lokalnym modelu ML dla elementu **${compName}** (łącznie własnych próbek: \`${data.total_custom_samples}\`).`
    );
  } catch (err) {
    appendChatMessage("ai", `Nie udało się douczyć modelu: ${escapeHtml(err.message)}`);
  } finally {
    btn.disabled = false;
  }
}

// --- Catalog & USB Serial Live Telemetry ---
function renderCatalogGrid(filterText = "") {
  const grid = $("catalog-grid");
  const q = filterText.trim().toLowerCase();
  const items = state.catalog.filter((c) => {
    if (!q) return true;
    return (
      c.name_pl.toLowerCase().includes(q) ||
      c.name_en.toLowerCase().includes(q) ||
      (c.aliases || []).some((a) => a.toLowerCase().includes(q))
    );
  });

  grid.innerHTML = "";
  items.forEach((c) => {
    const card = document.createElement("div");
    card.className = "cat-item";
    const imgSrc = c.thumb_data_url || c.image_url;
    card.innerHTML = `
      <img src="${escapeHtml(imgSrc)}" alt="${escapeHtml(c.name_pl)}" />
      <div class="cat-item-title">${escapeHtml(c.name_pl)}</div>
      <span class="mono-badge" style="align-self:flex-start;">${escapeHtml(c.category)}</span>
    `;
    card.addEventListener("click", () => {
      renderComponentCard(c);
      switchTab("assistant");
      const msg = `O, wybrałeś z katalogu ${c.name_pl}! Wyświetlam jego wyprowadzenia — napisz co chcesz z nim zbudować.`;
      appendChatMessage("ai", msg);
      speakPolish(msg);
    });
    grid.appendChild(card);
  });
}

async function initSerialControls() {
  const resp = await fetch("/api/serial/ports");
  const data = await resp.json();
  const sel = $("select-serial-port");
  sel.innerHTML = "";
  [...(data.ports || []), ...(data.simulators || [])].forEach((p) => {
    const opt = document.createElement("option");
    opt.value = p.device;
    opt.textContent = `${p.device} — ${p.description}`;
    sel.appendChild(opt);
  });
  renderTelemetrySnapshot(data.status);
}

function renderTelemetrySnapshot(snap) {
  const box = $("telemetry-meters");
  if (!snap || !snap.connected) {
    box.innerHTML = `<div style="grid-column:1/-1; font-size:0.8rem; color:var(--ink-muted);">Sonda USB nieaktywna. Wgraj <code>breadboard_probe.ino</code> na Arduino/ESP32 lub wybierz symulator powyżej i kliknij „Połącz sondę”.</div>`;
    return;
  }
  const vref = snap.board === "esp32_devkit_v1" ? 3.3 : 5.0;
  const cards = [];
  Object.entries(snap.analog_volts || {}).forEach(([pin, volts]) => {
    const pct = Math.min(100, Math.max(0, (volts / vref) * 100));
    cards.push(`
      <div class="v-meter">
        <div class="v-meter-top"><strong>${escapeHtml(pin)}</strong><span>${Number(volts).toFixed(2)} V</span></div>
        <div class="v-bar-track"><div class="v-bar-fill" style="width:${pct.toFixed(1)}%;"></div></div>
      </div>
    `);
  });
  Object.entries(snap.digital || {}).forEach(([pin, val]) => {
    cards.push(`
      <div class="v-meter">
        <div class="v-meter-top"><strong>${escapeHtml(pin)}</strong><span style="color:${val ? "var(--status-ok)" : "var(--ink-muted)"};">${val ? "HIGH" : "LOW"}</span></div>
        <div class="v-bar-track"><div class="v-bar-fill" style="width:${val ? 100 : 0}%; background:var(--accent-copper);"></div></div>
      </div>
    `);
  });
  box.innerHTML = cards.join("");
}

function startTelemetryStream() {
  stopTelemetryStream();
  state.telemetryWs = setInterval(async () => {
    if (!state.serialConnected) return;
    try {
      const r = await fetch("/api/serial/telemetry");
      if (r.ok) renderTelemetrySnapshot(await r.json());
    } catch (_) {}
  }, 1200);
}

function stopTelemetryStream() {
  if (state.telemetryWs) {
    clearInterval(state.telemetryWs);
    state.telemetryWs = null;
  }
}

// --- Settings Modal ---
function formatBackendName(code) {
  const map = {
    local_ml: "Lokalny CV+ML",
    ollama: "Ollama VLM (Lokalny)",
    gemini: "Gemini Flash Vision",
    openai: "OpenAI Vision",
  };
  return map[code] || code;
}

async function refreshProviderStatus() {
  const resp = await fetch("/api/providers/status");
  const st = await resp.json();
  $("active-backend-label").textContent = formatBackendName(st.active_backend);
  $("cfg-mode").value = st.configured_mode;
  $("cfg-ollama-url").value = st.ollama_url;
  $("cfg-ollama-model").value = st.ollama_model;
  $("ml-samples-info").textContent = `Własne próbki ML: ${st.custom_ml_samples}`;
}

async function saveProviderSettings() {
  const payload = {
    mode: $("cfg-mode").value,
    ollama_url: $("cfg-ollama-url").value,
    ollama_model: $("cfg-ollama-model").value,
  };
  if ($("cfg-gemini-key").value.trim()) {
    payload.gemini_api_key = $("cfg-gemini-key").value.trim();
  }
  if ($("cfg-openai-key").value.trim()) {
    payload.openai_api_key = $("cfg-openai-key").value.trim();
  }
  await fetch("/api/providers/config", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  await refreshProviderStatus();
  $("settings-modal").classList.add("hidden");
}

// --- Sample Chips & Bootstrap ---
function populateSamplesUI(data) {
  const container = $("samples-chip-container");
  container.innerHTML = "";

  const defaultScene = (data.desk_scenes || [])[0];
  if (defaultScene && defaultScene.preview_data_url) {
    const img = $("preview-image");
    if (!img.src) img.src = defaultScene.preview_data_url;
  }

  (data.desk_scenes || []).forEach((sc) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "chip";
    btn.textContent = sc.title_pl;
    btn.addEventListener("click", () => {
      if (state.cameraActive) toggleCamera();
      state.currentSampleUrl = sc.url;
      state.detections = [];
      drawDetectionsOverlay();
      const img = $("preview-image");
      img.onload = () => analyzeWholeBreadboard(sc.url);
      img.src = sc.preview_data_url || sc.url;
    });
    container.appendChild(btn);
  });

  (data.handheld_demos || []).forEach((hd) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "chip";
    btn.textContent = hd.title_pl;
    btn.addEventListener("click", () => {
      if (state.cameraActive) toggleCamera();
      state.currentSampleUrl = hd.url;
      state.detections = [];
      drawDetectionsOverlay();
      const img = $("preview-image");
      img.onload = () => identifyHeldComponent(hd.url);
      img.src = hd.preview_data_url || hd.url;
    });
    container.appendChild(btn);
  });
}

async function bootstrap() {
  const bootResp = await fetch("/api/bootstrap");
  const boot = await bootResp.json();

  state.catalog = boot.catalog || [];
  state.catalog.forEach((c) => {
    state.catalogById[c.id] = c;
  });

  const teachSel = $("select-teach-component");
  state.catalog.forEach((c) => {
    const opt = document.createElement("option");
    opt.value = c.id;
    opt.textContent = c.name_pl;
    teachSel.appendChild(opt);
  });

  renderCatalogGrid();
  renderComponentCard(state.catalogById["potentiometer_10k"] || state.catalog[0]);

  if (boot.initial_plan) {
    loadWiringPlan(boot.initial_plan);
  }

  if (boot.providers) {
    const st = boot.providers;
    $("active-backend-label").textContent = formatBackendName(st.active_backend);
    $("cfg-mode").value = st.configured_mode;
    $("cfg-ollama-url").value = st.ollama_url;
    $("cfg-ollama-model").value = st.ollama_model;
    $("ml-samples-info").textContent = `Własne próbki ML: ${st.custom_ml_samples}`;
  }

  if (boot.serial) {
    const sel = $("select-serial-port");
    sel.innerHTML = "";
    [...(boot.serial.ports || []), ...(boot.serial.simulators || [])].forEach((p) => {
      const opt = document.createElement("option");
      opt.value = p.device;
      opt.textContent = `${p.device} — ${p.description}`;
      sel.appendChild(opt);
    });
    renderTelemetrySnapshot(boot.serial.status);
  }

  const img = $("preview-image");
  state.detections = boot.initial_detections || [];
  img.addEventListener("load", () => drawDetectionsOverlay(), { once: true });
  populateSamplesUI(boot.samples || {});
  if (img.complete && img.naturalWidth > 0) {
    drawDetectionsOverlay();
  }
  await populateCameraDevices();

  // Event bindings
  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => switchTab(btn.dataset.tab));
  });

  $("select-mcu").addEventListener("change", (ev) => {
    state.mcu = ev.target.value;
    renderBreadboardSvg();
  });

  $("btn-voice-toggle").addEventListener("click", () => {
    state.voiceEnabled = !state.voiceEnabled;
    $("voice-label").textContent = state.voiceEnabled ? "Głos AI: WŁ." : "Głos AI: WYŁ.";
    $("voice-dot").classList.toggle("muted", !state.voiceEnabled);
    if (!state.voiceEnabled && "speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
  });

  $("btn-repeat-speech").addEventListener("click", () => speakPolish(state.lastSpokenText, true));
  $("btn-start-camera").addEventListener("click", toggleCamera);
  $("btn-identify-component").addEventListener("click", () => identifyHeldComponent());
  $("btn-analyze-board").addEventListener("click", () => analyzeWholeBreadboard());
  $("btn-teach-ml").addEventListener("click", teachCurrentFrame);
  $("chat-form").addEventListener("submit", submitCircuitGoal);

  // Photo upload
  $("btn-upload-photo").addEventListener("click", () => $("file-upload-input").click());
  $("file-upload-input").addEventListener("change", (ev) => {
    const file = ev.target.files && ev.target.files[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => {
      if (state.cameraActive) toggleCamera();
      state.currentSampleUrl = null;
      const preview = $("preview-image");
      preview.onload = () => drawDetectionsOverlay();
      preview.src = reader.result;
    };
    reader.readAsDataURL(file);
  });

  // Auto-scan toggle
  $("chk-autoscan").addEventListener("change", (ev) => {
    if (state.autoScanTimer) {
      clearInterval(state.autoScanTimer);
      state.autoScanTimer = null;
    }
    if (ev.target.checked) {
      state.autoScanTimer = setInterval(() => {
        if (!$("btn-analyze-board").disabled) analyzeWholeBreadboard();
      }, 3500);
    }
  });

  // Stepper controls
  $("btn-step-all").addEventListener("click", () => {
    state.activeWireStep = null;
    renderWireStepsList();
    renderBreadboardSvg();
  });
  $("btn-step-prev").addEventListener("click", () => {
    if (!state.currentPlan || !state.currentPlan.wires.length) return;
    const maxS = state.currentPlan.wires.length;
    state.activeWireStep = state.activeWireStep && state.activeWireStep > 1 ? state.activeWireStep - 1 : maxS;
    renderWireStepsList();
    renderBreadboardSvg();
    const w = state.currentPlan.wires[state.activeWireStep - 1];
    if (w) speakPolish(`Krok ${w.step}. ${w.instruction_pl}`);
  });
  $("btn-step-next").addEventListener("click", () => {
    if (!state.currentPlan || !state.currentPlan.wires.length) return;
    const maxS = state.currentPlan.wires.length;
    state.activeWireStep = state.activeWireStep && state.activeWireStep < maxS ? state.activeWireStep + 1 : 1;
    renderWireStepsList();
    renderBreadboardSvg();
    const w = state.currentPlan.wires[state.activeWireStep - 1];
    if (w) speakPolish(`Krok ${w.step}. ${w.instruction_pl}`);
  });

  $("btn-copy-code").addEventListener("click", async () => {
    const code = $("arduino-code-pre").textContent;
    await navigator.clipboard.writeText(code);
    $("btn-copy-code").textContent = "Skopiowano!";
    setTimeout(() => ($("btn-copy-code").textContent = "Kopiuj kod .ino"), 1500);
  });

  $("catalog-search-input").addEventListener("input", (ev) => renderCatalogGrid(ev.target.value));

  $("btn-serial-connect").addEventListener("click", async () => {
    if (state.serialConnected) {
      stopTelemetryStream();
      state.serialConnected = false;
      $("btn-serial-connect").textContent = "Połącz sondę";
      renderTelemetrySnapshot({ connected: false });
      try {
        await fetch("/api/serial/telemetry?disconnect=true");
      } catch (_) {}
      return;
    }
    const port = $("select-serial-port").value || "SIM_UNO";
    if (port.startsWith("SIM")) {
      state.serialConnected = true;
      $("btn-serial-connect").textContent = "Rozłącz sondę";
      const isEspSim = port.includes("ESP32");
      const vref = isEspSim ? 3.3 : 5.0;
      const t0 = Date.now();
      const tickSim = () => {
        const t = (Date.now() - t0) / 1000;
        const ch0 = ((0.5 + 0.45 * Math.sin(t * 1.3)) * vref).toFixed(2);
        const ch1 = ((0.35 + 0.16 * Math.cos(t * 0.6)) * vref).toFixed(2);
        const snap = isEspSim
          ? {
              connected: true,
              board: "esp32_devkit_v1",
              analog_volts: { G34: Number(ch0), G35: Number(ch1), G32: 0.02, G33: 0.01 },
              digital: { G4: Math.floor(t) % 2, G5: 1, G18: 0, G25: Number(ch0) > 1.65 ? 1 : 0 },
            }
          : {
              connected: true,
              board: "arduino_uno_r3",
              analog_volts: { A0: Number(ch0), A1: Number(ch1), A2: 0.25, A3: 0.0, A4: vref, A5: vref },
              digital: { D2: 1, D7: 0, D8: Math.floor(t) % 3 === 0 ? 1 : 0, D9: Number(ch0) > 2.5 ? 1 : 0 },
            };
        renderTelemetrySnapshot(snap);
      };
      tickSim();
      stopTelemetryStream();
      state.telemetryWs = setInterval(tickSim, 300);
      return;
    }

    const qs = new URLSearchParams({ connect_port: port });
    const r = await fetch(`/api/serial/telemetry?${qs.toString()}`);
    const snap = await r.json();
    if (r.ok) {
      state.serialConnected = true;
      $("btn-serial-connect").textContent = "Rozłącz sondę";
      renderTelemetrySnapshot(snap);
      startTelemetryStream();
    }
  });

  // Settings modal
  $("btn-open-settings").addEventListener("click", () => $("settings-modal").classList.remove("hidden"));
  $("btn-close-settings").addEventListener("click", () => $("settings-modal").classList.add("hidden"));
  $("btn-save-settings").addEventListener("click", saveProviderSettings);

  // Spacebar shortcut for quick Show-to-Camera component inspection
  window.addEventListener("keydown", (ev) => {
    if (ev.code === "Space" && !["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement.tagName)) {
      ev.preventDefault();
      identifyHeldComponent();
    }
  });

  window.addEventListener("resize", drawDetectionsOverlay);
  setupSpeechInput();
}

document.addEventListener("DOMContentLoaded", bootstrap);
