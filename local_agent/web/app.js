// Harvey Local — single-page dashboard. No build step.

const api = async (path, opts = {}) => {
  const r = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...opts,
  });
  if (!r.ok) {
    const detail = await r.json().catch(() => ({ error: r.statusText }));
    throw Object.assign(new Error(r.statusText), { detail, status: r.status });
  }
  return r.json();
};

const el = (id) => document.getElementById(id);
const json = (obj) => JSON.stringify(obj, null, 2);

const state = {
  companyId: null,
  productId: null,
  health: null,
  autoRefresh: true,
};

/* ---------- step badges ---------- */

function setBadge(id, label, cls) {
  const b = el(id);
  if (!b) return;
  b.textContent = label;
  b.className = "step-badge";
  if (cls) b.classList.add(cls);
  // If any step is done, also mark the sidebar entry done.
  const stepNum = id.replace("badge-", "");
  const map = {
    setup: 1, profile: 2, icp: 3, prospects: 4, pipeline: 5, replies: 6, log: 7,
  };
  const liNum = map[stepNum];
  if (liNum) {
    const li = document.querySelector(`.steps li[data-step="${liNum}"]`);
    if (!li) return;
    li.classList.toggle("done", cls === "done");
  }
}

/* ---------- health ---------- */

function setPill(id, state, label) {
  const p = el(id);
  if (!p) return;
  p.className = "pill pill-" + state;
  p.querySelector(".pill-label").textContent = label;
}

async function refreshHealth() {
  try {
    const h = await api("/api/health");
    state.health = h;

    if (h.ollama.available) {
      setPill("pill-ollama", "ok", `Ollama · ${h.ollama.configured_model}`);
    } else {
      setPill("pill-ollama", "bad", "Ollama offline");
    }

    if (h.embeddings.name === "sentence-transformers") {
      setPill("pill-embed", "ok", `Embeddings · MiniLM (dim ${h.embeddings.dim})`);
    } else {
      setPill("pill-embed", "warn", "Embeddings · overlap fallback");
    }

    const q = h.queue || {};
    const queued = q.queued || 0;
    const failed = q.failed || 0;
    if (queued === 0 && failed === 0) {
      setPill("pill-queue", "ok", "Queue · empty");
    } else {
      setPill("pill-queue", failed ? "bad" : "warn",
        `Queue · ${queued} queued${failed ? `, ${failed} failed` : ""}`);
    }

    const prof = h.hardware.profile;
    const rec = h.hardware.recommendation;
    el("hw-summary").innerHTML = `
      <div>${prof.cpu_cores} cores · ${prof.ram_gb} GB RAM</div>
      <div>GPU: ${prof.gpu_name || "none"}${prof.gpu_vram_gb ? " · " + prof.gpu_vram_gb + " GB" : ""}</div>
      <div style="margin-top:6px"><strong>${rec.model}</strong> <small>(${rec.bucket})</small></div>
      <div style="font-size:0.72rem;margin-top:4px">${rec.reason}</div>
    `;
  } catch (e) {
    setPill("pill-ollama", "bad", "Backend unreachable");
    el("hw-summary").textContent = e.message;
  }
}

/* ---------- step 1 — setup ---------- */

document.getElementById("company-form").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const form = Object.fromEntries(new FormData(ev.target).entries());
  setBadge("badge-setup", "running", "running");
  try {
    const r = await api("/api/companies", { method: "POST", body: JSON.stringify(form) });
    state.companyId = r.company_id;
    state.productId = r.product_id;
    el("out-setup").textContent = json(r);
    setBadge("badge-setup", "done", "done");
  } catch (e) {
    el("out-setup").textContent = "Error: " + e.message + "\n" + json(e.detail || {});
    setBadge("badge-setup", "failed", "failed");
  }
});

/* ---------- step 2/3 — profile + ICP ---------- */

