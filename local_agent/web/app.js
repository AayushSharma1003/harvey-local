// Harvey Local — thin dashboard client. No build step.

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

const state = { companyId: null, productId: null };

const el = (id) => document.getElementById(id);
const json = (obj) => JSON.stringify(obj, null, 2);

async function refreshHealth() {
  try {
    const h = await api("/api/health");
    const ollama = h.ollama.available
      ? `<span class="ok">Ollama ✔</span> at ${h.ollama.host} · model ${h.ollama.configured_model}`
      : `<span class="bad">Ollama ✖</span> at ${h.ollama.host} — start it with <code>ollama serve</code>`;
    const rec = h.hardware.recommendation;
    const queue = Object.entries(h.queue).map(([k, v]) => `${k}=${v}`).join(" ") || "empty";
    el("health").innerHTML = `${ollama}<br>
      Hardware: ${h.hardware.profile.cpu} · ${h.hardware.profile.ram_gb}GB RAM · GPU: ${h.hardware.profile.gpu_name || "none"} ·
      recommended: <strong>${rec.model}</strong> (${rec.bucket}) — ${rec.reason}<br>
      Queue: ${queue}`;
  } catch (e) {
    el("health").textContent = "Could not reach backend: " + e.message;
  }
}

document.getElementById("company-form").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const form = Object.fromEntries(new FormData(ev.target).entries());
  const r = await api("/api/companies", { method: "POST", body: JSON.stringify(form) });
  state.companyId = r.company_id;
  state.productId = r.product_id;
  el("setup-result").innerHTML = `<pre>${json(r)}</pre>`;
});

async function runAction(action, pre) {
  if (!state.productId && action !== "reply") {
    alert("Create a company + product first.");
    return;
  }
  try {
    if (action === "business_profile") {
      pre.textContent = json(await api(`/api/companies/${state.companyId}/business_profile`, { method: "POST" }));
    } else if (action === "product_icp") {
      pre.textContent = json(await api(`/api/products/${state.productId}/icp`, { method: "POST" }));
    } else if (action === "load_sample") {
      pre.textContent = json(await api(`/api/products/${state.productId}/load_sample`, { method: "POST" }));
      await refreshProspects();
    }
  } catch (e) {
    pre.textContent = "Error: " + e.message + "\n" + json(e.detail || {});
  }
  refreshHealth();
  refreshLog();
}

document.querySelectorAll("[data-action]").forEach((btn) =>
  btn.addEventListener("click", () => {
    const action = btn.dataset.action;
    const pre = el({ business_profile: "out-business", product_icp: "out-icp", load_sample: "out-sample" }[action]);
    runAction(action, pre);
  })
);

async function refreshProspects() {
  const q = state.productId ? `?product_id=${state.productId}` : "";
  const data = await api("/api/prospects" + q);
  const tb = document.querySelector("#prospects-table tbody");
  tb.innerHTML = "";
  data.prospects.forEach((p) => {
    const signals = p.signals_json ? JSON.parse(p.signals_json) : {};
    const sTxt = (signals.signals || []).map((s) => s.code).join(", ") || "-";
    const tr = document.createElement("tr");
    const band = p.score && p.score >= 85 ? "A" : p.score >= 70 ? "B" : p.score >= 55 ? "C" : p.score ? "D" : "-";
    tr.innerHTML = `
      <td>${p.score ? Math.round(p.score) : "-"}</td>
      <td><span class="band-${band}">${band}</span></td>
      <td>${p.company_name}</td>
      <td>${p.contact_name || ""}<br><small>${p.contact_title || ""}</small></td>
      <td>${sTxt}</td>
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
        try {
          const path = {
            research: `/api/prospects/${p.id}/research`,
            signals: `/api/prospects/${p.id}/signals`,
            problem: `/api/prospects/${p.id}/problem`,
            score: `/api/prospects/${p.id}/score`,
            email: `/api/prospects/${p.id}/email`,
          }[kind];
          const body = kind === "email" ? JSON.stringify({ sender_name: "You" }) : null;
          const r = await api(path, { method: "POST", body: body });
          el("prospect-detail").textContent = json({ prospect: p.company_name, step: kind, result: r });
          refreshProspects();
          refreshLog();
        } catch (e) {
          el("prospect-detail").textContent = "Error: " + e.message + "\n" + json(e.detail || {});
        }
      })
    );
    tb.appendChild(tr);
  });
}

el("refresh-prospects").addEventListener("click", refreshProspects);
el("run-all").addEventListener("click", async () => {
  const q = state.productId ? `?product_id=${state.productId}&limit=3` : "?limit=3";
  const { prospects } = await api("/api/prospects" + q);
  for (const p of prospects) {
    try {
      await api(`/api/prospects/${p.id}/research`, { method: "POST" });
      await api(`/api/prospects/${p.id}/signals`, { method: "POST" });
      await api(`/api/prospects/${p.id}/problem`, { method: "POST" });
      await api(`/api/prospects/${p.id}/score`, { method: "POST" });
      await api(`/api/prospects/${p.id}/email`, { method: "POST", body: JSON.stringify({ sender_name: "You" }) });
    } catch (e) {
      console.error(p.company_name, e);
    }
    refreshProspects();
    refreshLog();
  }
});

document.getElementById("reply-form").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const form = Object.fromEntries(new FormData(ev.target).entries());
  const added = await api("/api/replies", { method: "POST", body: JSON.stringify(form) });
  await api(`/api/replies/${added.reply_id}/classify`, { method: "POST" });
  ev.target.reset();
  refreshReplies();
  refreshLog();
});

async function refreshReplies() {
  const { replies } = await api("/api/replies");
  const tb = document.querySelector("#replies-table tbody");
  tb.innerHTML = "";
  replies.forEach((r) => {
    const cl = r.classification_json ? JSON.parse(r.classification_json) : {};
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td>${r.sender || ""}</td>
      <td>${cl.intent || "-"}</td>
      <td>${cl.sentiment || "-"}</td>
      <td>${cl.next_action || "-"}</td>`;
    tb.appendChild(tr);
  });
}

async function refreshLog() {
  const { calls } = await api("/api/llm/log?limit=50");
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
      <td>${c.status}</td>`;
    tb.appendChild(tr);
  });
}

el("refresh-log").addEventListener("click", refreshLog);

refreshHealth();
refreshLog();
refreshReplies();
setInterval(refreshHealth, 10000);
