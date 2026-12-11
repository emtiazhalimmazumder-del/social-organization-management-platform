/* Page logic: activities, suggestions, my hours, group chat and the leaderboard. */
(async () => {
  const { user } = await initPage();
  const $ = (id) => document.getElementById(id);
  const showError = (error) => toast(error.message, "error");
  const loginNote = (box, tab) => {
    box.innerHTML = `<a class="link" href="/login.html?next=${encodeURIComponent(location.pathname + "#" + tab)}">Log in</a> to use this.`;
    box.classList.remove("hidden");
  };
  if (user && (user.role === "admin" || user.is_volunteer)) $("manage-link").classList.remove("hidden");

  // ---------- Activities ----------
  const filters = $("activity-filters");
  fillSelect(filters.elements.when, [["upcoming", "Upcoming"], ["past", "Past"], ["all", "All"]], { selected: "upcoming" });
  fillSelect(filters.elements.category, CATEGORIES, { placeholder: "All categories" });

  async function loadActivities() {
    const events = await api("/volunteering/events", { params: formData(filters) });
    $("activity-list").innerHTML = events.map((e) => activityCard(e, user)).join("")
      || '<p class="empty sm:col-span-2 lg:col-span-3">No activities here yet.</p>';
  }
  async function registerClick(e, reload) {
    const reg = e.target.closest("[data-register]");
    const unreg = e.target.closest("[data-unregister]");
    if (!reg && !unreg) return;
    try {
      if (reg) {
        await api(`/volunteering/events/${reg.dataset.register}/register`, { method: "POST" });
        toast("You are registered. A chat room for this activity is now open.");
      } else {
        await api(`/volunteering/events/${unreg.dataset.unregister}/register`, { method: "DELETE" });
        toast("Registration cancelled");
      }
      await reload();
    } catch (error) {
      showError(error);
    }
  }
  $("activity-list").addEventListener("click", (e) => registerClick(e, loadActivities));
  onSubmit(filters, loadActivities);

  // ---------- For you ----------
  const profileForm = $("profile-form");
  async function loadForYou() {
    if (!user) return loginNote($("foryou-login"), "foryou");
    $("foryou-body").classList.remove("hidden");
    const profile = await api("/volunteering/profile");
    for (const key of ["interests", "skills", "availability"]) profileForm.elements[key].value = profile[key];
  }
  onSubmit(profileForm, async (data) => {
    const body = { interests: data.interests || "", skills: data.skills || "", availability: data.availability || "" };
    await api("/volunteering/profile", { method: "PUT", body });
    toast("Profile saved");
  });
  $("suggest").addEventListener("click", async (event) => {
    event.target.disabled = true;
    try {
      const r = await api("/volunteering/recommendations", { method: "POST" });
      $("suggestions").innerHTML = (r.note ? `<p class="rounded-lg bg-amber-50 p-3 text-sm sm:col-span-2">${esc(r.note)}</p>` : "")
        + r.items.map((i) => activityCard(i.event, user, { reason: i.reason })).join("")
        + (r.items.length && r.ai_used ? '<p class="muted sm:col-span-2">Suggested by Groq AI. AI can make mistakes.</p>' : "");
    } catch (error) {
      showError(error);
    } finally {
      event.target.disabled = false;
    }
  });
  $("suggestions").addEventListener("click", (e) => registerClick(e, () => $("suggest").click()));

  // ---------- My hours ----------
  const hourForm = $("hour-form");
  hourForm.elements.work_date.max = new Date().toLocaleDateString("en-CA");
  hourForm.elements.work_date.value = hourForm.elements.work_date.max;
  async function loadHours() {
    if (!user) return loginNote($("hours-login"), "hours");
    $("hours-body").classList.remove("hidden");
    const [summary, logs] = await Promise.all([api("/volunteering/hours/summary"), api("/volunteering/hours")]);
    $("hour-summary").innerHTML = [["Approved hours", hoursText(summary.approved_hours)], ["This month", hoursText(summary.this_month_hours)],
      ["Activities attended", summary.events_attended], ["Waiting for approval", hoursText(summary.pending_hours)]]
      .map(([k, v]) => `<div class="card"><p class="muted">${k}</p><p class="text-2xl font-bold text-emerald-800">${esc(v)}</p></div>`).join("");
    $("hour-list").innerHTML = logs.map((h) => `
      <div class="card flex flex-wrap items-center justify-between gap-2">
        <div><p class="font-semibold">${hoursText(h.hours)} ${badge(h.status, HOUR_COLOR[h.status])} ${h.source === "attendance" ? badge("from activity", "blue") : ""}</p>
          <p class="text-sm">${esc(h.description)}</p>
          <p class="muted">${esc(h.work_date)}${h.admin_note ? " · Note from admin: " + esc(h.admin_note) : ""}</p></div>
        ${h.source === "manual" && h.status === "pending" ? `<button class="btn-outline btn-sm" data-remove="${h.id}">Remove</button>` : ""}
      </div>`).join("") || '<p class="empty">No hours yet.</p>';
  }
  onSubmit(hourForm, async (data) => {
    await api("/volunteering/hours", { method: "POST", body: data });
    toast("Submitted. An admin will review it.");
    hourForm.elements.hours.value = "";
    hourForm.elements.description.value = "";
    await loadHours();
  });
  $("hour-list").addEventListener("click", async (e) => {
    const button = e.target.closest("[data-remove]");
    if (!button) return;
    try {
      await api(`/volunteering/hours/${button.dataset.remove}`, { method: "DELETE" });
      await loadHours();
    } catch (error) {
      showError(error);
    }
  });

  // ---------- Chat ----------
  let room = null;
  let lastId = 0;
  const messages = $("messages");
  const messageLine = (m) => `
    <div class="flex ${m.mine ? "justify-end" : ""}" data-message="${m.id}">
      <div class="max-w-[85%] rounded-lg px-3 py-2 text-sm ${m.mine ? "bg-emerald-100" : "bg-gray-100"}">
        <p class="text-xs text-gray-500">${esc(m.user_name)} · ${esc(formatDate(m.created_at))}
          ${m.mine || (user && user.role === "admin") ? `<button class="ml-1 text-red-700 underline" data-delete-message="${m.id}">delete</button>` : ""}</p>
        <p class="break-words">${esc(m.body).replace(/\n/g, "<br>")}</p>
      </div>
    </div>`;
  function append(list) {
    if (!list.length) return;
    const nearBottom = messages.scrollHeight - messages.scrollTop - messages.clientHeight < 80;
    messages.insertAdjacentHTML("beforeend", list.map(messageLine).join(""));
    lastId = list[list.length - 1].id;
    if (nearBottom) messages.scrollTop = messages.scrollHeight;
  }

  async function loadRooms(openId) {
    if (!user) return loginNote($("chat-login"), "chat");
    $("chat-body").classList.remove("hidden");
    const rooms = await api("/volunteering/rooms");
    $("room-list").innerHTML = rooms.map((r) => `
      <button class="block w-full rounded-lg border p-2 text-left hover:bg-emerald-50 ${room && room.id === r.id ? "border-emerald-600 bg-emerald-50" : "border-gray-200"}" data-room="${r.id}">
        <span class="font-medium">${esc(r.name)}</span><br>
        <span class="muted">${r.kind === "event" ? "Activity chat" : "Group"} · ${r.member_count} member(s)${r.is_member ? "" : " · not joined"}</span>
      </button>`).join("") || '<p class="muted">No rooms yet.</p>';
    window.roomCache = rooms;
    if (openId) await openRoom(openId);
  }

  async function openRoom(id) {
    const info = (window.roomCache || []).find((r) => r.id === Number(id));
    if (!info) return;
    room = info;
    lastId = 0;
    messages.innerHTML = "";
    $("room-title").textContent = info.name;
    $("room-desc").textContent = info.description;
    const action = $("room-action");
    action.classList.toggle("hidden", info.kind !== "group");
    action.textContent = info.is_member ? "Leave room" : "Join room";
    $("message-form").classList.toggle("hidden", !info.is_member);
    $("room-hint").textContent = info.is_member ? "" : info.kind === "group" ? "Join the room to read and write messages." : "You are viewing this room as an admin.";
    document.querySelectorAll("[data-room]").forEach((b) => b.classList.toggle("bg-emerald-50", Number(b.dataset.room) === info.id));
    if (!info.is_member && info.kind === "group") return;
    append(await api(`/volunteering/rooms/${info.id}/messages`));
    messages.scrollTop = messages.scrollHeight;
  }

  $("room-list").addEventListener("click", (e) => {
    const button = e.target.closest("[data-room]");
    if (button) openRoom(button.dataset.room).catch(showError);
  });
  $("room-action").addEventListener("click", async () => {
    try {
      await api(`/volunteering/rooms/${room.id}/${room.is_member ? "leave" : "join"}`, { method: "POST" });
      await loadRooms(room.id);
    } catch (error) {
      showError(error);
    }
  });
  onSubmit($("message-form"), async (data) => {
    const sent = await api(`/volunteering/rooms/${room.id}/messages`, { method: "POST", body: { body: data.body } });
    $("message-form").elements.body.value = "";
    append([sent]);
    messages.scrollTop = messages.scrollHeight;
  });
  messages.addEventListener("click", async (e) => {
    const button = e.target.closest("[data-delete-message]");
    if (!button || !confirm("Delete this message?")) return;
    try {
      await api(`/volunteering/messages/${button.dataset.deleteMessage}`, { method: "DELETE" });
      button.closest("[data-message]").remove();
    } catch (error) {
      showError(error);
    }
  });
  // New messages are fetched every few seconds while the chat is open and the page is in view.
  setInterval(async () => {
    if (!room || document.hidden || $("chat-body").classList.contains("hidden")
        || document.querySelector('[data-panel="chat"]').classList.contains("hidden")) return;
    if (!room.is_member && room.kind === "group") return;
    try {
      append(await api(`/volunteering/rooms/${room.id}/messages`, { params: { after: lastId } }));
    } catch { /* a short network problem: try again next time */ }
  }, 4000);

  // ---------- Top volunteers ----------
  async function loadLeaders() {
    if (!user) return loginNote($("leaders-login"), "leaders");
    const rows = await api("/volunteering/leaderboard");
    $("leader-list").classList.remove("hidden");
    $("leader-list").innerHTML = rows.length ? `<ol class="space-y-2">${rows.map((r) => `
      <li class="flex items-center justify-between gap-2 ${r.is_me ? "font-semibold text-emerald-800" : ""}">
        <span>${r.rank}. ${esc(r.name)}${r.is_me ? " (you)" : ""}</span><span>${hoursText(r.hours)} · ${r.events} activities</span></li>`).join("")}</ol>`
      : '<p class="muted">Nobody has approved hours yet.</p>';
  }

  const params = new URLSearchParams(location.search);
  initTabs((tab) => {
    const load = { activities: loadActivities, foryou: loadForYou, hours: loadHours, chat: () => loadRooms(params.get("room")), leaders: loadLeaders }[tab];
    load().catch(showError);
  });
})();
