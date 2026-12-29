const state = {
  selectedDate: null,
};

async function api(path, options) {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const error = new Error(data.error || "Request failed");
    error.payload = data;
    error.status = response.status;
    throw error;
  }
  return data;
}

function setBanner(status, journal) {
  const banner = document.getElementById("mode-banner");
  const connection = status.connection || {};
  const live = Boolean(connection.available) && journal && journal.mode === "claude";
  banner.textContent = live ? "Written with Claude" : "Sample journal";
  banner.classList.toggle("offline", !live);
}

function renderJournal(journal) {
  document.getElementById("journal-date").textContent = journal.date || "Yesterday";
  document.getElementById("journal-title").textContent = journal.title || "Morning note";
  const body = document.getElementById("journal-body");
  body.innerHTML = "";
  String(journal.body || "")
    .split(/\n\n+/)
    .forEach((paragraph) => {
      const p = document.createElement("p");
      p.textContent = paragraph.trim();
      if (p.textContent) body.append(p);
    });
  const box = document.getElementById("citations");
  box.innerHTML = "";
  (journal.citations || []).forEach((cite) => {
    const row = document.createElement("div");
    row.className = "cite";
    const source = document.createElement("strong");
    source.textContent = `${cite.channel_label || cite.channel}, ${cite.from || "sample"}`;
    const detail = document.createElement("div");
    detail.textContent = cite.detail || "";
    row.append(source, detail);
    box.append(row);
  });
}

function renderPast(journals, selected) {
  const box = document.getElementById("past-list");
  box.innerHTML = "";
  journals.forEach((item) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = item.date === selected ? "active" : "";
    button.textContent = `${item.date}, ${item.title}`;
    button.addEventListener("click", async () => {
      const journal = await api(`/api/journal/${item.date}`);
      state.selectedDate = item.date;
      renderJournal(journal);
      renderPast(journals, item.date);
    });
    box.append(button);
  });
}

function renderCheckin(checkin) {
  const list = document.getElementById("check-list");
  list.innerHTML = "";
  (checkin.checks || []).forEach((check) => {
    const item = document.createElement("li");
    const left = document.createElement("div");
    left.innerHTML = `<strong>${check.label}</strong><div class="muted">${check.question}</div>`;
    const pill = document.createElement("span");
    pill.className = `pill ${check.status}`;
    const labels = { pending: "Waiting", asked: "Asked", replied: "Answered", missed: "Missed" };
    pill.textContent = labels[check.status] || check.status;
    item.append(left, pill);
    list.append(item);
  });
  const status = document.getElementById("checkin-status");
  if (checkin.week_ok) {
    status.textContent = "Lina answered. No note for Jordan is needed this week.";
  } else if (checkin.handover) {
    status.textContent = checkin.handover.public_status;
  } else {
    status.textContent = "Morning Note is waiting on this week's three checks.";
  }
  const box = document.getElementById("handover-box");
  if (checkin.handover) {
    box.hidden = false;
    document.getElementById("handover-status").textContent = checkin.handover.public_status;
  } else {
    box.hidden = true;
    document.getElementById("handover-note").hidden = true;
  }
}

function renderLog(entries) {
  const list = document.getElementById("agent-log");
  list.innerHTML = "";
  (entries || []).slice().reverse().forEach((entry) => {
    const item = document.createElement("li");
    const when = String(entry.at || "").replace("T", " ").replace(/\+.*/, "");
    item.textContent = `${when}. ${entry.detail}`;
    list.append(item);
  });
}

async function refresh() {
  const status = await api("/api/status");
  renderLog(status.log || []);
  const journalsPayload = await api("/api/journals");
  const journals = journalsPayload.journals || [];
  let journal;
  try {
    journal = await api("/api/journal/latest");
  } catch (error) {
    journal = { title: "No journal yet", body: "The morning note will show up here once it is written.", citations: [] };
  }
  if (!state.selectedDate) {
    state.selectedDate = journal.date;
  }
  if (state.selectedDate && state.selectedDate !== journal.date) {
    try {
      journal = await api(`/api/journal/${state.selectedDate}`);
    } catch (error) {
      state.selectedDate = journal.date;
    }
  }
  setBanner(status, journal);
  renderJournal(journal);
  renderPast(journals, state.selectedDate);
  const checkin = await api("/api/checkin");
  renderCheckin(checkin);
}

async function withButton(id, work) {
  const button = document.getElementById(id);
  button.disabled = true;
  try {
    await work();
    await refresh();
  } catch (error) {
    const note = document.getElementById("regen-note");
    note.hidden = false;
    note.textContent = error.payload?.error || error.message;
  } finally {
    button.disabled = false;
  }
}

document.getElementById("regen-btn").addEventListener("click", () => {
  withButton("regen-btn", async () => {
    await api("/api/regenerate", { method: "POST", body: "{}" });
    state.selectedDate = null;
    const note = document.getElementById("regen-note");
    note.hidden = false;
    note.textContent = "The journal was written again.";
  });
});

document.getElementById("reply-btn").addEventListener("click", () => {
  withButton("reply-btn", () => api("/api/checkin/reply", { method: "POST", body: "{}" }));
});

document.getElementById("miss-btn").addEventListener("click", () => {
  withButton("miss-btn", () => api("/api/checkin/miss", { method: "POST", body: "{}" }));
});

document.getElementById("advance-btn").addEventListener("click", () => {
  withButton("advance-btn", () =>
    api("/api/checkin/advance", { method: "POST", body: JSON.stringify({ hours: 24 }) })
  );
});

document.getElementById("reset-btn").addEventListener("click", () => {
  withButton("reset-btn", () => api("/api/checkin/reset", { method: "POST", body: "{}" }));
});

document.getElementById("unlock-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const code = document.getElementById("family-code").value;
  try {
    const opened = await api("/api/handover/unlock", {
      method: "POST",
      body: JSON.stringify({ code }),
    });
    const note = document.getElementById("handover-note");
    note.hidden = false;
    note.textContent = opened.note;
  } catch (error) {
    document.getElementById("handover-status").textContent = error.payload?.error || error.message;
  }
});

refresh().catch((error) => {
  document.getElementById("mode-banner").textContent = error.message;
});