document.querySelectorAll("[data-action]").forEach((btn) =>
  btn.addEventListener("click", async () => {
    const action = btn.dataset.action;
    const map = {
      business_profile: { out: "out-business", badge: "badge-profile",
                          path: () => `/api/companies/${state.companyId}/business_profile`, needs: "company" },
      product_icp: { out: "out-icp", badge: "badge-icp",
                     path: () => `/api/products/${state.productId}/icp`, needs: "product" },
      load_sample: { out: "out-sample", badge: "badge-prospects",
                     path: () => `/api/products/${state.productId}/load_sample`, needs: "product" },
    };
    const spec = map[action];
    if (!spec) return;
    if (spec.needs === "company" && !state.companyId) return alert("Create a company + product first.");
    if (spec.needs === "product" && !state.productId) return alert("Create a company + product first.");
    const outEl = el(spec.out);
    outEl.textContent = "Running…";
    setBadge(spec.badge, "running", "running");
    try {
      outEl.textContent = json(await api(spec.path(), { method: "POST" }));
      setBadge(spec.badge, "done", "done");
      if (action === "load_sample") refreshProspects();
    } catch (e) {
      outEl.textContent = "Error: " + e.message + "\n" + json(e.detail || {});
      setBadge(spec.badge, "failed", "failed");
    }
    refreshHealth();
    refreshLog();
  })
);

/* ---------- step 4 — prospects ---------- */

async function refreshProspects() {
  const q = state.productId ? `?product_id=${state.productId}` : "";
  const data = await api("/api/prospects" + q);
  const tb = document.querySelector("#prospects-table tbody");
  tb.innerHTML = "";
  data.prospects.forEach((p, idx) => {
    const signals = p.signals_json ? JSON.parse(p.signals_json) : {};
    const chips = (signals.signals || []).slice(0, 4).map(
      (s) => `<span class="sig-chip">${s.code}</span>`
    ).join("");
    const band = p.score && p.score >= 85 ? "A" : p.score >= 70 ? "B" : p.score >= 55 ? "C" : p.score ? "D" : "-";
    const scoreCell = p.score ? Math.round(p.score) : "—";
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td>${idx + 1}</td>
      <td>${scoreCell}</td>
      <td><span class="band-pill band-${band}">${band}</span></td>
      <td><strong>${p.company_name}</strong><br><small style="color:var(--muted)">${p.industry || ""}</small></td>
      <td>${p.contact_name || ""}<br><small style="color:var(--muted)">${p.contact_title || ""}</small></td>
      <td>${chips || '<span style="color:var(--muted)">—</span>'}</td>
      <td>
        <button class="secondary" data-run="research">Research</button>
        <button class="secondary" data-run="signals">Signals</button>
        <button class="secondary" data-run="problem">Problem</button>
        <button class="secondary" data-run="score">Score</button>
        <button class="secondary" data-run="email">Email</button>
      </td>`;
    tr.querySelectorAll("button[data-run]").forEach((b) =>
      b.addEventListener("click", async () => {
        const kind = b.dataset.run;
        const path = {
          research: `/api/prospects/${p.id}/research`,
          signals: `/api/prospects/${p.id}/signals`,
          problem: `/api/prospects/${p.id}/problem`,
          score: `/api/prospects/${p.id}/score`,
          email: `/api/prospects/${p.id}/email`,
        }[kind];
        const body = kind === "email" ? JSON.stringify({ sender_name: "You" }) : null;
        try {
          b.disabled = true; b.textContent = "…";
          const r = await api(path, { method: "POST", body });
          el("prospect-detail").textContent = json({ prospect: p.company_name, step: kind, result: r });
          refreshProspects();
          refreshLog();
        } catch (e) {
          el("prospect-detail").textContent = "Error: " + e.message + "\n" + json(e.detail || {});
        } finally {
          b.disabled = false; b.textContent = kind.replace(/\b\w/g, (c) => c.toUpperCase());
        }
      })
    );
    tb.appendChild(tr);
  });
}

el("refresh-prospects").addEventListener("click", refreshProspects);

el("enrich-live").addEventListener("click", async () => {
  if (!state.productId) return alert("Create + load prospects first.");
  if (!confirm("Enrich up to 5 prospects by fetching their websites? This uses web_research/ and reaches out to the public internet."))
    return;
  try {
    const r = await api(`/api/web_research/enrich_product/${state.productId}?limit=5`, { method: "POST" });
    el("out-sample").textContent = json(r);
    refreshProspects();
  } catch (e) {
    el("out-sample").textContent = "Error: " + e.message + "\n" + json(e.detail || {});
  }
});

/* ---------- step 5 — run pipeline ---------- */

el("run-all").addEventListener("click", async () => {
  if (!state.productId) return alert("Create + load prospects first.");
  setBadge("badge-pipeline", "running", "running");
  const q = `?product_id=${state.productId}&limit=3`;
  const { prospects } = await api("/api/prospects" + q);
  let ok = true;
  for (const p of prospects) {
    try {
      await api(`/api/prospects/${p.id}/research`, { method: "POST" });
      await api(`/api/prospects/${p.id}/signals`, { method: "POST" });
      await api(`/api/prospects/${p.id}/problem`, { method: "POST" });
      await api(`/api/prospects/${p.id}/score`, { method: "POST" });
      await api(`/api/prospects/${p.id}/email`, { method: "POST", body: JSON.stringify({ sender_name: "You" }) });
    } catch (e) {
      ok = false;
      el("prospect-detail").textContent = "Error on " + p.company_name + ": " + e.message;
      console.error(p.company_name, e);
    }
    refreshProspects();
    refreshLog();
    refreshHealth();
  }
  setBadge("badge-pipeline", ok ? "done" : "failed", ok ? "done" : "failed");
});

el("run-one").addEventListener("click", () => {
  alert("Click any prospect action button in the table to run a single step.");
});

/* ---------- step 6 — replies ---------- */

document.getElementById("reply-form").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const form = Object.fromEntries(new FormData(ev.target).entries());
  setBadge("badge-replies", "running", "running");
  try {
    const added = await api("/api/replies", { method: "POST", body: JSON.stringify(form) });
    await api(`/api/replies/${added.reply_id}/classify`, { method: "POST" });
    ev.target.reset();
    setBadge("badge-replies", "done", "done");
  } catch (e) {
    setBadge("badge-replies", "failed", "failed");
    alert("Error: " + e.message);
  }
  refreshReplies();
  refreshLog();
});

el("load-sample-replies").addEventListener("click", async () => {
  try {
    const r = await api("/api/replies/load_samples", { method: "POST" });
    for (const id of r.ids) {
      try { await api(`/api/replies/${id}/classify`, { method: "POST" }); } catch (e) { console.error(e); }
    }
    setBadge("badge-replies", "done", "done");
    refreshReplies();
    refreshLog();
  } catch (e) {
    alert("Error: " + e.message);
  }
});

async function refreshReplies() {
  const { replies } = await api("/api/replies");
  const tb = document.querySelector("#replies-table tbody");
  tb.innerHTML = "";
  replies.forEach((r) => {
    const cl = r.classification_json ? JSON.parse(r.classification_json) : {};
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td>${r.sender || ""}<br><small style="color:var(--muted)">${r.subject || ""}</small></td>
      <td><strong>${cl.intent || "—"}</strong></td>
      <td>${cl.sentiment || "—"}</td>
      <td>${cl.next_action || "—"}</td>`;
    tb.appendChild(tr);
  });
}

