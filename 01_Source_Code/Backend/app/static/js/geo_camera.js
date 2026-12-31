(() => {
  "use strict";

  const NANDED_TALUKA_COORDS = [
    { name: "Nanded", lat: 19.1383, lon: 77.3210 },
    { name: "Ardhapur", lat: 19.2610, lon: 77.3690 },
    { name: "Mudkhed", lat: 19.1700, lon: 77.5140 },
    { name: "Bhokar", lat: 19.2180, lon: 77.6690 },
    { name: "Biloli", lat: 18.7740, lon: 77.7280 },
    { name: "Degloor", lat: 18.5540, lon: 77.5780 },
    { name: "Kandhar", lat: 18.8840, lon: 77.1980 },
    { name: "Loha", lat: 18.9530, lon: 77.1100 },
    { name: "Naigaon", lat: 18.8850, lon: 77.5080 },
    { name: "Hadgaon", lat: 19.4960, lon: 77.6740 },
    { name: "Kinwat", lat: 19.6220, lon: 78.2030 },
    { name: "Mahur", lat: 19.8320, lon: 77.9160 },
    { name: "Dharmabad", lat: 18.8990, lon: 77.8550 },
    { name: "Umri", lat: 19.0480, lon: 77.6850 },
    { name: "Himayatnagar", lat: 19.4390, lon: 77.8820 },
    { name: "Mukhed", lat: 18.7050, lon: 77.3640 },
  ];

  const MAX_VIDEO_SECONDS = 30;
  let _activeCameraCleanup = null;

  function haversineKm(lat1, lon1, lat2, lon2) {
    const toRad = (d) => (d * Math.PI) / 180;
    const R = 6371;
    const dLat = toRad(lat2 - lat1);
    const dLon = toRad(lon2 - lon1);
    const a =
      Math.sin(dLat / 2) * Math.sin(dLat / 2) +
      Math.cos(toRad(lat1)) * Math.cos(toRad(lat2)) *
      Math.sin(dLon / 2) * Math.sin(dLon / 2);
    return R * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
  }

  function nearestTaluka(lat, lon) {
    let best = NANDED_TALUKA_COORDS[0];
    let bestDist = Infinity;
    for (const t of NANDED_TALUKA_COORDS) {
      const d = haversineKm(lat, lon, t.lat, t.lon);
      if (d < bestDist) {
        bestDist = d;
        best = t;
      }
    }
    return best;
  }

  function coordsForTaluka(name) {
    const low = String(name || "Nanded").trim().toLowerCase();
    return NANDED_TALUKA_COORDS.find((t) => t.name.toLowerCase() === low) || NANDED_TALUKA_COORDS[0];
  }

  function formatIst(date) {
    try {
      const dt = new Intl.DateTimeFormat("en-IN", {
        timeZone: "Asia/Kolkata",
        day: "2-digit",
        month: "short",
        year: "numeric",
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit",
        hour12: false,
      }).format(date);
      return `${dt} IST`;
    } catch {
      return `${date.toLocaleString()} IST`;
    }
  }

  function formatCoord(lat, lon) {
    const ns = lat >= 0 ? "N" : "S";
    const ew = lon >= 0 ? "E" : "W";
    return `LAT ${Math.abs(lat).toFixed(5)}° ${ns} | LON ${Math.abs(lon).toFixed(5)}° ${ew}`;
  }

  function drawStampOverlay(ctx, w, h, info) {
    const padX = Math.max(14, Math.round(w * 0.022));
    const barH = Math.max(82, Math.round(h * 0.145));
    const y0 = h - barH;
    const fSmall = Math.max(11, Math.round(barH * 0.175));
    const fMain = Math.max(13, Math.round(barH * 0.22));
    const fSub = Math.max(11, Math.round(barH * 0.19));

    // Forensic dark translucent banner
    ctx.save();
    const grad = ctx.createLinearGradient(0, y0 - 12, 0, h);
    grad.addColorStop(0, "rgba(6, 15, 24, 0.72)");
    grad.addColorStop(0.25, "rgba(6, 15, 24, 0.88)");
    grad.addColorStop(1, "rgba(3, 9, 15, 0.94)");
    ctx.fillStyle = grad;
    ctx.fillRect(0, y0, w, barH);

    // Top teal accent strip
    ctx.fillStyle = info.isFallback ? "#f59e0b" : "#14b8a6";
    ctx.fillRect(0, y0, w, Math.max(3, Math.round(barH * 0.04)));

    // Header badge line
    ctx.fillStyle = info.isFallback ? "#fbbf24" : "#5eead4";
    ctx.font = `700 ${fSmall}px system-ui, -apple-system, sans-serif`;
    ctx.fillText(
      info.isFallback
        ? "NEWNIVARAN GEO-EVIDENCE • APPROX. TALUKA GPS & LIVE TIME STAMP"
        : "NEWNIVARAN VERIFIED GEO-EVIDENCE • LIVE GPS & TIME STAMP",
      padX,
      y0 + Math.round(barH * 0.28)
    );

    // Coordinates line
    ctx.fillStyle = "#ffffff";
    ctx.font = `700 ${fMain}px ui-monospace, SFMono-Regular, Menlo, monospace`;
    const accTxt = info.accuracyM ? ` (±${Math.round(info.accuracyM)}m)` : info.isFallback ? " (Approx.)" : "";
    ctx.fillText(`${formatCoord(info.lat, info.lon)}${accTxt}`, padX, y0 + Math.round(barH * 0.58));

    // Location + live IST date/time line
    ctx.fillStyle = "#e2e8f0";
    ctx.font = `600 ${fSub}px system-ui, -apple-system, sans-serif`;
    const locTxt = info.locationLabel || `${info.taluka || "Nanded"} District`;
    const timeTxt = formatIst(info.now || new Date());
    ctx.fillText(`${locTxt}  |  ${timeTxt}`, padX, y0 + Math.round(barH * 0.85));

    ctx.restore();
  }

  function pickRecorderMime() {
    if (typeof MediaRecorder === "undefined") return "";
    const candidates = [
      "video/webm;codecs=vp9,opus",
      "video/webm;codecs=vp8,opus",
      "video/webm;codecs=vp8",
      "video/webm",
      "video/mp4",
    ];
    for (const m of candidates) {
      try {
        if (MediaRecorder.isTypeSupported(m)) return m;
      } catch {}
    }
    return "";
  }

  function open(opts = {}) {
    // Enforce strict single Geo-Tagged Camera popup instance across the entire page
    if (typeof _activeCameraCleanup === "function") {
      try { _activeCameraCleanup(); } catch {}
      _activeCameraCleanup = null;
    }
    document.querySelectorAll("#nn-geo-camera-modal").forEach((el) => {
      try { el.remove(); } catch {}
    });

    const initialTaluka = (opts.taluka || "Nanded").split(",")[0].trim() || "Nanded";
    const initialWard = String(opts.ward || "").trim();
    const onCapture = typeof opts.onCapture === "function" ? opts.onCapture : () => {};

    let mode = "photo"; // "photo" | "video"
    let facingMode = "environment";
    let stream = null;
    let rafId = 0;
    let watchId = null;
    let recorder = null;
    let recTimer = null;
    let recStart = 0;
    let recordedChunks = [];
    let capturedBlob = null;
    let capturedMeta = null;
    let previewUrl = "";
    let closed = false;

    const fallback = coordsForTaluka(initialTaluka);
    const gps = {
      lat: fallback.lat,
      lon: fallback.lon,
      accuracyM: null,
      taluka: initialTaluka,
      locked: false,
      isFallback: true,
    };

    // Render strictly ONE elevated popup OVERLAPPING directly on top of the Draft card (never below draft)
    const anchorEl =
      opts.anchorTarget ||
      document.getElementById("draft-panel") ||
      document.getElementById("voice-draft-panel") ||
      document.getElementById("fw-ev-after-preview")?.closest("section") ||
      null;
    const isAnchoredOnDraft = Boolean(anchorEl);
    let prevAnchorPos = "";
    let prevAnchorMinH = "";

    const modal = document.createElement("div");
    modal.id = "nn-geo-camera-modal";
    modal.className = isAnchoredOnDraft
      ? "absolute inset-x-0 top-0 min-h-full z-[95] bg-slate-950/60 backdrop-blur-sm flex items-start justify-center p-2 sm:p-3 rounded-xl overflow-y-auto"
      : "fixed inset-0 z-[1000] bg-black/75 backdrop-blur-sm flex items-center justify-center p-3 sm:p-5";
    modal.innerHTML = `
      <div id="nn-cam-shell" class="${isAnchoredOnDraft ? "w-full rounded-2xl border-2 border-primary bg-surface-card text-on-surface shadow-2xl overflow-hidden flex flex-col" : "w-full max-w-3xl rounded-2xl border border-outline-strong bg-surface-card text-on-surface shadow-2xl overflow-hidden flex flex-col max-h-[94vh]"}">
        <div class="px-3.5 py-2.5 border-b border-outline flex flex-wrap items-center justify-between gap-2 bg-surface">
          <div class="flex items-center gap-2">
            <span class="material-symbols-outlined text-[20px] text-primary" aria-hidden="true">photo_camera</span>
            <div>
              <h3 class="font-title text-title-md text-on-surface leading-tight">Geo-Tagged Evidence Camera</h3>
              <p class="text-[11px] text-on-surface-variant">Every photo &amp; video is stamped with live GPS, taluka, date &amp; time.</p>
            </div>
          </div>
          <div class="flex items-center gap-1.5">
            <span id="nn-cam-gps-badge" class="px-2.5 py-1 rounded-full text-[11px] font-mono bg-amber-500/20 text-amber-700 dark:text-amber-300 border border-amber-500/40">Acquiring GPS...</span>
            <button type="button" id="nn-cam-close" class="w-8 h-8 rounded-full hover:bg-surface-variant flex items-center justify-center" aria-label="Close">
              <span class="material-symbols-outlined text-[20px]" aria-hidden="true">close</span>
            </button>
          </div>
        </div>

        <div class="px-3.5 py-2 border-b border-outline flex flex-wrap items-center justify-between gap-2 bg-surface-card">
          <div class="inline-flex rounded-full p-1 bg-surface border border-outline gap-1">
            <button type="button" id="nn-cam-mode-photo" class="px-3 py-1 rounded-full text-label-sm font-label bg-primary text-on-primary">Photo</button>
            <button type="button" id="nn-cam-mode-video" class="px-3 py-1 rounded-full text-label-sm font-label text-on-surface-variant hover:text-on-surface">Video</button>
          </div>
          <button type="button" id="nn-cam-flip" class="inline-flex items-center gap-1 px-3 py-1 rounded-full border border-outline-strong bg-surface text-label-sm font-label hover:border-primary">
            <span class="material-symbols-outlined text-[15px]" aria-hidden="true">flip_camera_android</span>
            <span>Switch Camera</span>
          </button>
        </div>

        <div class="relative flex-1 ${isAnchoredOnDraft ? "min-h-[210px]" : "min-h-[260px]"} bg-black flex items-center justify-center overflow-hidden">
          <video id="nn-cam-video" class="hidden" autoplay playsinline muted></video>
          <canvas id="nn-cam-canvas" class="${isAnchoredOnDraft ? "max-h-[300px] sm:max-h-[340px]" : "max-h-[58vh]"} w-full object-contain"></canvas>
          <img id="nn-cam-preview-img" class="hidden ${isAnchoredOnDraft ? "max-h-[300px] sm:max-h-[340px]" : "max-h-[58vh]"} w-full object-contain" alt="Geo-tagged preview">
          <video id="nn-cam-preview-vid" class="hidden ${isAnchoredOnDraft ? "max-h-[300px] sm:max-h-[340px]" : "max-h-[58vh]"} w-full object-contain" controls playsinline></video>
          <div id="nn-cam-rec-badge" class="hidden absolute top-3 left-3 px-3 py-1 rounded-full bg-red-600 text-white font-mono text-xs font-bold flex items-center gap-1.5 shadow">
            <span class="w-2 h-2 rounded-full bg-white animate-pulse"></span>
            <span id="nn-cam-rec-timer">REC 00:00 / 00:30</span>
          </div>
          <div id="nn-cam-error" class="hidden p-5 text-center max-w-md flex flex-col items-center gap-3 text-white">
            <span class="material-symbols-outlined text-[38px] text-amber-400" aria-hidden="true">videocam_off</span>
            <p id="nn-cam-error-msg" class="text-sm text-slate-200">Camera access unavailable or permission denied. You can still use your device camera / file picker to attach geo-tagged evidence.</p>
            <button type="button" id="nn-cam-fallback-btn" class="inline-flex items-center gap-1.5 px-4 py-2 rounded-full bg-primary text-on-primary font-label text-label-sm hover:bg-primary-highlight">
              <span class="material-symbols-outlined text-[16px]" aria-hidden="true">add_a_photo</span>
              <span>Use Device Camera / File Fallback</span>
            </button>
          </div>
        </div>

        <div class="px-3.5 py-2.5 border-t border-outline bg-surface flex flex-wrap items-center justify-between gap-2">
          <div class="text-[11px] font-mono text-on-surface-variant truncate max-w-full sm:max-w-[52%]" id="nn-cam-meta-line">Ready</div>
          <div class="flex flex-wrap items-center gap-2 ml-auto">
            <button type="button" id="nn-cam-action" class="inline-flex items-center gap-1.5 px-4 py-2 rounded-full bg-primary text-on-primary font-label text-label-sm hover:bg-primary-highlight">
              <span class="material-symbols-outlined text-[16px]" aria-hidden="true">camera</span>
              <span id="nn-cam-action-label">Capture Geo-Photo</span>
            </button>
            <button type="button" id="nn-cam-retake" class="hidden inline-flex items-center gap-1 px-4 py-2 rounded-full border border-outline-strong bg-surface-card text-label-sm font-label hover:bg-surface-variant">
              <span class="material-symbols-outlined text-[16px]" aria-hidden="true">replay</span>
              <span>Retake</span>
            </button>
            <button type="button" id="nn-cam-use" class="hidden inline-flex items-center gap-1 px-4 py-2 rounded-full bg-emerald-600 text-white font-label text-label-sm hover:bg-emerald-500">
              <span class="material-symbols-outlined text-[16px]" aria-hidden="true">check_circle</span>
              <span id="nn-cam-use-label">Use Geo-Photo</span>
            </button>
          </div>
        </div>
      </div>
    `;

    if (isAnchoredOnDraft && anchorEl) {
      prevAnchorPos = anchorEl.style.position;
      prevAnchorMinH = anchorEl.style.minHeight;
      if (getComputedStyle(anchorEl).position === "static") {
        anchorEl.style.position = "relative";
      }
      anchorEl.style.minHeight = "440px";
      anchorEl.prepend(modal);
      try { anchorEl.scrollIntoView({ behavior: "smooth", block: "nearest" }); } catch {}
    } else {
      document.body.appendChild(modal);
    }
    window.NewNivaranI18n?.translateElement?.(modal);

    const videoEl = modal.querySelector("#nn-cam-video");
    const canvasEl = modal.querySelector("#nn-cam-canvas");
    const ctx = canvasEl.getContext("2d");
    const prevImg = modal.querySelector("#nn-cam-preview-img");
    const prevVid = modal.querySelector("#nn-cam-preview-vid");
    const errBox = modal.querySelector("#nn-cam-error");
    const errMsg = modal.querySelector("#nn-cam-error-msg");
    const gpsBadge = modal.querySelector("#nn-cam-gps-badge");
    const recBadge = modal.querySelector("#nn-cam-rec-badge");
    const recTimerEl = modal.querySelector("#nn-cam-rec-timer");
    const metaLine = modal.querySelector("#nn-cam-meta-line");
    const btnPhoto = modal.querySelector("#nn-cam-mode-photo");
    const btnVideo = modal.querySelector("#nn-cam-mode-video");
    const btnFlip = modal.querySelector("#nn-cam-flip");
    const btnAction = modal.querySelector("#nn-cam-action");
    const btnActionLbl = modal.querySelector("#nn-cam-action-label");
    const btnRetake = modal.querySelector("#nn-cam-retake");
    const btnUse = modal.querySelector("#nn-cam-use");
    const btnUseLbl = modal.querySelector("#nn-cam-use-label");
    const btnClose = modal.querySelector("#nn-cam-close");
    const btnFallback = modal.querySelector("#nn-cam-fallback-btn");

    const fallbackInput = Object.assign(document.createElement("input"), {
      type: "file",
      accept: "image/*,video/*",
      capture: "environment",
      className: "hidden",
    });
    modal.appendChild(fallbackInput);

    function currentStampInfo() {
      const wardPart = initialWard ? ` — ${initialWard}` : "";
      return {
        lat: gps.lat,
        lon: gps.lon,
        accuracyM: gps.accuracyM,
        taluka: gps.taluka,
        locationLabel: `${gps.taluka}${wardPart}`,
        isFallback: gps.isFallback,
        now: new Date(),
      };
    }

    function updateGpsUi() {
      if (gps.locked) {
        gpsBadge.textContent = `GPS Locked (±${Math.round(gps.accuracyM || 0)}m)`;
        gpsBadge.className = "px-2.5 py-1 rounded-full text-[11px] font-mono bg-emerald-500/20 text-emerald-300 border border-emerald-500/40";
      } else {
        gpsBadge.textContent = `Approx. ${gps.taluka} GPS`;
        gpsBadge.className = "px-2.5 py-1 rounded-full text-[11px] font-mono bg-amber-500/20 text-amber-300 border border-amber-500/40";
      }
      metaLine.textContent = `${formatCoord(gps.lat, gps.lon)} • ${gps.taluka}${initialWard ? " / " + initialWard : ""}`;
    }

    function stopStream() {
      if (rafId) { cancelAnimationFrame(rafId); rafId = 0; }
      if (recTimer) { clearInterval(recTimer); recTimer = null; }
      if (recorder && recorder.state !== "inactive") {
        try { recorder.stop(); } catch {}
      }
      recorder = null;
      if (stream) {
        stream.getTracks().forEach((tr) => tr.stop());
        stream = null;
      }
      videoEl.srcObject = null;
    }

    function clearPreview() {
      if (previewUrl) { URL.revokeObjectURL(previewUrl); previewUrl = ""; }
      capturedBlob = null;
      capturedMeta = null;
      prevImg.classList.add("hidden");
      prevVid.classList.add("hidden");
      prevImg.removeAttribute("src");
      prevVid.removeAttribute("src");
      btnRetake.classList.add("hidden");
      btnUse.classList.add("hidden");
      btnAction.classList.remove("hidden");
      btnFlip.classList.remove("hidden");
      recBadge.classList.add("hidden");
      canvasEl.classList.remove("hidden");
      updateActionLabel();
    }

    function updateActionLabel() {
      if (recorder && recorder.state === "recording") {
        btnActionLbl.textContent = "Stop Recording";
        btnAction.className = "inline-flex items-center gap-1.5 px-4 py-2 rounded-full bg-red-600 text-white font-label text-label-sm hover:bg-red-500";
      } else if (mode === "video") {
        btnActionLbl.textContent = "Record Geo-Video";
        btnAction.className = "inline-flex items-center gap-1.5 px-4 py-2 rounded-full bg-primary text-on-primary font-label text-label-sm hover:bg-primary-highlight";
        btnUseLbl.textContent = "Use Geo-Video";
      } else {
        btnActionLbl.textContent = "Capture Geo-Photo";
        btnAction.className = "inline-flex items-center gap-1.5 px-4 py-2 rounded-full bg-primary text-on-primary font-label text-label-sm hover:bg-primary-highlight";
        btnUseLbl.textContent = "Use Geo-Photo";
      }
      btnPhoto.className = mode === "photo"
        ? "px-3 py-1 rounded-full text-label-sm font-label bg-primary text-on-primary"
        : "px-3 py-1 rounded-full text-label-sm font-label text-on-surface-variant hover:text-on-surface";
      btnVideo.className = mode === "video"
        ? "px-3 py-1 rounded-full text-label-sm font-label bg-primary text-on-primary"
        : "px-3 py-1 rounded-full text-label-sm font-label text-on-surface-variant hover:text-on-surface";
    }

    function renderLoop() {
      if (closed || !stream) return;
      if (videoEl.readyState >= 2 && videoEl.videoWidth > 0) {
        const vw = videoEl.videoWidth;
        const vh = videoEl.videoHeight;
        if (canvasEl.width !== vw || canvasEl.height !== vh) {
          canvasEl.width = vw;
          canvasEl.height = vh;
        }
        ctx.drawImage(videoEl, 0, 0, vw, vh);
        drawStampOverlay(ctx, vw, vh, currentStampInfo());
      }
      rafId = requestAnimationFrame(renderLoop);
    }

    async function startCamera() {
      stopStream();
      clearPreview();
      errBox.classList.add("hidden");
      if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        canvasEl.classList.add("hidden");
        errBox.classList.remove("hidden");
        errMsg.textContent = "Live camera API is unavailable in this browser. Use the Device Camera / File Fallback below to stamp and attach proof.";
        btnAction.classList.add("hidden");
        return;
      }
      try {
        stream = await navigator.mediaDevices.getUserMedia({
          video: { facingMode, width: { ideal: 1280 }, height: { ideal: 720 } },
          audio: mode === "video",
        });
      } catch {
        // Retry without audio if video mode mic permission fails
        if (mode === "video") {
          try {
            stream = await navigator.mediaDevices.getUserMedia({
              video: { facingMode, width: { ideal: 1280 }, height: { ideal: 720 } },
              audio: false,
            });
          } catch (e2) {
            canvasEl.classList.add("hidden");
            errBox.classList.remove("hidden");
            errMsg.textContent = `Camera permission blocked or no camera detected (${e2.name || "Error"}). Use the Device Camera / File Fallback below.`;
            btnAction.classList.add("hidden");
            return;
          }
        } else {
          canvasEl.classList.add("hidden");
          errBox.classList.remove("hidden");
          errMsg.textContent = "Camera permission blocked or no camera detected. Use the Device Camera / File Fallback below.";
          btnAction.classList.add("hidden");
          return;
        }
      }
      videoEl.srcObject = stream;
      try { await videoEl.play(); } catch {}
      renderLoop();
    }

    function showPreview(blob, meta, isVideo) {
      capturedBlob = blob;
      capturedMeta = meta;
      if (previewUrl) URL.revokeObjectURL(previewUrl);
      previewUrl = URL.createObjectURL(blob);
      canvasEl.classList.add("hidden");
      errBox.classList.add("hidden");
      btnAction.classList.add("hidden");
      btnFlip.classList.add("hidden");
      recBadge.classList.add("hidden");
      btnRetake.classList.remove("hidden");
      btnUse.classList.remove("hidden");
      if (isVideo) {
        prevImg.classList.add("hidden");
        prevVid.src = previewUrl;
        prevVid.classList.remove("hidden");
        btnUseLbl.textContent = "Use Geo-Video";
      } else {
        prevVid.classList.add("hidden");
        prevImg.src = previewUrl;
        prevImg.classList.remove("hidden");
        btnUseLbl.textContent = "Use Geo-Photo";
      }
    }

    function startRecording() {
      if (!stream || canvasEl.width < 10) return;
      const mime = pickRecorderMime();
      const capStream = canvasEl.captureStream(24);
      const audioTracks = stream.getAudioTracks();
      if (audioTracks.length) capStream.addTrack(audioTracks[0]);

      recordedChunks = [];
      const recOpts = mime ? { mimeType: mime, videoBitsPerSecond: 1400000 } : {};
      try {
        recorder = new MediaRecorder(capStream, recOpts);
      } catch {
        recorder = new MediaRecorder(capStream);
      }
      const captureSnapshot = currentStampInfo();
      recorder.ondataavailable = (ev) => {
        if (ev.data && ev.data.size > 0) recordedChunks.push(ev.data);
      };
      recorder.onstop = () => {
        if (recTimer) { clearInterval(recTimer); recTimer = null; }
        const finalMime = recorder?.mimeType || mime || "video/webm";
        const blob = new Blob(recordedChunks, { type: finalMime });
        const meta = {
          latitude: Number(captureSnapshot.lat.toFixed(6)),
          longitude: Number(captureSnapshot.lon.toFixed(6)),
          accuracy_m: captureSnapshot.accuracyM != null ? Number(captureSnapshot.accuracyM.toFixed(1)) : null,
          captured_at: captureSnapshot.now.toISOString(),
          location_label: captureSnapshot.locationLabel,
          taluka: captureSnapshot.taluka,
          source: "geo_camera",
          is_video: true,
        };
        showPreview(blob, meta, true);
      };
      recorder.start(250);
      recStart = Date.now();
      recBadge.classList.remove("hidden");
      updateActionLabel();
      recTimer = setInterval(() => {
        const secs = Math.min(MAX_VIDEO_SECONDS, Math.floor((Date.now() - recStart) / 1000));
        recTimerEl.textContent = `REC 00:${String(secs).padStart(2, "0")} / 00:${MAX_VIDEO_SECONDS}`;
        if (secs >= MAX_VIDEO_SECONDS && recorder && recorder.state === "recording") {
          recorder.stop();
        }
      }, 250);
    }

    function capturePhoto() {
      if (!stream || canvasEl.width < 10) return;
      const snap = currentStampInfo();
      ctx.drawImage(videoEl, 0, 0, canvasEl.width, canvasEl.height);
      drawStampOverlay(ctx, canvasEl.width, canvasEl.height, snap);
      canvasEl.toBlob(
        (blob) => {
          if (!blob) return;
          const meta = {
            latitude: Number(snap.lat.toFixed(6)),
            longitude: Number(snap.lon.toFixed(6)),
            accuracy_m: snap.accuracyM != null ? Number(snap.accuracyM.toFixed(1)) : null,
            captured_at: snap.now.toISOString(),
            location_label: snap.locationLabel,
            taluka: snap.taluka,
            source: "geo_camera",
            is_video: false,
          };
          showPreview(blob, meta, false);
        },
        "image/jpeg",
        0.90
      );
    }

    function cleanupAndClose() {
      if (_activeCameraCleanup === cleanupAndClose) {
        _activeCameraCleanup = null;
      }
      closed = true;
      stopStream();
      if (isAnchoredOnDraft && anchorEl) {
        anchorEl.style.position = prevAnchorPos;
        anchorEl.style.minHeight = prevAnchorMinH;
      }
      if (watchId != null && navigator.geolocation?.clearWatch) {
        try { navigator.geolocation.clearWatch(watchId); } catch {}
      }
      if (previewUrl) URL.revokeObjectURL(previewUrl);
      modal.remove();
    }
    _activeCameraCleanup = cleanupAndClose;

    btnClose.addEventListener("click", cleanupAndClose);
    modal.addEventListener("click", (e) => { if (e.target === modal) cleanupAndClose(); });

    btnPhoto.addEventListener("click", () => {
      if (mode === "photo") return;
      mode = "photo";
      updateActionLabel();
      startCamera();
    });
    btnVideo.addEventListener("click", () => {
      if (mode === "video") return;
      mode = "video";
      updateActionLabel();
      startCamera();
    });
    btnFlip.addEventListener("click", () => {
      facingMode = facingMode === "environment" ? "user" : "environment";
      startCamera();
    });
    btnAction.addEventListener("click", () => {
      if (mode === "video") {
        if (recorder && recorder.state === "recording") {
          recorder.stop();
        } else {
          startRecording();
        }
      } else {
        capturePhoto();
      }
    });
    btnRetake.addEventListener("click", () => {
      clearPreview();
      if (!stream) startCamera();
      else renderLoop();
    });
    btnUse.addEventListener("click", () => {
      if (!capturedBlob || !capturedMeta) return;
      const isVid = Boolean(capturedMeta.is_video);
      const ext = isVid ? (capturedBlob.type.includes("mp4") ? ".mp4" : ".webm") : ".jpg";
      const file = new File(
        [capturedBlob],
        `geotag_${Date.now()}${ext}`,
        { type: capturedBlob.type || (isVid ? "video/webm" : "image/jpeg") }
      );
      const finalMeta = { ...capturedMeta };
      cleanupAndClose();
      onCapture(file, finalMeta);
    });

    btnFallback.addEventListener("click", () => fallbackInput.click());
    fallbackInput.addEventListener("change", () => {
      const f = fallbackInput.files?.[0];
      if (!f) return;
      const snap = currentStampInfo();
      const metaBase = {
        latitude: Number(snap.lat.toFixed(6)),
        longitude: Number(snap.lon.toFixed(6)),
        accuracy_m: snap.accuracyM != null ? Number(snap.accuracyM.toFixed(1)) : null,
        captured_at: snap.now.toISOString(),
        location_label: snap.locationLabel,
        taluka: snap.taluka,
        source: "geo_camera",
      };
      if (f.type.startsWith("video/")) {
        showPreview(f, { ...metaBase, is_video: true }, true);
      } else {
        const imgUrl = URL.createObjectURL(f);
        const im = new Image();
        im.onload = () => {
          const maxW = 1280;
          const sc = im.width > maxW ? maxW / im.width : 1;
          const cw = Math.max(320, Math.round(im.width * sc));
          const ch = Math.max(240, Math.round(im.height * sc));
          const off = document.createElement("canvas");
          off.width = cw;
          off.height = ch;
          const octx = off.getContext("2d");
          octx.drawImage(im, 0, 0, cw, ch);
          drawStampOverlay(octx, cw, ch, snap);
          URL.revokeObjectURL(imgUrl);
          off.toBlob(
            (blob) => {
              if (blob) showPreview(blob, { ...metaBase, is_video: false }, false);
            },
            "image/jpeg",
            0.90
          );
        };
        im.onerror = () => {
          URL.revokeObjectURL(imgUrl);
          showPreview(f, { ...metaBase, is_video: false }, false);
        };
        im.src = imgUrl;
      }
      fallbackInput.value = "";
    });

    // Live GPS watch
    updateGpsUi();
    if (navigator.geolocation?.watchPosition) {
      watchId = navigator.geolocation.watchPosition(
        (pos) => {
          gps.lat = pos.coords.latitude;
          gps.lon = pos.coords.longitude;
          gps.accuracyM = pos.coords.accuracy;
          gps.locked = true;
          gps.isFallback = false;
          const near = nearestTaluka(gps.lat, gps.lon);
          if (near) gps.taluka = near.name;
          updateGpsUi();
        },
        () => {
          gps.locked = false;
          gps.isFallback = true;
          updateGpsUi();
        },
        { enableHighAccuracy: true, timeout: 10000, maximumAge: 5000 }
      );
    }

    updateActionLabel();
    startCamera();
  }

  window.NewNivaranGeoCamera = { open, nearestTaluka, NANDED_TALUKA_COORDS };
})();
