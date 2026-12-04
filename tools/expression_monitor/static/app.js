(function () {
  // One random id per browser tab, sent with every API call, so visitors of the public demo
  // get separate sessions. With a login, the server uses the user name instead.
  const SID = (() => {
    try {
      let v = sessionStorage.getItem("fer-sid");
      if (!v) { v = (crypto.randomUUID ? crypto.randomUUID() : String(Math.random()).slice(2) + Date.now()); sessionStorage.setItem("fer-sid", v); }
      return v;
    } catch (e) { return (crypto.randomUUID ? crypto.randomUUID() : String(Math.random()).slice(2) + Date.now()); }
  })();
  const fetch = (url, opts = {}) => window.fetch(url, { ...opts, headers: { ...(opts.headers || {}), "X-Session-Id": SID } });
  "use strict";

  const FRAME_INTERVAL_MS = 400;
  const RETRY_INTERVAL_MS = 2000;
  const IDLE_POLL_MS = 150;
  const CAPTURE_WIDTH = 640;
  const CHART_WINDOW_S = 60;
  const EXPRESSION_COLORS = {
    Neutral: "#8a877e", Happy: "#d39b22", Sad: "#3f6fb5", Surprise: "#8a5bb8",
    Angry: "#b8432f", Fear: "#4b8f72", Disgust: "#6f7d2b", Contempt: "#9c5d78",
  };
  const LINE_STYLES = [
    { color: "#1f5fbf", dash: [] },
    { color: "#c0561b", dash: [6, 4] },
    { color: "#2f2f2c", dash: [2, 3] },
  ];

  const $ = (id) => document.getElementById(id);
  const el = {
    status: $("status"), statusText: $("status-text"), video: $("video"), overlay: $("overlay"),
    preview: $("preview"), empty: $("empty"), hint: $("hint"), toggle: $("toggle"), alert: $("alert"),
    faceNone: $("face-none"), faceInfo: $("face-info"), faceName: $("face-name"),
    faceExpression: $("face-expression"), faceConfidence: $("face-confidence"),
    faceDuration: $("face-duration"), faceState: $("face-state"), readings: $("readings"),
    faceSelect: $("face-select"), expressionSelect: $("expression-select"), pause: $("pause"),
    clear: $("clear"), chart: $("chart"), chartWrap: $("chart-wrap"), chartEmpty: $("chart-empty"),
    tooltip: $("tooltip"), legend: $("legend"), techConfigs: $("tech-configs"),
    techExp012: $("tech-exp012"), techLive: $("tech-live"),
    faceList: $("face-list"), faceListEmpty: $("face-list-empty"), toast: $("toast"),
    srcWebcam: $("src-webcam"), srcVideo: $("src-video"), webcamBar: $("webcam-bar"), videoBar: $("video-bar"),
    drop: $("drop"), file: $("file"), play: $("play"), seek: $("seek"), time: $("time"),
    filename: $("filename"), closeVideo: $("close-video"),
    scopeSession: $("scope-session"), scopeFace: $("scope-face"), summaryModel: $("summary-model"),
    summaryStats: $("summary-stats"), summaryDist: $("summary-dist"), summaryEmpty: $("summary-empty"),
    summaryTimeline: $("summary-timeline"), summaryStrip: $("summary-strip"),
    stripStart: $("strip-start"), stripEnd: $("strip-end"),
  };

  const state = {
    configs: [],          // available configurations only, in display order
    allConfigs: [],
    tracking: null,
    stream: null,
    running: false,
    timer: null,
    tracks: [],
    lost: [],             // faces held for recovery during this session
    reid: {},
    source: "webcam",
    epoch: null,          // server session; frames from an older one are ignored
    videoUrl: null,
    lastSentT: null,      // video time of the last frame sent, so no frame is sent twice
    summary: null,        // server's per-second expression summary for this session
    summaryScope: "session",
    lastResult: {},       // track id -> last results object (kept while a face is briefly missed)
    numbers: {},          // track id -> face number
    selected: null,
    selectedGone: false,
    userChose: false,     // true once the user picks a face; until then the first face is followed
    points: [],           // history of the selected face, raw scores from the server
    paused: false,
    serverTime: null,
    latency: null,
    hover: null,
  };

  // ---------- helpers ----------

  function setStatus(text, kind) {
    el.statusText.textContent = text;
    el.status.className = "status" + (kind ? " " + kind : "");
  }

  function showAlert(title, body) {
    el.alert.innerHTML = "";
    const strong = document.createElement("strong");
    strong.textContent = title;
    el.alert.append(strong, document.createTextNode(body));
    el.alert.hidden = false;
  }

  function hideAlert() { el.alert.hidden = true; }

  function strength(p) {
    if (p >= 0.6) return "strong lean";
    if (p >= 0.35) return "moderate lean";
    return "weak lean";
  }

  function top(scores) {
    let best = null;
    for (const [name, p] of Object.entries(scores)) if (!best || p > best[1]) best = [name, p];
    return best;
  }

  function pct(p) { return Math.round(p * 100) + "%"; }

  function faceLabel(n) { return "Face " + String(n ?? "").padStart(2, "0"); }

  let toastTimer = null;
  function toast(text) {
    el.toast.textContent = text;
    el.toast.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { el.toast.hidden = true; }, 3000);
  }

  function statusText(f) {
    if (f.status === "lost") return "Temporarily lost · seen " + duration(f.last_seen_seconds_ago) + " ago";
    if (f.status === "recovered") return "Recovered";
    return "Visible";
  }

  function duration(s) {
    s = Math.max(0, Math.round(s));
    if (s < 60) return s + " s";
    return Math.floor(s / 60) + " min " + (s % 60) + " s";
  }

  // The first available configuration with a result is the one shown on the picture.
  function primaryReading(results) {
    if (!results) return null;
    for (const c of state.configs) {
      const r = results[c.id];
      if (r && r.scores) { const [label, p] = top(r.scores); return { label, p }; }
    }
    return null;
  }

  function cameraErrorMessage(err) {
    switch (err && err.name) {
      case "NotAllowedError":
      case "SecurityError":
        return ["Camera access was blocked.", " Allow camera access for this page (usually the camera icon in the address bar), then press Start camera again."];
      case "NotFoundError":
      case "OverconstrainedError":
        return ["No camera was found.", " Connect a camera or check that your computer's camera is enabled, then try again."];
      case "NotReadableError":
      case "AbortError":
        return ["The camera is busy.", " Another app may be using it. Close video-call or camera apps and try again."];
      default:
        return ["The camera could not start.", " " + ((err && err.message) || "Unknown error.")];
    }
  }

  // ---------- setup ----------

  async function loadStatus() {
    try {
      const resp = await fetch("/api/status");
      const data = await resp.json();
      state.allConfigs = data.configurations;
      state.configs = data.configurations.filter((c) => c.available);
      state.tracking = data.tracking;
      for (const name of data.expressions) {
        const opt = document.createElement("option");
        opt.value = opt.textContent = name;
        el.expressionSelect.append(opt);
      }
      el.expressionSelect.value = "Happy";
      for (const c of state.configs) el.summaryModel.append(new Option(c.label, c.id));
      el.techExp012.textContent = data.exp012_note;
      state.reid = data.reid;
      state.epoch = data.epoch;
      renderTech();
      renderLegend();
      if (!data.detector_ready) {
        showAlert("Face detection could not be loaded.", " " + (data.load_errors.detector || "") + " Restart the app after fixing this.");
        el.toggle.disabled = true;
      } else if (!state.configs.length) {
        showAlert("No expression model could be loaded.", " Faces can be tracked, but no expressions will be shown.");
      }
    } catch (e) {
      showAlert("The analysis service is not running.", " Start it with: uv run python tools/expression_monitor/server.py — then reload this page.");
      el.toggle.disabled = true;
    }
  }

  function renderTech() {
    el.techConfigs.innerHTML = "";
    for (const c of state.allConfigs) {
      const tr = document.createElement("tr");
      const status = c.available ? "Active" : "Not available — " + c.unavailable_reason;
      for (const text of [c.label, c.model, c.preprocessing, c.evidence, status]) {
        const td = document.createElement("td");
        td.textContent = text;
        tr.append(td);
      }
      el.techConfigs.append(tr);
    }
    el.techLive.innerHTML = "";
    const t = state.tracking || {};
    const rows = [
      ["Analysis time per frame", state.latency == null ? "—" : Math.round(state.latency) + " ms"],
      ["Faces being tracked", String(state.tracks.length)],
      ["Track kept after face is lost", t.max_missed_frames == null ? "—" : t.max_missed_frames + " frames"],
      ["Frames before a face gets a number", t.min_hits == null ? "—" : String(t.min_hits)],
      ["Faces analyzed per frame (largest first)", t.max_faces_analyzed == null ? "—" : String(t.max_faces_analyzed)],
      ["Returning-face matching", "ArcFace embedding, cosine similarity"],
      ["Re-identification", state.reid.enabled === false ? "disabled on this server" : "on"],
      ["Match threshold / margin", state.reid.threshold + " / " + state.reid.margin + " (from calibrate_reid.py)"],
      ["Recovery window", state.reid.window_seconds + (state.source === "video" ? " s of video time" : " s")],
      ["Faces held in memory", String(state.reid.faces_held ?? 0)],
      ["Last candidate match", state.reid.last_match ? "similarity " + state.reid.last_match.similarity + ", runner-up " + state.reid.last_match.runner_up + (state.reid.last_match.restored ? ", restored" : ", rejected as ambiguous") : "—"],
    ];
    for (const [k, v] of rows) {
      const dt = document.createElement("dt"); dt.textContent = k;
      const dd = document.createElement("dd"); dd.textContent = v;
      el.techLive.append(dt, dd);
    }
  }

  function renderLegend() {
    el.legend.innerHTML = "";
    const expr = el.expressionSelect.value;
    const latest = state.points.length ? state.points[state.points.length - 1].scores : {};
    state.configs.forEach((c, i) => {
      const li = document.createElement("li");
      const sw = document.createElement("span");
      sw.className = "swatch";
      sw.style.borderTopColor = LINE_STYLES[i % LINE_STYLES.length].color;
      sw.style.borderTopStyle = i === 0 ? "solid" : i === 1 ? "dashed" : "dotted";
      li.append(sw, document.createTextNode(c.label));
      if (latest[c.id] && !(expr in latest[c.id])) {
        li.className = "off";
        li.append(document.createTextNode(" (does not score " + expr + ")"));
      }
      el.legend.append(li);
    });
  }

  // ---------- sessions (webcam or video file) ----------

  function fmtTime(s) {
    s = Math.max(0, Math.floor(s));
    return Math.floor(s / 60) + ":" + String(s % 60).padStart(2, "0");
  }

  function resetClientState() {
    Object.assign(state, {
      tracks: [], lost: [], lastResult: {}, numbers: {}, selected: null, selectedGone: false,
      userChose: false, points: [], hover: null, serverTime: null, lastSentT: null, summary: null,
    });
    el.tooltip.hidden = true;
    el.hint.hidden = true;
    drawOverlay();
    renderAll();
  }

  // Ends the server session (face numbers, history, reference pictures and face data) and starts a new one.
  async function newSession() {
    state.epoch = null;
    resetClientState();
    try {
      const resp = await fetch("/api/reset", { method: "POST" });
      state.epoch = (await resp.json()).epoch;
    } catch (e) { /* the frame loop reports the lost connection */ }
  }

  async function stopSession() {
    state.running = false;
    clearTimeout(state.timer);
    if (state.stream) state.stream.getTracks().forEach((t) => t.stop());
    state.stream = null;
    el.video.pause();
    el.video.srcObject = null;
    if (state.videoUrl) {
      el.video.removeAttribute("src");
      el.video.load();
      URL.revokeObjectURL(state.videoUrl);
      state.videoUrl = null;
    }
    el.toggle.textContent = "Start camera";
    el.toggle.classList.remove("stop");
    el.pause.disabled = el.clear.disabled = true;
    state.paused = false;
    el.pause.textContent = "Pause";
    el.play.disabled = el.seek.disabled = true;
    el.play.textContent = "Play";
    el.seek.value = 0;
    el.time.textContent = "0:00 / 0:00";
    el.filename.textContent = "";
    el.closeVideo.hidden = true;
    el.empty.hidden = state.source !== "webcam";
    el.drop.hidden = state.source !== "video";
    setStatus("Not running");
    await newSession();
  }

  function beginRunning(statusText) {
    el.pause.disabled = el.clear.disabled = false;
    state.running = true;
    setStatus(statusText, "warn");
    clearTimeout(state.timer);
    tick();
  }

  async function startCamera() {
    hideAlert();
    setStatus("Starting camera…", "warn");
    el.toggle.disabled = true;
    try {
      state.stream = await navigator.mediaDevices.getUserMedia({ video: { width: { ideal: 1280 }, height: { ideal: 720 } }, audio: false });
    } catch (err) {
      const [title, body] = cameraErrorMessage(err);
      showAlert(title, body);
      setStatus("Not running");
      el.toggle.disabled = false;
      return;
    }
    for (const track of state.stream.getVideoTracks()) {
      track.addEventListener("ended", () => {
        if (state.source !== "webcam" || !state.running) return;
        stopSession();
        showAlert("The camera was disconnected.", " Reconnect it, then press Start camera.");
      });
    }
    await newSession();
    el.video.muted = true;
    el.video.srcObject = state.stream;
    await el.video.play();
    el.preview.style.aspectRatio = el.video.videoWidth + " / " + el.video.videoHeight;
    el.empty.hidden = true;
    el.toggle.textContent = "Stop camera";
    el.toggle.classList.add("stop");
    el.toggle.disabled = false;
    beginRunning("Looking for faces…");
  }

  function isVideoFile(file) {
    return file.type.startsWith("video/") || /\.(mp4|m4v|webm|mov)$/i.test(file.name);
  }

  async function loadVideo(file) {
    hideAlert();
    if (!file) return;
    if (!isVideoFile(file)) {
      showAlert("That file is not a video.", " Choose an MP4 or WebM video file.");
      return;
    }
    await stopSession();
    state.videoUrl = URL.createObjectURL(file);
    el.filename.textContent = file.name;
    el.video.muted = false;
    el.video.src = state.videoUrl;
    setStatus("Opening video…", "warn");
  }

  async function switchSource(source) {
    if (state.source === source) return;
    state.source = source;
    el.srcWebcam.setAttribute("aria-pressed", String(source === "webcam"));
    el.srcVideo.setAttribute("aria-pressed", String(source === "video"));
    el.preview.classList.toggle("mirror", source === "webcam");
    el.webcamBar.hidden = source !== "webcam";
    el.videoBar.hidden = source !== "video";
    hideAlert();
    await stopSession();
  }

  function captureBlob() {
    const v = el.video;
    const scale = Math.min(1, CAPTURE_WIDTH / v.videoWidth);
    const c = document.createElement("canvas");
    c.width = Math.round(v.videoWidth * scale);
    c.height = Math.round(v.videoHeight * scale);
    c.getContext("2d").drawImage(v, 0, 0, c.width, c.height);
    return new Promise((resolve) => c.toBlob(resolve, "image/jpeg", 0.85));
  }

  // One frame in flight at a time; the next is sent only after the answer arrives.
  // Video files are sampled at their current position and stamped with video time;
  // a paused, seeking or unchanged video sends nothing.
  async function tick() {
    if (!state.running) return;
    const v = el.video;
    const isVideo = state.source === "video";
    const t = isVideo ? v.currentTime : null;
    if (state.epoch == null || v.readyState < 2 ||
        (isVideo && (v.paused || v.seeking || (state.lastSentT != null && t <= state.lastSentT)))) {
      state.timer = setTimeout(tick, IDLE_POLL_MS);
      return;
    }
    const epoch = state.epoch;
    const began = performance.now();
    let delay = FRAME_INTERVAL_MS;
    try {
      const params = new URLSearchParams({ epoch: String(epoch) });
      if (state.selected != null) params.set("track", String(state.selected));
      if (isVideo) { params.set("t", t.toFixed(3)); state.lastSentT = t; }
      const blob = await captureBlob();
      const resp = await fetch("/api/frame?" + params, { method: "POST", body: blob, headers: { "Content-Type": "image/jpeg" } });
      const data = await resp.json();
      if (resp.status !== 409) {  // 409: frame from before a seek or source change; drop it
        if (!resp.ok) throw new Error(data.error || "HTTP " + resp.status);
        if (state.running && data.epoch === state.epoch) applyResult(data);
      }
      hideAlert();
      delay = isVideo ? 0 : Math.max(0, FRAME_INTERVAL_MS - (performance.now() - began));
    } catch (err) {
      if (state.running) {
        setStatus("Analysis interrupted", "error");
        const offline = err instanceof TypeError;
        showAlert(offline ? "Lost connection to the analysis service." : "A frame could not be analyzed.",
          offline ? " Check that the server is still running. Retrying…" : " " + err.message + " Retrying…");
      }
      delay = RETRY_INTERVAL_MS;
    }
    if (state.running) state.timer = setTimeout(tick, delay);
  }

  // ---------- results ----------

  function applyResult(data) {
    state.serverTime = data.time;
    state.latency = data.latency_ms;
    state.tracks = data.tracks;
    state.lost = data.lost || [];
    if (data.reid) state.reid = data.reid;
    if (data.summary) state.summary = data.summary;
    const alive = new Set(data.tracks.map((t) => t.id));
    const held = new Set(state.lost.map((f) => f.id));
    for (const f of state.lost) state.numbers[f.id] = f.number;
    for (const n of data.recovered || []) toast(faceLabel(n) + " recognized again");
    for (const t of data.tracks) {
      state.numbers[t.id] = t.number;
      if (t.results) state.lastResult[t.id] = t.results;
    }
    for (const id of Object.keys(state.lastResult)) if (!alive.has(Number(id)) && !held.has(Number(id))) delete state.lastResult[id];

    const gone = state.selected != null && !alive.has(state.selected) && !held.has(state.selected);
    if ((state.selected == null || (gone && !state.userChose)) && data.tracks.length) select(data.tracks[0].id, false);
    state.selectedGone = state.selected != null && !alive.has(state.selected) && !held.has(state.selected);

    if (!state.paused && data.history && data.history.track === state.selected) state.points = data.history.points;

    const visible = data.tracks.filter((t) => t.visible).length;
    const mode = state.source === "video" ? "Playing" : "Live";
    if (!data.tracks.length) {
      setStatus(mode + " — no face in view", "live");
      el.hint.textContent = state.source === "video" ? "No face found in this part of the video."
        : "No face found. Face the camera, move closer, or add light in front of you.";
      el.hint.hidden = false;
    } else {
      setStatus(mode + " — " + visible + (visible === 1 ? " face" : " faces"), "live");
      el.hint.hidden = !data.faces_not_analyzed;
      el.hint.textContent = data.faces_not_analyzed ? data.faces_not_analyzed + " more face(s) are tracked but not analyzed, to keep things responsive." : "";
    }
    drawOverlay();
    renderAll();
  }

  async function select(id, fetchHistory = true) {
    if (state.selected === id) return;
    state.selected = id;
    state.selectedGone = false;
    state.points = [];
    state.hover = null;
    renderAll();
    if (!fetchHistory) return;
    try {
      const [hist, summary] = await Promise.all([
        fetch("/api/history?track=" + id).then((r) => r.json()),
        fetch("/api/summary?track=" + id).then((r) => r.json()),
      ]);
      if (hist.track === state.selected) { state.points = hist.points; state.summary = summary; renderAll(); }
    } catch (e) { /* next frame brings the history */ }
  }

  // ---------- rendering ----------

  function renderAll() {
    renderFacePanel();
    renderFaceList();
    renderFaceSelect();
    renderLegend();
    renderTech();
    renderSummary();
    drawChart();
  }

  function renderSummary() {
    const s = state.summary;
    const model = el.summaryModel.value;
    const byFace = state.summaryScope === "face";
    const data = !s ? null : byFace ? s.face.track === state.selected && s.face.configs[model] : s.overall[model];
    el.summaryStats.innerHTML = "";
    el.summaryDist.innerHTML = "";
    el.summaryTimeline.hidden = true;

    const stat = (label, value) => {
      const div = document.createElement("div");
      const dt = document.createElement("dt"); dt.textContent = label;
      const dd = document.createElement("dd"); dd.textContent = value;
      div.append(dt, dd);
      el.summaryStats.append(div);
    };
    if (byFace) {
      stat("Face", state.selected == null ? "—" : faceLabel(state.numbers[state.selected]));
      stat("Seconds with a reading", data ? String(data.samples) : "0");
    } else {
      stat("Faces tracked", s ? String(s.face_ids) : "0");
      stat("Session length", s ? duration(s.session_seconds) : "—");
    }
    const counts = data ? Object.entries(data.counts).sort((a, b) => b[1] - a[1]) : [];
    const total = data ? data.samples : 0;
    stat("Most frequently predicted expression", counts.length ? counts[0][0] + " (" + pct(counts[0][1] / total) + ")" : "—");
    if (byFace && data) stat("Expression changes", String(data.changes));

    el.summaryEmpty.hidden = counts.length > 0;
    el.summaryEmpty.textContent = byFace && state.selected == null ? "Select a face to see its summary."
      : "The summary fills in once faces are analyzed.";
    for (const [label, n] of counts) {
      const li = document.createElement("li");
      const name = document.createElement("span"); name.textContent = label;
      const bar = document.createElement("span"); bar.className = "bar";
      const fill = document.createElement("span"); fill.style.width = (100 * n / total).toFixed(1) + "%";
      bar.append(fill);
      const num = document.createElement("span"); num.className = "n"; num.textContent = pct(n / total) + " · " + n + " s";
      li.append(name, bar, num);
      el.summaryDist.append(li);
    }

    if (byFace && data && data.segments.length) {
      const segs = data.segments;
      const t0 = segs[0][0], t1 = segs[segs.length - 1][1];
      el.summaryStrip.innerHTML = "";
      let cursor = t0;
      for (const [a, b, label] of segs) {
        if (a > cursor) {  // a gap with no reading stays empty
          const gap = document.createElement("span");
          gap.style.flex = String(a - cursor);
          el.summaryStrip.append(gap);
        }
        const seg = document.createElement("span");
        seg.style.flex = String(b - a);
        seg.style.background = EXPRESSION_COLORS[label] || "#8a877e";
        seg.title = label + " · " + (state.source === "video" ? fmtTime(a) + "–" + fmtTime(b) : Math.round(b - a) + " s");
        el.summaryStrip.append(seg);
        cursor = b;
      }
      el.stripStart.textContent = state.source === "video" ? fmtTime(t0) : "start";
      el.stripEnd.textContent = state.source === "video" ? fmtTime(t1) : "latest";
      el.summaryTimeline.hidden = false;
    }
  }

  function renderFacePanel() {
    const id = state.selected;
    if (id == null) { el.faceNone.hidden = false; el.faceInfo.hidden = true; return; }
    el.faceNone.hidden = true;
    el.faceInfo.hidden = false;
    const track = state.tracks.find((t) => t.id === id) || state.lost.find((f) => f.id === id);
    const results = state.lastResult[id];
    el.faceName.textContent = faceLabel(state.numbers[id]);
    const reading = primaryReading(results);
    el.faceExpression.textContent = reading ? reading.label : state.configs.length ? "Reading…" : "—";
    el.faceConfidence.textContent = reading ? pct(reading.p) + " confidence · " + strength(reading.p) : "";
    el.faceDuration.textContent = track ? duration(track.tracked_seconds) : "—";
    el.faceState.textContent = state.selectedGone ? "Left the camera view" : track ? statusText(track) : "—";

    el.readings.innerHTML = "";
    for (const c of state.configs) {
      const li = document.createElement("li");
      const name = document.createElement("span"); name.textContent = c.label;
      const value = document.createElement("span"); value.className = "value";
      const r = results && results[c.id];
      if (r && r.scores) { const [label, p] = top(r.scores); value.textContent = label + " " + pct(p); }
      else if (r && r.error) value.textContent = "Could not read";
      else value.textContent = "—";
      li.append(name, value);
      el.readings.append(li);
    }
  }

  function renderFaceList() {
    const byNumber = (a, b) => a.number - b.number;
    const inView = state.tracks.filter((t) => t.status !== "lost").sort(byNumber);
    const away = [...state.tracks.filter((t) => t.status === "lost"), ...state.lost].sort(byNumber);
    el.faceListEmpty.hidden = inView.length + away.length > 0;
    const scroll = el.faceList.scrollTop;
    el.faceList.innerHTML = "";
    const groups = [["In view", inView], ["Temporarily lost", away]];
    for (const [title, faces] of groups) {
      if (!faces.length) continue;
      const head = document.createElement("li");
      head.className = "group";
      head.textContent = title;
      el.faceList.append(head);
      for (const f of faces) {
        const li = document.createElement("li");
        const btn = document.createElement("button");
        btn.type = "button";
        btn.setAttribute("aria-pressed", String(f.id === state.selected));
        let img;
        if (f.thumbnail) { img = document.createElement("img"); img.src = f.thumbnail; img.alt = ""; }
        else { img = document.createElement("span"); img.className = "noimg"; }
        const text = document.createElement("span");
        const who = document.createElement("span"); who.className = "who"; who.textContent = faceLabel(f.number);
        const st = document.createElement("span"); st.className = "state " + f.status; st.textContent = statusText(f);
        text.append(who, st);
        btn.append(img, text);
        btn.addEventListener("click", () => { state.userChose = true; select(f.id); drawOverlay(); });
        li.append(btn);
        el.faceList.append(li);
      }
    }
    el.faceList.scrollTop = scroll;
  }

  function renderFaceSelect() {
    const ids = [...state.tracks, ...state.lost].map((t) => t.id);
    if (state.selected != null && !ids.includes(state.selected)) ids.push(state.selected);
    const key = ids.join(",") + "|" + state.selected + "|" + state.selectedGone;
    if (el.faceSelect.dataset.key === key) return;
    el.faceSelect.dataset.key = key;
    el.faceSelect.innerHTML = "";
    if (!ids.length) {
      el.faceSelect.append(new Option("—", ""));
      el.faceSelect.disabled = true;
      return;
    }
    for (const id of ids) {
      const gone = id === state.selected && state.selectedGone;
      el.faceSelect.append(new Option(faceLabel(state.numbers[id]) + (gone ? " (left view)" : ""), String(id)));
    }
    el.faceSelect.value = String(state.selected);
    el.faceSelect.disabled = false;
  }

  function sizeCanvas(canvas) {
    const r = canvas.getBoundingClientRect();
    const dpr = window.devicePixelRatio || 1;
    if (canvas.width !== Math.round(r.width * dpr) || canvas.height !== Math.round(r.height * dpr)) {
      canvas.width = Math.round(r.width * dpr);
      canvas.height = Math.round(r.height * dpr);
    }
    const ctx = canvas.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    return { ctx, w: r.width, h: r.height };
  }

  // Boxes come in un-mirrored frame coordinates; the webcam preview is mirrored, so flip x there.
  function screenBox(box, w, h) {
    const x = state.source === "webcam" ? (1 - box[2]) * w : box[0] * w;
    return { x, y: box[1] * h, w: (box[2] - box[0]) * w, h: (box[3] - box[1]) * h };
  }

  function drawOverlay() {
    const { ctx, w, h } = sizeCanvas(el.overlay);
    ctx.clearRect(0, 0, w, h);
    if (!state.running) return;
    ctx.font = "600 13px -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Arial, sans-serif";
    for (const t of state.tracks) {
      const b = screenBox(t.box, w, h);
      const isSel = t.id === state.selected;
      const color = isSel ? "#3d86f0" : "#ffffff";
      ctx.setLineDash(t.visible ? [] : [6, 5]);
      ctx.lineWidth = isSel ? 3 : 2;
      ctx.strokeStyle = color;
      ctx.strokeRect(b.x, b.y, b.w, b.h);
      ctx.setLineDash([]);

      const reading = primaryReading(state.lastResult[t.id]);
      const text = faceLabel(t.number) + (reading ? " · " + reading.label + " " + pct(reading.p) : "");
      const tw = ctx.measureText(text).width + 12;
      const ty = b.y > 24 ? b.y - 24 : b.y + b.h + 2;
      const tx = Math.max(0, Math.min(b.x - (isSel ? 1.5 : 1), w - tw));
      ctx.fillStyle = isSel ? "#1f5fbf" : "rgba(20,20,18,0.85)";
      ctx.fillRect(tx, ty, tw, 22);
      ctx.fillStyle = "#ffffff";
      ctx.fillText(text, tx + 6, ty + 15);
      if (showLandmarks() && t.landmarks) {
        ctx.fillStyle = isSel ? "#7fd1ff" : "#5df2a6";
        const r = Math.max(1.2, Math.min(3, b.w / 90));
        for (const [px, py] of t.landmarks) {
          const x = state.source === "webcam" ? (1 - px) * w : px * w;
          ctx.beginPath(); ctx.arc(x, py * h, r, 0, 2 * Math.PI); ctx.fill();
        }
      }
    }
  }

  function showLandmarks() {
    const box = document.getElementById(state.source === "video" ? "show-landmarks-video" : "show-landmarks");
    return !box || box.checked;
  }
  for (const id of ["show-landmarks", "show-landmarks-video"]) {
    const box = document.getElementById(id);
    if (box) box.addEventListener("change", () => drawOverlay());
  }

  function chartGeometry(w, h) {
    return { left: 44, right: w - 16, top: 14, bottom: h - 28 };
  }

  function drawChart() {
    const { ctx, w, h } = sizeCanvas(el.chart);
    ctx.clearRect(0, 0, w, h);
    const g = chartGeometry(w, h);
    const expr = el.expressionSelect.value;
    const now = state.paused && state.points.length ? state.points[state.points.length - 1].t : state.serverTime;
    el.chartEmpty.hidden = state.points.length > 0;
    el.chartEmpty.textContent = state.selected == null ? "The graph fills in once a face is selected." : "Waiting for readings of this face…";

    ctx.font = "12px -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Arial, sans-serif";
    ctx.textBaseline = "middle";
    for (const v of [0, 25, 50, 75, 100]) {
      const y = g.bottom - (v / 100) * (g.bottom - g.top);
      ctx.strokeStyle = "#ebe9e3";
      ctx.lineWidth = 1;
      ctx.beginPath(); ctx.moveTo(g.left, y); ctx.lineTo(g.right, y); ctx.stroke();
      ctx.fillStyle = "#5d5c57";
      ctx.textAlign = "right";
      ctx.fillText(v + "%", g.left - 8, y);
    }
    ctx.textAlign = "center";
    for (const s of [60, 45, 30, 15, 0]) {
      const x = g.right - (s / CHART_WINDOW_S) * (g.right - g.left);
      const label = state.source === "video"
        ? (now != null && now - s >= 0 ? fmtTime(now - s) : "")
        : s === 0 ? "now" : s + " s ago";
      ctx.fillText(label, x, h - 12);
    }
    if (!state.points.length || now == null) return;

    const xOf = (t) => g.right - ((now - t) / CHART_WINDOW_S) * (g.right - g.left);
    const yOf = (p) => g.bottom - p * (g.bottom - g.top);
    ctx.save();
    ctx.beginPath(); ctx.rect(g.left, g.top - 4, g.right - g.left, g.bottom - g.top + 8); ctx.clip();
    state.configs.forEach((c, i) => {
      const style = LINE_STYLES[i % LINE_STYLES.length];
      ctx.strokeStyle = style.color;
      ctx.setLineDash(style.dash);
      ctx.lineWidth = 2;
      ctx.beginPath();
      let drawing = false;
      for (const pt of state.points) {
        const s = pt.scores[c.id];
        if (!s || !(expr in s)) { drawing = false; continue; }
        const x = xOf(pt.t), y = yOf(s[expr]);
        if (drawing) ctx.lineTo(x, y); else ctx.moveTo(x, y);
        drawing = true;
      }
      ctx.stroke();
    });
    ctx.setLineDash([]);

    if (state.hover) {
      const pt = state.hover;
      const x = xOf(pt.t);
      ctx.strokeStyle = "#a9a69d";
      ctx.lineWidth = 1;
      ctx.beginPath(); ctx.moveTo(x, g.top); ctx.lineTo(x, g.bottom); ctx.stroke();
      state.configs.forEach((c, i) => {
        const s = pt.scores[c.id];
        if (!s || !(expr in s)) return;
        ctx.fillStyle = LINE_STYLES[i % LINE_STYLES.length].color;
        ctx.beginPath(); ctx.arc(x, yOf(s[expr]), 4, 0, Math.PI * 2); ctx.fill();
      });
    }
    ctx.restore();
  }

  function onChartHover(ev) {
    if (!state.points.length) return;
    const r = el.chart.getBoundingClientRect();
    const g = chartGeometry(r.width, r.height);
    const mx = ev.clientX - r.left;
    const now = state.paused ? state.points[state.points.length - 1].t : state.serverTime;
    const t = now - ((g.right - mx) / (g.right - g.left)) * CHART_WINDOW_S;
    let best = null;
    for (const pt of state.points) if (!best || Math.abs(pt.t - t) < Math.abs(best.t - t)) best = pt;
    if (!best || now - best.t > CHART_WINDOW_S || mx < g.left || mx > g.right) return hideHover();
    state.hover = best;
    const expr = el.expressionSelect.value;
    el.tooltip.innerHTML = "";
    const head = document.createElement("div");
    head.className = "t";
    head.textContent = (state.source === "video" ? "At " + fmtTime(best.t) + " in the video"
      : new Date(best.t * 1000).toLocaleTimeString() + " · " + Math.round(now - best.t) + " s ago") + " · " + expr;
    el.tooltip.append(head);
    for (const c of state.configs) {
      const s = best.scores[c.id];
      const row = document.createElement("div");
      row.className = "row";
      const a = document.createElement("span"); a.textContent = c.label;
      const b = document.createElement("span"); b.textContent = s && expr in s ? pct(s[expr]) : s ? "not scored" : "no reading";
      row.append(a, b);
      el.tooltip.append(row);
    }
    el.tooltip.hidden = false;
    const tipW = el.tooltip.offsetWidth;
    el.tooltip.style.left = Math.min(Math.max(8, mx + 12), r.width - tipW - 8) + "px";
    el.tooltip.style.top = "8px";
    drawChart();
  }

  function hideHover() {
    state.hover = null;
    el.tooltip.hidden = true;
    drawChart();
  }

  // ---------- events ----------

  el.toggle.addEventListener("click", () => (state.running ? stopSession() : startCamera()));

  el.srcWebcam.addEventListener("click", () => switchSource("webcam"));
  el.srcVideo.addEventListener("click", () => switchSource("video"));
  el.file.addEventListener("change", () => { loadVideo(el.file.files[0]); el.file.value = ""; });
  el.preview.addEventListener("dragover", (ev) => { if (state.source === "video") { ev.preventDefault(); el.preview.classList.add("dragging"); } });
  el.preview.addEventListener("dragleave", () => el.preview.classList.remove("dragging"));
  el.preview.addEventListener("drop", (ev) => {
    if (state.source !== "video") return;
    ev.preventDefault();
    el.preview.classList.remove("dragging");
    loadVideo(ev.dataTransfer.files[0]);
  });
  el.closeVideo.addEventListener("click", () => stopSession());
  el.play.addEventListener("click", () => {
    if (!el.video.paused) { el.video.pause(); return; }
    // Some browsers refuse to play sound without a recent click; fall back to muted playback.
    el.video.play().catch(() => {
      el.video.muted = true;
      el.video.play().catch((err) => showAlert("The video could not start.", " " + (err.message || "Playback was blocked by the browser.")));
    });
  });
  el.seek.addEventListener("input", () => { el.video.currentTime = Number(el.seek.value); });

  el.video.addEventListener("loadedmetadata", () => {
    if (state.source !== "video" || !state.videoUrl) return;
    el.preview.style.aspectRatio = el.video.videoWidth + " / " + el.video.videoHeight;
    el.drop.hidden = true;
    el.seek.max = el.video.duration;
    el.seek.disabled = el.play.disabled = false;
    el.closeVideo.hidden = false;
    el.time.textContent = "0:00 / " + fmtTime(el.video.duration);
    beginRunning("Ready — press Play");
  });
  el.video.addEventListener("error", () => {
    if (state.source !== "video" || !state.videoUrl) return;
    const name = el.filename.textContent;
    stopSession();
    showAlert("This video can't be played.", " Your browser could not read " + name + ". Try an MP4 (H.264) or WebM file.");
  });
  el.video.addEventListener("play", () => { if (state.source === "video") el.play.textContent = "Pause"; });
  el.video.addEventListener("pause", () => {
    if (state.source !== "video" || !state.videoUrl) return;
    el.play.textContent = "Play";
    if (!el.video.ended) setStatus("Paused", "warn");
  });
  el.video.addEventListener("ended", () => {
    if (state.source === "video") { el.play.textContent = "Play again"; setStatus("Video finished"); }
  });
  el.video.addEventListener("timeupdate", () => {
    if (state.source !== "video" || !state.videoUrl) return;
    el.seek.value = el.video.currentTime;
    el.time.textContent = fmtTime(el.video.currentTime) + " / " + fmtTime(el.video.duration);
  });
  // A jump to another part of the video starts a new session: faces there are not linked to faces here.
  el.video.addEventListener("seeking", () => { if (state.source === "video" && state.running) newSession(); });

  el.overlay.addEventListener("click", (ev) => {
    const r = el.overlay.getBoundingClientRect();
    const x = ev.clientX - r.left, y = ev.clientY - r.top;
    const hit = state.tracks.find((t) => {
      const b = screenBox(t.box, r.width, r.height);
      return x >= b.x && x <= b.x + b.w && y >= b.y && y <= b.y + b.h;
    });
    if (hit) { state.userChose = true; select(hit.id); drawOverlay(); }
  });

  el.faceSelect.addEventListener("change", () => { if (el.faceSelect.value) { state.userChose = true; select(Number(el.faceSelect.value)); drawOverlay(); } });
  el.expressionSelect.addEventListener("change", () => { state.hover = null; el.tooltip.hidden = true; renderLegend(); drawChart(); });

  el.pause.addEventListener("click", () => {
    state.paused = !state.paused;
    el.pause.textContent = state.paused ? "Resume" : "Pause";
  });

  el.clear.addEventListener("click", async () => {
    if (state.selected == null) return;
    state.points = [];
    hideHover();
    try { await fetch("/api/history/clear?track=" + state.selected, { method: "POST" }); } catch (e) { /* shown on next frame */ }
  });

  for (const [btn, scope] of [[el.scopeSession, "session"], [el.scopeFace, "face"]]) {
    btn.addEventListener("click", () => {
      state.summaryScope = scope;
      el.scopeSession.setAttribute("aria-pressed", String(scope === "session"));
      el.scopeFace.setAttribute("aria-pressed", String(scope === "face"));
      renderSummary();
    });
  }
  el.summaryModel.addEventListener("change", renderSummary);

  el.chart.addEventListener("mousemove", onChartHover);
  el.chart.addEventListener("mouseleave", hideHover);
  window.addEventListener("resize", () => { drawOverlay(); drawChart(); });

  loadStatus().then(renderAll);
})();