/* ---------- step 7 — log ---------- */

async function refreshLog() {
  try {
    const { calls } = await api("/api/llm/log?limit=80");
    const tb = document.querySelector("#log-table tbody");
    tb.innerHTML = "";
    calls.forEach((c) => {
      const ts = new Date(c.created_at * 1000).toLocaleTimeString();
      const tr = document.createElement("tr");
      tr.innerHTML = `
        <td>${ts}</td>
        <td>${c.task}</td>
        <td>${c.model}</td>
        <td><code>${c.endpoint}</code></td>
        <td>${c.prompt_chars}</td>
        <td>${c.response_chars}</td>
        <td>${c.duration_ms} ms</td>
        <td class="status-${c.status}">${c.status}</td>`;
      tb.appendChild(tr);
    });
  } catch (e) {
    /* ignore */
  }
}

el("refresh-log").addEventListener("click", refreshLog);
el("auto-refresh").addEventListener("change", (ev) => {
  state.autoRefresh = ev.target.checked;
});

/* ---------- boot ---------- */

refreshHealth();
refreshLog();
refreshReplies();
setInterval(() => { refreshHealth(); if (state.autoRefresh) refreshLog(); }, 5000);

/* ---------- active sidebar step on scroll ---------- */

const io = new IntersectionObserver((entries) => {
  entries.forEach((entry) => {
    const id = entry.target.id;
    const num = ({ "step-setup":1,"step-profile":2,"step-icp":3,"step-prospects":4,"step-pipeline":5,"step-replies":6,"step-logs":7 })[id];
    const li = document.querySelector(`.steps li[data-step="${num}"]`);
    if (!li) return;
    if (entry.isIntersecting) {
      document.querySelectorAll(".steps li").forEach((x) => x.classList.remove("active"));
      li.classList.add("active");
    }
  });
}, { threshold: 0.4 });
document.querySelectorAll(".step").forEach((s) => io.observe(s));
