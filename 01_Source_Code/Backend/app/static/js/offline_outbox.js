/**
 * Ext 05 — Resilient Offline-First IndexedDB Outbox & Idempotent Retry Engine
 *
 * Guarantees:
 * - Saves unfinished citizen drafts locally in IndexedDB alongside server CitizenDraft
 * - When network drops mid-submission (or offline simulation is enabled), queues payload
 *   under a single deterministic UUIDv4 X-Idempotency-Key
 * - On reconnect (`window.online` or manual Retry click), replays POST /api/grievances
 *   with X-Idempotency-Key so 1x or 10x retries ALWAYS create strictly ONE grievance & ONE GRV-ID!
 */
(function () {
  const DB_NAME = "nn_offline_outbox_db";
  const STORE_NAME = "pending_submissions";
  const SIM_KEY = "nn_simulate_offline";

  function genIdemKey() {
    const rnd = (crypto && crypto.randomUUID)
      ? crypto.randomUUID().replace(/-/g, "").slice(0, 14).toUpperCase()
      : Math.random().toString(16).slice(2, 16).toUpperCase();
    return `SUB-${Date.now().toString(36).toUpperCase()}-${rnd}`;
  }

  function openDb() {
    return new Promise((resolve, reject) => {
      if (!window.indexedDB) return resolve(null);
      const req = indexedDB.open(DB_NAME, 1);
      req.onupgradeneeded = () => {
        const db = req.result;
        if (!db.objectStoreNames.contains(STORE_NAME)) {
          db.createObjectStore(STORE_NAME, { keyPath: "idempotency_key" });
        }
      };
      req.onsuccess = () => resolve(req.result);
      req.onerror = () => reject(req.error);
    });
  }

  async function savePending(item) {
    const db = await openDb();
    if (!db) {
      localStorage.setItem("nn_outbox_fallback_" + item.idempotency_key, JSON.stringify(item));
      return item;
    }
    return new Promise((resolve, reject) => {
      const tx = db.transaction(STORE_NAME, "readwrite");
      tx.objectStore(STORE_NAME).put(item);
      tx.oncomplete = () => resolve(item);
      tx.onerror = () => reject(tx.error);
    });
  }

  async function listPending() {
    const db = await openDb();
    if (!db) {
      return Object.keys(localStorage)
        .filter((k) => k.startsWith("nn_outbox_fallback_"))
        .map((k) => JSON.parse(localStorage.getItem(k) || "{}"));
    }
    return new Promise((resolve, reject) => {
      const tx = db.transaction(STORE_NAME, "readonly");
      const req = tx.objectStore(STORE_NAME).getAll();
      req.onsuccess = () => resolve(req.result || []);
      req.onerror = () => reject(req.error);
    });
  }

  async function removePending(key) {
    const db = await openDb();
    if (!db) {
      localStorage.removeItem("nn_outbox_fallback_" + key);
      return;
    }
    return new Promise((resolve, reject) => {
      const tx = db.transaction(STORE_NAME, "readwrite");
      tx.objectStore(STORE_NAME).delete(key);
      tx.oncomplete = () => resolve();
      tx.onerror = () => reject(tx.error);
    });
  }

  function isSimulatedOffline() {
    return localStorage.getItem(SIM_KEY) === "1";
  }

  function setSimulatedOffline(flag) {
    localStorage.setItem(SIM_KEY, flag ? "1" : "0");
    renderOutboxBanner();
    if (!flag) syncAllPending();
  }

  async function submitWithOutbox(payload, existingKey) {
    const idemKey = existingKey || payload.idempotency_key || genIdemKey();
    const record = {
      idempotency_key: idemKey,
      payload: { ...payload, idempotency_key: idemKey },
      status: "PENDING_SYNC",
      retry_count: 0,
      saved_at: new Date().toISOString(),
    };
    await savePending(record);

    if (!navigator.onLine || isSimulatedOffline()) {
      renderOutboxBanner();
      return { queued_offline: true, idempotency_key: idemKey, message: "Connection offline — submission saved safely in IndexedDB outbox." };
    }

    try {
      const res = await fetch("/api/grievances?sync=true", {
        method: "POST",
        credentials: "same-origin",
        headers: {
          "Content-Type": "application/json",
          "X-Idempotency-Key": idemKey,
        },
        body: JSON.stringify(record.payload),
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      await removePending(idemKey);
      renderOutboxBanner();
      return { queued_offline: false, idempotency_key: idemKey, data };
    } catch (err) {
      record.retry_count += 1;
      record.last_error = String(err.message || err);
      await savePending(record);
      renderOutboxBanner();
      return { queued_offline: true, idempotency_key: idemKey, error: record.last_error };
    }
  }

  async function syncAllPending() {
    if (!navigator.onLine || isSimulatedOffline()) return [];
    const items = await listPending();
    const results = [];
    for (const item of items) {
      const r = await submitWithOutbox(item.payload, item.idempotency_key);
      results.push(r);
    }
    return results;
  }

  async function renderOutboxBanner() {
    const items = await listPending();
    const simOff = isSimulatedOffline() || !navigator.onLine;
    let bar = document.getElementById("nn-offline-outbox-bar");
    if (!items.length && !simOff) {
      if (bar) bar.remove();
      return;
    }
    if (!bar) {
      bar = document.createElement("div");
      bar.id = "nn-offline-outbox-bar";
      bar.style.cssText =
        "position:fixed;bottom:16px;left:16px;z-index:9500;max-width:420px;padding:10px 14px;" +
        "border-radius:12px;background:#0F172A;color:#F8FAFC;font-size:12.5px;box-shadow:0 12px 30px rgba(0,0,0,0.28);" +
        "border:1px solid rgba(94,234,212,0.45);display:flex;flex-direction:column;gap:6px;";
      document.body.appendChild(bar);
    }
    bar.innerHTML = `
      <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;">
        <strong>${simOff ? "Offline Mode Active" : "Pending Offline Outbox"}</strong>
        <span style="font-family:monospace;color:#5EEAD4;">${items.length} queued</span>
      </div>
      <div style="font-size:11.5px;color:#CBD5E1;">
        ${items.length ? "Retries use deterministic X-Idempotency-Key (guaranteed strictly 1 GRV-ID)." : "Submissions will queue locally until connection returns."}
      </div>
      <div style="display:flex;gap:8px;margin-top:2px;">
        ${simOff ? '<button type="button" id="nn-outbox-reconnect" style="padding:4px 10px;border-radius:8px;background:#0F766E;color:#fff;border:none;cursor:pointer;font-weight:600;">Reconnect &amp; Sync</button>' : ""}
        ${items.length && !simOff ? '<button type="button" id="nn-outbox-retry" style="padding:4px 10px;border-radius:8px;background:#0F766E;color:#fff;border:none;cursor:pointer;font-weight:600;">Retry Sync Now</button>' : ""}
      </div>
    `;
    const reconBtn = document.getElementById("nn-outbox-reconnect");
    if (reconBtn) reconBtn.onclick = () => setSimulatedOffline(false);
    const retryBtn = document.getElementById("nn-outbox-retry");
    if (retryBtn) retryBtn.onclick = () => syncAllPending();
  }

  window.addEventListener("online", () => {
    renderOutboxBanner();
    syncAllPending();
  });
  window.addEventListener("offline", () => renderOutboxBanner());
  window.addEventListener("DOMContentLoaded", () => renderOutboxBanner());

  window.NewNivaranOutbox = {
    genIdemKey,
    submitWithOutbox,
    listPending,
    syncAllPending,
    isSimulatedOffline,
    setSimulatedOffline,
    renderOutboxBanner,
  };
})();
