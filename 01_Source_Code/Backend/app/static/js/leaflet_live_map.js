/* NewNivaran — Original Leaflet 2.0 Live Location & Hotspot Map Module
 * Uses locally vendored Leaflet 2.0.0-beta.6 (/static/vendor/leaflet/leaflet-global.js)
 * Zero-hang architecture: lazy modal mount, strict 5s GPS timeout, canvas renderer, clean unmount.
 */
(() => {
  "use strict";

  const NANDED_CENTER = [19.1602, 77.3149];

  // Accurate coordinates for all 16 Nanded District Talukas
  const TALUKA_COORDS = {
    "Nanded":       { lat: 19.1602, lng: 77.3149, zoom: 13, mr: "नांदेड", aliases: ["nanded", "nanded city", "नांदेड", "नांदेड़"] },
    "Ardhapur":     { lat: 19.2711, lng: 77.3812, zoom: 13, mr: "अर्धापूर", aliases: ["ardhapur", "अर्धापूर", "अर्धापुर"] },
    "Mudkhed":      { lat: 19.1704, lng: 77.5157, zoom: 13, mr: "मुदखेड", aliases: ["mudkhed", "मुदखेड", "मुदखेड़"] },
    "Bhokar":       { lat: 19.2167, lng: 77.6689, zoom: 13, mr: "भोकर", aliases: ["bhokar", "भोकर"] },
    "Biloli":       { lat: 18.7735, lng: 77.7278, zoom: 13, mr: "बिलोली", aliases: ["biloli", "बिलोली"] },
    "Degloor":      { lat: 18.5504, lng: 77.5754, zoom: 13, mr: "देगलूर", aliases: ["degloor", "deglur", "देगलूर"] },
    "Kandhar":      { lat: 18.8824, lng: 77.1995, zoom: 13, mr: "कंधार", aliases: ["kandhar", "कंधार"] },
    "Loha":         { lat: 18.9525, lng: 77.1103, zoom: 13, mr: "लोहा", aliases: ["loha", "लोहा"] },
    "Naigaon":      { lat: 18.8781, lng: 77.5133, zoom: 13, mr: "नायगाव", aliases: ["naigaon", "khairgaon", "नायगाव", "नायगांव"] },
    "Hadgaon":      { lat: 19.4932, lng: 77.6664, zoom: 13, mr: "हदगाव", aliases: ["hadgaon", "हदगाव", "हदगांव"] },
    "Kinwat":       { lat: 19.6311, lng: 78.2036, zoom: 13, mr: "किनवट", aliases: ["kinwat", "किनवट"] },
    "Mahur":        { lat: 19.8358, lng: 77.9125, zoom: 13, mr: "माहूर", aliases: ["mahur", "माहूर", "माहुर"] },
    "Dharmabad":    { lat: 18.8992, lng: 77.8547, zoom: 13, mr: "धर्माबाद", aliases: ["dharmabad", "धर्माबाद"] },
    "Umri":         { lat: 19.0442, lng: 77.6949, zoom: 13, mr: "उमरी", aliases: ["umri", "उमरी"] },
    "Himayatnagar": { lat: 19.4036, lng: 77.8712, zoom: 13, mr: "हिमायतनगर", aliases: ["himayatnagar", "हिमायतनगर"] },
    "Mukhed":       { lat: 18.7043, lng: 77.3627, zoom: 13, mr: "मुखेड", aliases: ["mukhed", "मुखेड", "मुखेड़"] },
  };

  // Accurate Nanded City Wards & Major Landmarks / Localities
  const LOCALITY_COORDS = [
    { name: "Vazirabad / Wazirabad", taluka: "Nanded", lat: 19.1668, lng: 77.3119, aliases: ["vazirabad", "wazirabad", "वजिराबाद", "वजीराबाद"] },
    { name: "CIDCO", taluka: "Nanded", lat: 19.1408, lng: 77.3264, aliases: ["cidco", "new nanded", "सिडको", "न्यू नांदेड"] },
    { name: "Taroda", taluka: "Nanded", lat: 19.1886, lng: 77.3052, aliases: ["taroda", "taroda bk", "taroda kh", "तरोडा"] },
    { name: "Itwara", taluka: "Nanded", lat: 19.1526, lng: 77.3215, aliases: ["itwara", "इतवारा"] },
    { name: "Shivaji Nagar", taluka: "Nanded", lat: 19.1628, lng: 77.3189, aliases: ["shivaji nagar", "shivajinagar", "शिवाजी नगर"] },
    { name: "Anand Nagar", taluka: "Nanded", lat: 19.1742, lng: 77.3112, aliases: ["anand nagar", "anandnagar", "आनंद नगर"] },
    { name: "Bhagya Nagar", taluka: "Nanded", lat: 19.1778, lng: 77.3081, aliases: ["bhagya nagar", "bhagyanagar", "भाग्य नगर"] },
    { name: "Workshop Corner", taluka: "Nanded", lat: 19.1705, lng: 77.3057, aliases: ["workshop corner", "workshop", "वर्कशॉप"] },
    { name: "Hingoli Gate", taluka: "Nanded", lat: 19.1726, lng: 77.3211, aliases: ["hingoli gate", "हिंगोली गेट"] },
    { name: "Gokul Nagar", taluka: "Nanded", lat: 19.1681, lng: 77.3016, aliases: ["gokul nagar", "gokulnagar", "गोकुळ नगर", "गोकुल नगर"] },
    { name: "New Mondha", taluka: "Nanded", lat: 19.1605, lng: 77.3292, aliases: ["new mondha", "mondha", "मोंढा", "नवीन मोंढा"] },
    { name: "Ganesh Nagar", taluka: "Nanded", lat: 19.1645, lng: 77.3069, aliases: ["ganesh nagar", "ganeshnagar", "गणेश नगर"] },
    { name: "Hyder Bagh", taluka: "Nanded", lat: 19.1563, lng: 77.3338, aliases: ["hyder bagh", "haider bagh", "हैदर बाग"] },
    { name: "Kautha", taluka: "Nanded", lat: 19.1381, lng: 77.3145, aliases: ["kautha", "कौठा"] },
    { name: "Waghala", taluka: "Nanded", lat: 19.1462, lng: 77.2958, aliases: ["waghala", "vaghala", "वाघाळा", "वाघाला"] },
    { name: "Asarjan", taluka: "Nanded", lat: 19.1225, lng: 77.2981, aliases: ["asarjan", "असरजन"] },
    { name: "Vishnu Nagar", taluka: "Nanded", lat: 19.1592, lng: 77.2985, aliases: ["vishnu nagar", "vishnupuri", "विष्णू नगर", "विष्णुपुरी", "sggs"] },
    { name: "Degloor Naka", taluka: "Nanded", lat: 19.1456, lng: 77.3219, aliases: ["degloor naka", "deglur naka", "देगलूर नाका"] },
    { name: "Peer Burhan Nagar", taluka: "Nanded", lat: 19.1812, lng: 77.3198, aliases: ["peer burhan", "pir burhan", "पीर बुरहान"] },
    { name: "Airport / Malegaon Rd", taluka: "Nanded", lat: 19.1831, lng: 77.3186, aliases: ["airport", "malegaon road", "malegaon rd", "विमानतळ"] },
    { name: "Station Road", taluka: "Nanded", lat: 19.1604, lng: 77.3174, aliases: ["station road", "railway station", "स्टेशन रोड", "रेल्वे स्टेशन"] },
    { name: "Hazur Sahib / Gurudwara", taluka: "Nanded", lat: 19.1496, lng: 77.3181, aliases: ["hazur sahib", "gurudwara", "गुरुद्वारा", "हुजूर साहिब"] },
    { name: "Islapur", taluka: "Kinwat", lat: 19.5754, lng: 78.0811, aliases: ["islapur", "इस्लापूर"] },
    { name: "Tamsa", taluka: "Hadgaon", lat: 19.4426, lng: 77.5942, aliases: ["tamsa", "तामसा"] },
    { name: "Barad", taluka: "Mudkhed", lat: 19.2229, lng: 77.4932, aliases: ["barad", "बारड"] },
  ];

  function esc(v) {
    return String(v ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function hasLeaflet() {
    return Boolean(window.L && (window.L.LeafletMap || window.L.Map) && window.L.TileLayer);
  }

  function createLeafletMap(container, opts) {
    const MapCtor = window.L.LeafletMap || window.L.Map;
    return new MapCtor(container, opts);
  }

  function addStreetLayerGroup(map, style = "streets") {
    const clean = ["streets", "voyager", "satellite"].includes(style) ? style : "streets";
    const group = new window.L.LayerGroup().addTo(map);
    const base = new window.L.TileLayer(`/api/v1/map/tiles/${clean}/{z}/{x}/{y}.png`, {
      maxZoom: 19,
      keepBuffer: 2,
      updateWhenIdle: false,
      updateWhenZooming: false,
      attribution: clean === "satellite"
        ? "&copy; Esri World Imagery • OpenStreetMap Roads"
        : "&copy; OpenStreetMap contributors • NewNivaran GIS",
    });
    let errCount = 0;
    base.on("tileerror", () => {
      errCount += 1;
      if (errCount === 4) {
        // Direct HTTPS fallback if proxy momentarily hits upstream hiccup
        base.setUrl(
          clean === "satellite"
            ? "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"
            : "https://a.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}.png"
        );
      }
    });
    base.addTo(group);
    if (clean === "satellite") {
      // Overlay crisp street & road names on top of satellite imagery
      new window.L.TileLayer("/api/v1/map/tiles/labels/{z}/{x}/{y}.png", {
        maxZoom: 19,
        opacity: 0.95,
        keepBuffer: 2,
      }).addTo(group);
    }
    return group;
  }

  function addBaseTiles(map) {
    return addStreetLayerGroup(map, "streets");
  }

  function createPinIcon(color = "#0A8F83", pulse = true) {
    const ring = pulse
      ? `<span style="position:absolute;inset:-6px;border-radius:9999px;background:${color};opacity:0.28;animation:nnLeafPulse 1.8s ease-out infinite;"></span>`
      : "";
    return new window.L.DivIcon({
      className: "nn-leaflet-pin-wrap",
      iconSize: [28, 36],
      iconAnchor: [14, 34],
      popupAnchor: [0, -32],
      html: `<div style="position:relative;width:28px;height:36px;display:flex;align-items:center;justify-content:center;">
        ${ring}
        <svg viewBox="0 0 28 36" width="28" height="36" style="filter:drop-shadow(0 3px 5px rgba(15,41,46,.35));position:relative;z-index:2;">
          <path d="M14 1C6.8 1 1 6.8 1 14c0 9.6 11.4 20.1 12.2 20.8a1.2 1.2 0 0 0 1.6 0C15.6 34.1 27 23.6 27 14 27 6.8 21.2 1 14 1z" fill="${color}" stroke="#ffffff" stroke-width="2.2"/>
          <circle cx="14" cy="13.5" r="5" fill="#ffffff"/>
        </svg>
      </div>`,
    });
  }

  function createUserDotIcon() {
    return new window.L.DivIcon({
      className: "nn-leaflet-user-dot",
      iconSize: [18, 18],
      iconAnchor: [9, 9],
      html: `<div style="position:relative;width:18px;height:18px;">
        <span style="position:absolute;inset:-6px;border-radius:9999px;background:#2563EB;opacity:0.28;animation:nnLeafPulse 1.8s ease-out infinite;"></span>
        <span style="position:absolute;inset:2px;border-radius:9999px;background:#2563EB;border:2.5px solid #ffffff;box-shadow:0 2px 6px rgba(37,99,235,.55);"></span>
      </div>`,
    });
  }

  function ensureStyles() {
    if (document.getElementById("nn-leaflet-custom-css")) return;
    const style = document.createElement("style");
    style.id = "nn-leaflet-custom-css";
    style.textContent = `
      @keyframes nnLeafPulse { 0% { transform: scale(0.8); opacity: 0.45; } 70% { transform: scale(1.8); opacity: 0; } 100% { transform: scale(1.8); opacity: 0; } }
      .nn-leaflet-pin-wrap, .nn-leaflet-user-dot { background: transparent !important; border: none !important; }
      .leaflet-container { font-family: Inter, system-ui, sans-serif; background: #dce7e4 !important; outline: none; }
      /* Critical fix: Leaflet 2.0-beta.6 sets mix-blend-mode: plus-lighter which washes light street tiles to pure white, and Tailwind preflight sets img { max-width: 100%; height: auto } */
      .leaflet-container img.leaflet-tile,
      .leaflet-container .leaflet-tile-pane img {
        max-width: none !important;
        max-height: none !important;
        width: 256px !important;
        height: 256px !important;
        padding: 0 !important;
        margin: 0 !important;
        mix-blend-mode: normal !important;
      }
      .leaflet-popup-content-wrapper { border-radius: 12px !important; box-shadow: 0 10px 26px rgba(15,41,46,0.18) !important; }
      .leaflet-popup-content { margin: 10px 12px !important; font-size: 12.5px !important; line-height: 1.45 !important; }
    `;
    document.head.appendChild(style);
  }

  function haversineKm(lat1, lng1, lat2, lng2) {
    const R = 6371;
    const dLat = ((lat2 - lat1) * Math.PI) / 180;
    const dLng = ((lng2 - lng1) * Math.PI) / 180;
    const a = Math.sin(dLat / 2) ** 2 + Math.cos((lat1 * Math.PI) / 180) * Math.cos((lat2 * Math.PI) / 180) * Math.sin(dLng / 2) ** 2;
    return 2 * R * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
  }

  function nearestTalukaAndWard(lat, lng) {
    let bestTal = "Nanded";
    let bestTalDist = Infinity;
    Object.entries(TALUKA_COORDS).forEach(([name, info]) => {
      const d = haversineKm(lat, lng, info.lat, info.lng);
      if (d < bestTalDist) {
        bestTalDist = d;
        bestTal = name;
      }
    });
    let bestWard = "";
    let bestWardDist = Infinity;
    LOCALITY_COORDS.forEach((loc) => {
      const d = haversineKm(lat, lng, loc.lat, loc.lng);
      if (d < bestWardDist) {
        bestWardDist = d;
        bestWard = loc.name;
      }
    });
    return {
      taluka: bestTal,
      locality: bestWardDist <= 4.5 ? bestWard : "",
    };
  }

  function resolveLocationFromText(text = "", talukaHint = "", localityHint = "") {
    const haystack = `${localityHint || ""} ${text || ""} ${talukaHint || ""}`.toLowerCase();
    // 1. Check specific wards / landmarks first (more precise than taluka center)
    for (const loc of LOCALITY_COORDS) {
      if (
        (localityHint && loc.name.toLowerCase().includes(String(localityHint).toLowerCase().trim()) && String(localityHint).trim().length >= 3) ||
        loc.aliases.some((a) => haystack.includes(a))
      ) {
        return {
          lat: loc.lat,
          lng: loc.lng,
          taluka: loc.taluka,
          locality: loc.name,
          zoom: 15,
          source: "voice_text_auto",
        };
      }
    }
    // 2. Check all 16 talukas
    for (const [name, info] of Object.entries(TALUKA_COORDS)) {
      if (
        (talukaHint && name.toLowerCase() === String(talukaHint).toLowerCase().trim()) ||
        info.aliases.some((a) => haystack.includes(a))
      ) {
        return {
          lat: info.lat,
          lng: info.lng,
          taluka: name,
          locality: localityHint || "",
          zoom: info.zoom || 13,
          source: "voice_text_auto",
        };
      }
    }
    // 3. Fallback to Nanded HQ
    const fallbackTal = TALUKA_COORDS[talukaHint] ? talukaHint : "Nanded";
    const info = TALUKA_COORDS[fallbackTal];
    return {
      lat: info.lat,
      lng: info.lng,
      taluka: fallbackTal,
      locality: localityHint || "",
      zoom: 13,
      source: "taluka_default",
    };
  }

  function requestBrowserLiveLocation(timeoutMs = 5000) {
    return new Promise((resolve) => {
      if (!navigator.geolocation) {
        resolve({ ok: false, reason: "Geolocation unavailable on this browser" });
        return;
      }
      let settled = false;
      const done = (payload) => {
        if (settled) return;
        settled = true;
        clearTimeout(hardTimer);
        resolve(payload);
      };
      const hardTimer = setTimeout(() => {
        done({ ok: false, reason: "GPS timed out — showing Nanded location instead" });
      }, timeoutMs);
      try {
        navigator.geolocation.getCurrentPosition(
          (pos) => {
            const lat = Number(pos.coords.latitude);
            const lng = Number(pos.coords.longitude);
            const acc = Math.round(Number(pos.coords.accuracy || 0));
            const nearest = nearestTalukaAndWard(lat, lng);
            done({
              ok: true,
              lat: Number(lat.toFixed(6)),
              lng: Number(lng.toFixed(6)),
              accuracy_m: acc,
              taluka: nearest.taluka,
              locality: nearest.locality,
              source: "gps_live",
            });
          },
          (err) => {
            done({ ok: false, reason: err?.message || "Location permission denied" });
          },
          { enableHighAccuracy: false, timeout: Math.max(2000, timeoutMs - 500), maximumAge: 60000 }
        );
      } catch {
        done({ ok: false, reason: "Location request blocked" });
      }
    });
  }

  function normalizePinPayload(raw) {
    const obj = raw && typeof raw === "object" ? raw : {};
    const tal = String(obj.taluka || obj.broad_location_taluka || "Nanded").trim() || "Nanded";
    const loc = obj.locality === "PROTECTED" || obj.broad_location_locality === "PROTECTED"
      ? ""
      : String(obj.locality || obj.broad_location_locality || "").trim();
    const numLat = Number(obj.lat ?? obj.latitude);
    const numLng = Number(obj.lng ?? obj.longitude);
    if (Number.isFinite(numLat) && Number.isFinite(numLng) && Math.abs(numLat) <= 90 && Math.abs(numLng) <= 180 && (numLat !== 0 || numLng !== 0)) {
      return {
        ...obj,
        lat: Number(numLat.toFixed(6)),
        lng: Number(numLng.toFixed(6)),
        taluka: tal,
        locality: loc,
        zoom: obj.source === "gps_live" || obj.source === "map_pin" || obj.source === "geo_camera" ? 17 : 16,
      };
    }
    const resolved = resolveLocationFromText(obj.text || "", tal, loc);
    return {
      ...obj,
      lat: resolved.lat,
      lng: resolved.lng,
      taluka: resolved.taluka,
      locality: loc || resolved.locality,
      zoom: resolved.locality ? 16 : 15,
      source: obj.source || resolved.source,
    };
  }

  function sourceBadgeLabel(source) {
    const s = String(source || "").toLowerCase();
    if (s === "gps_live") return "Live GPS Pin";
    if (s === "geo_camera") return "Geo-Tagged Camera Pin";
    if (s === "map_pin") return "Marked Map Pin";
    if (s === "voice_text_auto") return "Auto-Located Area";
    return "Reference Location";
  }

  // Active singleton modal so repeated clicks never stack modals or leak Leaflet instances
  let activeModalCleanup = null;

  function openLocationModal(options = {}) {
    ensureStyles();
    if (typeof activeModalCleanup === "function") {
      try { activeModalCleanup(); } catch {}
      activeModalCleanup = null;
    }

    const mode = options.mode === "pick" ? "pick" : "view";
    const pin = normalizePinPayload(options);
    const title = options.title || (mode === "pick" ? "Pin Live Grievance Location" : `Grievance Location${pin.grievanceId ? " — " + pin.grievanceId : ""}`);
    const roleLabel = options.roleLabel || "";

    const overlay = document.createElement("div");
    overlay.id = "nn-leaflet-modal";
    overlay.className = "fixed inset-0 z-[10050] bg-black/60 backdrop-blur-sm flex items-center justify-center p-3 sm:p-5";
    overlay.setAttribute("role", "dialog");
    overlay.setAttribute("aria-modal", "true");

    const talukaOptionsHtml = Object.keys(TALUKA_COORDS)
      .map((t) => `<option value="${esc(t)}" ${t === pin.taluka ? "selected" : ""}>${esc(t)}</option>`)
      .join("");

    const gmapsUrl = `https://www.google.com/maps?q=${encodeURIComponent(`${pin.lat},${pin.lng}`)}`;

    overlay.innerHTML = `
      <div class="w-full max-w-3xl bg-surface-card text-on-surface rounded-2xl shadow-2xl border border-outline overflow-hidden flex flex-col max-h-[92vh]">
        <div class="px-4 py-3 border-b border-outline flex flex-wrap items-center justify-between gap-2 bg-surface">
          <div class="flex items-center gap-2.5 min-w-0">
            <span class="w-9 h-9 rounded-xl bg-primary-container text-on-primary-container flex items-center justify-center shrink-0">
              <span class="material-symbols-outlined text-[20px]">location_on</span>
            </span>
            <div class="min-w-0">
              <h3 class="font-headline text-title-md text-on-surface truncate">${esc(title)}</h3>
              <p id="nn-lm-sub" class="text-[12px] text-on-surface-variant font-mono truncate">${esc(pin.taluka)}${pin.locality ? " • " + esc(pin.locality) : ""} • ${pin.lat.toFixed(5)}°N, ${pin.lng.toFixed(5)}°E</p>
            </div>
          </div>
          <div class="flex items-center gap-1.5 shrink-0">
            <span id="nn-lm-badge" class="px-2.5 py-0.5 rounded-full bg-emerald-500/15 border border-emerald-500/35 text-emerald-700 dark:text-emerald-300 font-mono text-[11px]">${esc(sourceBadgeLabel(pin.source))}${roleLabel ? " • " + esc(roleLabel) : ""}</span>
            <button id="nn-lm-close" type="button" class="p-1.5 rounded-lg hover:bg-surface-variant text-on-surface-variant" aria-label="Close map">
              <span class="material-symbols-outlined text-[20px]">close</span>
            </button>
          </div>
        </div>

        <div class="px-4 py-2.5 bg-surface-card border-b border-outline flex flex-wrap items-center justify-between gap-2 text-[12px]">
          <div class="flex flex-wrap items-center gap-2">
            <button id="nn-lm-gps" type="button" class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-primary text-on-primary font-label text-label-sm hover:opacity-95">
              <span class="material-symbols-outlined text-[15px]">my_location</span>
              <span>${mode === "pick" ? "Use My Live Location" : "Show My Live GPS"}</span>
            </button>
            <button id="nn-lm-recenter" type="button" class="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-outline bg-surface text-on-surface font-label text-label-sm hover:border-primary">
              <span class="material-symbols-outlined text-[15px] text-primary">center_focus_strong</span>
              <span>Center</span>
            </button>
            ${mode === "pick" ? `<select id="nn-lm-taluka-jump" class="rounded-lg border border-outline-strong bg-surface text-on-surface text-[12px] py-1 px-2">${talukaOptionsHtml}</select>` : ""}
          </div>
          <div class="flex flex-wrap items-center gap-1.5">
            <div class="inline-flex items-center rounded-lg border border-outline bg-surface p-0.5 text-[11px] font-label">
              <button type="button" data-nn-tile-style="streets" class="px-2 py-1 rounded-md bg-primary text-on-primary">Streets</button>
              <button type="button" data-nn-tile-style="voyager" class="px-2 py-1 rounded-md text-on-surface-variant hover:text-on-surface">Roads+</button>
              <button type="button" data-nn-tile-style="satellite" class="px-2 py-1 rounded-md text-on-surface-variant hover:text-on-surface">Satellite</button>
            </div>
            <a id="nn-lm-directions" href="${gmapsUrl}" target="_blank" rel="noopener" class="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-outline bg-surface text-on-surface font-label text-label-sm hover:border-primary">
              <span class="material-symbols-outlined text-[15px] text-primary">directions</span>
              <span>Directions</span>
            </a>
          </div>
        </div>
        ${mode === "pick" ? `<div class="px-4 py-2 bg-surface border-b border-outline flex items-center gap-2"><span class="material-symbols-outlined text-[17px] text-primary shrink-0">search</span><input id="nn-lm-street-search" type="text" placeholder="Search any road, street, chowk, hospital, or landmark in Nanded (e.g. Station Road, Taroda Naka)..." class="flex-1 min-w-0 bg-transparent border-none text-[12.5px] text-on-surface focus:ring-0 focus:outline-none"><button id="nn-lm-street-go" type="button" class="px-3 py-1 rounded-md bg-primary-container text-on-primary-container font-label text-[11.5px] hover:bg-primary hover:text-on-primary shrink-0">Find Road</button></div>` : ""}

        <div class="relative w-full h-[380px] sm:h-[440px] bg-[#dce7e4]">
          <div id="nn-lm-canvas" class="w-full h-full"></div>
          <div id="nn-lm-status" class="hidden absolute bottom-3 left-3 z-[1000] px-3 py-1.5 rounded-full bg-surface-card/95 border border-outline shadow text-[11.5px] font-label text-on-surface"></div>
        </div>

        <div class="px-4 py-3 border-t border-outline bg-surface flex flex-wrap items-center justify-between gap-2">
          <span class="text-[12px] text-on-surface-variant">${mode === "pick" ? "Tap anywhere on the map or click 'Use My Live Location' to mark the exact grievance spot." : "Exact grievance location reference powered by Leaflet OpenStreetMap."}</span>
          <div class="flex items-center gap-2 ml-auto">
            <button id="nn-lm-cancel" type="button" class="px-3.5 py-2 rounded-lg border border-outline-strong bg-surface-card text-on-surface font-label text-label-sm">Close</button>
            ${mode === "pick" ? `<button id="nn-lm-confirm" type="button" class="px-4 py-2 rounded-lg bg-primary text-on-primary font-label text-label-sm shadow-sm">Confirm Location Pin</button>` : ""}
          </div>
        </div>
      </div>`;

    document.body.appendChild(overlay);

    const mapHost = overlay.querySelector("#nn-lm-canvas");
    const subEl = overlay.querySelector("#nn-lm-sub");
    const badgeEl = overlay.querySelector("#nn-lm-badge");
    const statusEl = overlay.querySelector("#nn-lm-status");
    const dirLink = overlay.querySelector("#nn-lm-directions");

    let curLat = pin.lat;
    let curLng = pin.lng;
    let curTal = pin.taluka;
    let curLoc = pin.locality;
    let curSrc = pin.source || "voice_text_auto";
    let map = null;
    let activeTileGroup = null;
    let mainMarker = null;
    let accuracyCircle = null;
    let userLiveMarker = null;

    function switchTileStyle(nextStyle) {
      if (!map) return;
      if (activeTileGroup) {
        try { map.removeLayer(activeTileGroup); } catch {}
      }
      activeTileGroup = addStreetLayerGroup(map, nextStyle);
      overlay.querySelectorAll("[data-nn-tile-style]").forEach((b) => {
        const active = b.getAttribute("data-nn-tile-style") === nextStyle;
        b.className = active
          ? "px-2 py-1 rounded-md bg-primary text-on-primary"
          : "px-2 py-1 rounded-md text-on-surface-variant hover:text-on-surface";
      });
    }

    function showToastPill(msg) {
      if (!statusEl) return;
      statusEl.textContent = msg;
      statusEl.classList.remove("hidden");
      clearTimeout(statusEl._t);
      statusEl._t = setTimeout(() => statusEl.classList.add("hidden"), 3500);
    }

    function syncReadout() {
      if (subEl) subEl.textContent = `${curTal}${curLoc ? " • " + curLoc : ""} • ${curLat.toFixed(5)}°N, ${curLng.toFixed(5)}°E`;
      if (badgeEl) badgeEl.textContent = `${sourceBadgeLabel(curSrc)}${roleLabel ? " • " + roleLabel : ""}`;
      if (dirLink) dirLink.href = `https://www.google.com/maps?q=${encodeURIComponent(`${curLat},${curLng}`)}`;
    }

    function buildPopupHtml() {
      return `<div style="min-width:170px;">
        <div style="font-weight:700;color:#0F292E;margin-bottom:2px;">${esc(pin.grievanceId || (mode === "pick" ? "Selected Grievance Spot" : "Marked Location"))}</div>
        ${pin.subtitle ? `<div style="color:#475569;margin-bottom:4px;">${esc(pin.subtitle)}</div>` : ""}
        <div style="font-size:11.5px;color:#0A8F83;font-weight:600;">${esc(curTal)}${curLoc ? " • " + esc(curLoc) : ""}</div>
        <div style="font-family:monospace;font-size:11px;color:#64748B;margin-top:2px;">${curLat.toFixed(5)}°N, ${curLng.toFixed(5)}°E</div>
      </div>`;
    }

    function moveMainPin(lat, lng, src, talOverride, locOverride, zoomTo) {
      curLat = Number(Number(lat).toFixed(6));
      curLng = Number(Number(lng).toFixed(6));
      curSrc = src || curSrc;
      const near = nearestTalukaAndWard(curLat, curLng);
      curTal = talOverride || near.taluka || curTal;
      curLoc = locOverride !== undefined ? locOverride : (near.locality || curLoc);
      syncReadout();
      if (mainMarker) {
        mainMarker.setLatLng([curLat, curLng]);
        mainMarker.bindPopup(buildPopupHtml());
      }
      if (accuracyCircle) {
        accuracyCircle.setLatLng([curLat, curLng]);
      }
      if (map && zoomTo) {
        map.setView([curLat, curLng], zoomTo, { animate: true });
      }
    }

    function cleanup() {
      document.removeEventListener("keydown", onEsc);
      if (map) {
        try { map.off(); map.remove(); } catch {}
        map = null;
      }
      overlay.remove();
      if (activeModalCleanup === cleanup) activeModalCleanup = null;
    }
    activeModalCleanup = cleanup;

    const onEsc = (e) => { if (e.key === "Escape") cleanup(); };
    document.addEventListener("keydown", onEsc);
    overlay.addEventListener("click", (e) => { if (e.target === overlay) cleanup(); });
    overlay.querySelector("#nn-lm-close")?.addEventListener("click", cleanup);
    overlay.querySelector("#nn-lm-cancel")?.addEventListener("click", cleanup);

    if (!hasLeaflet()) {
      mapHost.innerHTML = `<div class="w-full h-full flex flex-col items-center justify-center p-6 text-center gap-2 text-on-surface-variant">
        <span class="material-symbols-outlined text-[32px] text-primary">location_on</span>
        <p class="font-title text-title-md text-on-surface">${esc(curTal)}${curLoc ? " • " + esc(curLoc) : ""}</p>
        <p class="font-mono text-label-sm">${curLat.toFixed(5)}°N, ${curLng.toFixed(5)}°E</p>
      </div>`;
    } else {
      // Mount Leaflet cleanly after layout frame so container dimensions are guaranteed non-zero
      requestAnimationFrame(() => {
        if (!document.body.contains(overlay) || !mapHost) return;
        try {
          map = createLeafletMap(mapHost, {
            center: [curLat, curLng],
            zoom: pin.zoom || 16,
            zoomControl: true,
            preferCanvas: true,
            maxZoom: 19,
            minZoom: 8,
          });
          activeTileGroup = addStreetLayerGroup(map, "streets");

          const pinColor = pin.status === "Policy Held" || pin.priority === "CRITICAL" ? "#E76F51" : "#0A8F83";
          mainMarker = new window.L.Marker([curLat, curLng], {
            icon: createPinIcon(pinColor, true),
            draggable: mode === "pick",
          }).addTo(map);
          mainMarker.bindPopup(buildPopupHtml()).openPopup();

          accuracyCircle = new window.L.Circle([curLat, curLng], {
            radius: curSrc === "gps_live" || curSrc === "geo_camera" ? 90 : 280,
            color: pinColor,
            weight: 1.5,
            fillColor: pinColor,
            fillOpacity: 0.12,
          }).addTo(map);

          if (mode === "pick") {
            map.on("click", (ev) => {
              if (!ev?.latlng) return;
              moveMainPin(ev.latlng.lat, ev.latlng.lng, "map_pin", null, undefined, null);
              showToastPill(`Pin moved to ${curLat.toFixed(5)}, ${curLng.toFixed(5)}`);
            });
            mainMarker.on("dragend", () => {
              const ll = mainMarker.getLatLng();
              if (ll) {
                moveMainPin(ll.lat, ll.lng, "map_pin", null, undefined, null);
                showToastPill(`Pin dragged to ${curLat.toFixed(5)}, ${curLng.toFixed(5)}`);
              }
            });
          }

          setTimeout(() => { try { map?.invalidateSize(false); } catch {} }, 120);

          // Auto-request live GPS when requested on open (non-blocking, strict 5s timeout)
          if (options.autoLocateOnOpen) {
            overlay.querySelector("#nn-lm-gps")?.click();
          }
        } catch (err) {
          mapHost.innerHTML = `<div class="p-6 text-center text-body-md text-on-surface-variant">Map preview unavailable: ${esc(err?.message || "render error")}</div>`;
        }
      });
    }

    overlay.querySelectorAll("[data-nn-tile-style]").forEach((b) => {
      b.addEventListener("click", () => switchTileStyle(b.getAttribute("data-nn-tile-style") || "streets"));
    });

    const streetIn = overlay.querySelector("#nn-lm-street-search");
    const streetBtn = overlay.querySelector("#nn-lm-street-go");
    async function runStreetSearch() {
      const q = (streetIn?.value || "").trim();
      if (q.length < 2) return;
      showToastPill(`Searching streets for "${q}"...`);
      // Instant local check first
      const localHit = resolveLocationFromText(q, curTal, "");
      try {
        const resp = await fetch(`/api/v1/map/geocode?q=${encodeURIComponent(q)}`, { credentials: "same-origin" });
        const data = resp.ok ? await resp.json() : null;
        const first = data?.items?.[0];
        if (first && Number.isFinite(Number(first.lat)) && Number.isFinite(Number(first.lng))) {
          const shortName = String(first.display_name || q).split(",")[0].trim();
          moveMainPin(first.lat, first.lng, "map_pin", null, shortName, 17);
          showToastPill(`Found: ${shortName}`);
          return;
        }
      } catch {}
      if (localHit && localHit.source === "voice_text_auto") {
        moveMainPin(localHit.lat, localHit.lng, "map_pin", localHit.taluka, localHit.locality, 16);
        showToastPill(`Moved to ${localHit.locality || localHit.taluka}`);
      } else {
        showToastPill("Street not found — tap directly on the road on the map to pin");
      }
    }
    streetBtn?.addEventListener("click", runStreetSearch);
    streetIn?.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); runStreetSearch(); } });

    overlay.querySelector("#nn-lm-recenter")?.addEventListener("click", () => {
      if (map) map.setView([curLat, curLng], Math.max(16, map.getZoom() || 16), { animate: true });
      mainMarker?.openPopup();
    });

    overlay.querySelector("#nn-lm-taluka-jump")?.addEventListener("change", (e) => {
      const tName = e.target.value;
      const info = TALUKA_COORDS[tName];
      if (!info) return;
      moveMainPin(info.lat, info.lng, "map_pin", tName, "", 13);
      showToastPill(`Moved to ${tName} Taluka`);
    });

    overlay.querySelector("#nn-lm-gps")?.addEventListener("click", async () => {
      const btn = overlay.querySelector("#nn-lm-gps");
      if (btn) btn.disabled = true;
      showToastPill("Detecting live GPS location (max 5s)...");
      const res = await requestBrowserLiveLocation(5000);
      if (btn) btn.disabled = false;
      if (!res.ok) {
        showToastPill(res.reason || "GPS unavailable — showing selected Nanded pin");
        return;
      }
      if (mode === "pick") {
        moveMainPin(res.lat, res.lng, "gps_live", res.taluka, res.locality, 16);
        const jumpSel = overlay.querySelector("#nn-lm-taluka-jump");
        if (jumpSel && TALUKA_COORDS[res.taluka]) jumpSel.value = res.taluka;
        showToastPill(`Live GPS locked (±${res.accuracy_m || 20}m)`);
      } else if (map) {
        if (userLiveMarker) {
          userLiveMarker.setLatLng([res.lat, res.lng]);
        } else {
          userLiveMarker = new window.L.Marker([res.lat, res.lng], { icon: createUserDotIcon() })
            .addTo(map)
            .bindPopup(`<strong>Your Live Location</strong><br><span style="font-family:monospace;font-size:11px;">${res.lat.toFixed(5)}°N, ${res.lng.toFixed(5)}°E</span>`);
        }
        const bounds = new window.L.LatLngBounds([[curLat, curLng], [res.lat, res.lng]]);
        map.fitBounds(bounds, { padding: [45, 45], maxZoom: 16 });
        showToastPill(`Live GPS active (±${res.accuracy_m || 20}m)`);
      }
    });

    overlay.querySelector("#nn-lm-confirm")?.addEventListener("click", () => {
      if (typeof options.onSelect === "function") {
        options.onSelect({
          lat: curLat,
          lng: curLng,
          taluka: curTal,
          locality: curLoc,
          source: curSrc,
        });
      }
      cleanup();
    });
  }

  // Original Leaflet 2.0 Live Hotspot Map (for Officer Analytics GIS & Citizen Home Hub)
  function renderLiveHotspotMap(container, opts = {}) {
    if (!container) return null;
    ensureStyles();

    if (container._nnLeafletHotspotMap) {
      try { container._nnLeafletHotspotMap.off(); container._nnLeafletHotspotMap.remove(); } catch {}
      container._nnLeafletHotspotMap = null;
    }

    const talukaStats = opts.talukaStats || {};
    const livePins = Array.isArray(opts.livePins) ? opts.livePins : [];
    const title = opts.title || "Nanded District Live Hotspot Map (Leaflet GIS)";
    const heightCls = opts.heightClass || "h-[400px] sm:h-[460px]";
    const showInspectLink = Boolean(opts.showInspectLink);
    const showActionButton = Boolean(opts.showActionButton);

    const talukaSelectOpts = Object.keys(TALUKA_COORDS)
      .map((t) => {
        const st = talukaStats[t] || {};
        const openC = Number(st.open || 0);
        return `<option value="${esc(t)}">${esc(t)}${openC ? ` (${openC} open)` : ""}</option>`;
      })
      .join("");

    container.innerHTML = `
      <div class="rounded-2xl bg-surface-card border border-outline overflow-hidden shadow-sm flex flex-col">
        <div class="px-4 py-3 border-b border-outline bg-surface flex flex-wrap items-center justify-between gap-2.5">
          <div class="flex items-center gap-2 min-w-0">
            <span class="w-8 h-8 rounded-lg bg-primary-container text-on-primary-container flex items-center justify-center shrink-0">
              <span class="material-symbols-outlined text-[18px]">public</span>
            </span>
            <div class="min-w-0">
              <h3 class="font-headline text-title-md text-on-surface truncate">${esc(title)}</h3>
              <p class="text-[11.5px] text-on-surface-variant">Interactive Leaflet OpenStreetMap • Live 16-Taluka Hotspots &amp; Marked Grievance Pins</p>
            </div>
          </div>
          <div class="flex flex-wrap items-center gap-2">
            <select data-nn-hs-jump class="rounded-lg border border-outline-strong bg-surface-card text-on-surface text-[12px] py-1.5 px-2.5">
              <option value="">All 16 Talukas (District)</option>
              ${talukaSelectOpts}
            </select>
            <button type="button" data-nn-hs-gps class="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-primary text-on-primary font-label text-[12px] hover:opacity-95">
              <span class="material-symbols-outlined text-[15px]">my_location</span>
              <span>My Live Location</span>
            </button>
            <button type="button" data-nn-hs-reset class="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-outline bg-surface-card text-on-surface font-label text-[12px] hover:border-primary">
              <span class="material-symbols-outlined text-[15px] text-primary">zoom_out_map</span>
              <span>District</span>
            </button>
            ${showActionButton ? `<button type="button" data-nn-hs-file class="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-dark-slate text-on-dark-slate font-label text-[12px]">File Complaint Here</button>` : ""}
          </div>
        </div>
        <div class="relative w-full ${heightCls} bg-[#e8f1ef]">
          <div data-nn-hs-canvas class="w-full h-full"></div>
          <div class="absolute bottom-3 right-3 z-[900] px-3 py-1.5 rounded-xl bg-surface-card/95 border border-outline shadow text-[11px] flex items-center gap-3">
            <span class="inline-flex items-center gap-1"><span class="w-2.5 h-2.5 rounded-full bg-[#E76F51]"></span>High Hotspot</span>
            <span class="inline-flex items-center gap-1"><span class="w-2.5 h-2.5 rounded-full bg-[#D97706]"></span>Active Load</span>
            <span class="inline-flex items-center gap-1"><span class="w-2.5 h-2.5 rounded-full bg-[#0A8F83]"></span>Normal</span>
          </div>
        </div>
      </div>`;

    const canvas = container.querySelector("[data-nn-hs-canvas]");
    if (!hasLeaflet() || !canvas) {
      if (canvas) canvas.innerHTML = `<div class="w-full h-full flex items-center justify-center text-body-md text-on-surface-variant">Leaflet map assets loading...</div>`;
      return null;
    }

    let selectedTal = opts.selectedTaluka || "Nanded";
    let userDot = null;
    const map = createLeafletMap(canvas, {
      center: [19.16, 77.45],
      zoom: 9,
      zoomControl: true,
      preferCanvas: true,
      maxZoom: 18,
      minZoom: 8,
      scrollWheelZoom: false,
    });
    container._nnLeafletHotspotMap = map;
    addBaseTiles(map);

    const hotspotLayer = new window.L.LayerGroup().addTo(map);

    // 1. Plot 16 Taluka Live Hotspot Circles
    Object.entries(TALUKA_COORDS).forEach(([tName, info]) => {
      const st = talukaStats[tName] || { open: 0, resolved: 0, high_risk_count: 0, total: 0, top_category: "None" };
      const openC = Number(st.open || 0);
      const riskC = Number(st.high_risk_count || 0);
      const totalC = Number(st.total || openC + Number(st.resolved || 0));
      const color = riskC >= 2 || openC >= 5 ? "#E76F51" : openC >= 1 ? "#D97706" : "#0A8F83";
      const radiusPx = Math.min(26, Math.max(9, 9 + openC * 2.4 + riskC * 3));

      const bubble = new window.L.CircleMarker([info.lat, info.lng], {
        radius: radiusPx,
        color,
        weight: 2,
        fillColor: color,
        fillOpacity: openC > 0 ? 0.36 : 0.16,
      }).addTo(hotspotLayer);

      bubble.bindPopup(`<div style="min-width:175px;">
        <div style="font-weight:700;color:#0F292E;">${esc(tName)} Taluka (${esc(info.mr)})</div>
        <div style="font-size:12px;margin-top:3px;">Open: <strong>${openC}</strong> • Resolved: <strong>${Number(st.resolved || 0)}</strong> • Total: <strong>${totalC}</strong></div>
        <div style="font-size:11.5px;color:${riskC > 0 ? "#DC2626" : "#0A8F83"};font-weight:600;margin-top:2px;">High SLA Risk: ${riskC} • Top: ${esc(st.top_category || "None")}</div>
      </div>`);

      bubble.on("click", () => {
        selectedTal = tName;
        if (typeof opts.onSelect === "function") opts.onSelect(tName, "");
      });
    });

    // 2. Plot exact individual live grievance pins (capped to 120 for guaranteed 60 FPS, zero hang)
    livePins.slice(0, 120).forEach((p) => {
      const lat = Number(p.lat);
      const lng = Number(p.lng);
      if (!Number.isFinite(lat) || !Number.isFinite(lng)) return;
      const isHigh = String(p.priority || "").toUpperCase() === "CRITICAL" || String(p.sla_risk_label || "").toUpperCase() === "HIGH";
      const col = isHigh ? "#DC2626" : (p.status === "Resolved" || p.status === "Closed" ? "#059669" : "#0284C7");
      const m = new window.L.CircleMarker([lat, lng], {
        radius: isHigh ? 7 : 5.5,
        color: "#ffffff",
        weight: 1.8,
        fillColor: col,
        fillOpacity: 0.92,
      }).addTo(hotspotLayer);
      const linkHtml = showInspectLink && p.grievance_id
        ? `<div style="margin-top:6px;"><a href="/officer/cases/${encodeURIComponent(p.grievance_id)}" style="display:inline-block;padding:3px 9px;border-radius:6px;background:#0A8F83;color:#fff;font-weight:600;text-decoration:none;font-size:11px;">Inspect ${esc(p.grievance_id)}</a></div>`
        : "";
      m.bindPopup(`<div style="min-width:170px;">
        <div style="font-family:monospace;font-weight:700;color:#0F292E;">${esc(p.grievance_id || "Live Case")} • ${esc(p.status || "")}</div>
        <div style="font-size:12px;color:#334155;margin-top:2px;">${esc(p.category || "Civic Grievance")}</div>
        <div style="font-size:11px;color:#0A8F83;margin-top:2px;">${esc(p.taluka || "Nanded")}${p.locality ? " • " + esc(p.locality) : ""}</div>
        ${linkHtml}
      </div>`);
    });

    const jumpSel = container.querySelector("[data-nn-hs-jump]");
    jumpSel?.addEventListener("change", () => {
      const tName = jumpSel.value;
      if (!tName) {
        map.setView([19.16, 77.45], 9, { animate: true });
        return;
      }
      const info = TALUKA_COORDS[tName];
      if (info) {
        selectedTal = tName;
        map.setView([info.lat, info.lng], 13, { animate: true });
        if (typeof opts.onSelect === "function") opts.onSelect(tName, "");
      }
    });

    container.querySelector("[data-nn-hs-reset]")?.addEventListener("click", () => {
      if (jumpSel) jumpSel.value = "";
      map.setView([19.16, 77.45], 9, { animate: true });
    });

    container.querySelector("[data-nn-hs-gps]")?.addEventListener("click", async (ev) => {
      const btn = ev.currentTarget;
      btn.disabled = true;
      const res = await requestBrowserLiveLocation(5000);
      btn.disabled = false;
      if (!res.ok) return;
      selectedTal = res.taluka || selectedTal;
      if (userDot) userDot.setLatLng([res.lat, res.lng]);
      else {
        userDot = new window.L.Marker([res.lat, res.lng], { icon: createUserDotIcon() })
          .addTo(map)
          .bindPopup(`<strong>Your Live Location</strong><br>${esc(res.taluka)}${res.locality ? " • " + esc(res.locality) : ""}`);
      }
      map.setView([res.lat, res.lng], 14, { animate: true });
      userDot.openPopup();
      if (typeof opts.onSelect === "function") opts.onSelect(res.taluka, res.locality || "");
    });

    container.querySelector("[data-nn-hs-file]")?.addEventListener("click", () => {
      if (typeof opts.onAction === "function") opts.onAction(selectedTal, "");
      else location.href = `/submit?taluka=${encodeURIComponent(selectedTal)}`;
    });

    setTimeout(() => { try { map.invalidateSize(false); } catch {} }, 160);
    window.addEventListener("pagehide", () => {
      try { map.off(); map.remove(); } catch {}
    }, { once: true });

    return map;
  }

  // Uniform lightweight Map Icon button HTML (never mounts Leaflet until clicked!)
  function renderMapIconButton(payload = {}, opts = {}) {
    const pin = normalizePinPayload(payload);
    const dataAttr = esc(JSON.stringify({
      lat: pin.lat,
      lng: pin.lng,
      taluka: pin.taluka,
      locality: pin.locality,
      source: pin.source || "voice_text_auto",
      grievanceId: payload.grievanceId || payload.grievance_id || "",
      title: opts.title || payload.title || "",
      subtitle: payload.subtitle || "",
      status: payload.status || "",
      priority: payload.priority || "",
      roleLabel: opts.roleLabel || "",
    }));
    const label = opts.label || "Map";
    const compact = Boolean(opts.compact);
    const cls = opts.className || (compact
      ? "inline-flex items-center justify-center gap-1 px-2.5 py-1.5 rounded-lg border border-primary/35 bg-primary-container/80 text-on-primary-container hover:bg-primary hover:text-on-primary font-label text-[12px] transition-colors shrink-0"
      : "inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-primary/35 bg-primary-container/80 text-on-primary-container hover:bg-primary hover:text-on-primary font-label text-label-sm transition-colors shrink-0");
    return `<button type="button" data-nn-leaflet-pin="${dataAttr}" class="${cls}" title="View marked location on Leaflet live map" aria-label="View marked location on map"><span class="material-symbols-outlined text-[16px]" aria-hidden="true">location_on</span><span>${esc(label)}</span></button>`;
  }

  // Single global delegated handler for every Map Icon button across Citizen, Officer & Field Worker portals
  document.addEventListener("click", (e) => {
    const btn = e.target?.closest?.("[data-nn-leaflet-pin]");
    if (!btn) return;
    e.preventDefault();
    e.stopPropagation();
    let payload = {};
    try { payload = JSON.parse(btn.getAttribute("data-nn-leaflet-pin") || "{}"); } catch {}
    openLocationModal({ ...payload, mode: "view" });
  });

  window.NewNivaranLeaflet = {
    TALUKA_COORDS,
    LOCALITY_COORDS,
    resolveLocationFromText,
    nearestTalukaAndWard,
    requestBrowserLiveLocation,
    normalizePinPayload,
    openLocationModal,
    renderLiveHotspotMap,
    renderMapIconButton,
  };
})();
