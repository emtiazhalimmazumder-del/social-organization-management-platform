/* Page logic for staff: run activities and mark attendance. Admins also approve hours and manage chat rooms. */
(async () => {
  const { user } = await initPage({ auth: true });
  const $ = (id) => document.getElementById(id);
  const showError = (error) => toast(error.message, "error");
  const isAdmin = user.role === "admin";
  if (!isAdmin && !user.is_volunteer) {
    location.href = "/features/volunteering/";
    return;
  }
  document.querySelectorAll(".admin-only").forEach((el) => el.classList.toggle("hidden", !isAdmin));

  // ---------- Activities ----------
  const form = $("event-form");
  let editing = null;
  fillSelect(form.elements.category, CATEGORIES, { placeholder: "Choose" });
  const toInput = (iso) => { const d = new Date(iso); d.setMinutes(d.getMinutes() - d.getTimezoneOffset()); return d.toISOString().slice(0, 16); };
  function resetForm() {
    editing = null;
    form.reset();
    $("event-title").textContent = "Add an activity";
  }

  async function loadEvents() {
    const events = await api("/volunteering/events", { params: { when: "all" } });
    $("event-list").innerHTML = events.map((e) => `
      <div class="card" data-event="${e.id}">
        <div class="flex flex-wrap items-start justify-between gap-2">
          <div><h3 class="font-semibold">${esc(e.title)} ${badge(e.category, "blue")} ${e.status === "cancelled" ? badge("cancelled", "red") : ""}</h3>
            <p class="muted">${esc(formatDate(e.starts_at))} · ${hoursText(e.duration_hours)} · ${esc(e.venue)} · ${e.registered_count} registered${e.capacity ? " of " + e.capacity : ""}</p></div>
          <div class="flex flex-wrap gap-2">
            <button class="btn-outline btn-sm" data-people="${e.id}">${e.is_past ? "Mark attendance" : "People"}</button>
            ${isAdmin && !e.is_past && e.status === "scheduled" ? `<button class="btn-outline btn-sm" data-edit="${e.id}">Edit</button>
              <button class="btn-danger btn-sm" data-cancel-event="${e.id}">Cancel activity</button>` : ""}
          </div>
        </div>
        <div class="people mt-3" data-past="${e.is_past && e.status === "scheduled"}"></div>
      </div>`).join("") || '<p class="empty">No activities yet.</p>';
  }

  onSubmit(form, async (data) => {
    data.starts_at = new Date(data.starts_at).toISOString();
    data.capacity = data.capacity || 0;
    if (editing) await api(`/volunteering/events/${editing}`, { method: "PUT", body: data });
    else await api("/volunteering/events", { method: "POST", body: data });
    toast("Saved");
    resetForm();
    await loadEvents();
  });
  $("event-reset").addEventListener("click", resetForm);

  $("event-list").addEventListener("click", async (e) => {
    const card = e.target.closest("[data-event]");
    const target = e.target.closest("button");
    if (!card || !target) return;
    const id = card.dataset.event;
    try {
      if (target.dataset.edit) {
        const ev = await api(`/volunteering/events/${id}`);
        editing = id;
        for (const key of ["title", "description", "category", "duration_hours", "venue", "capacity", "skills_needed"]) form.elements[key].value = ev[key];
        form.elements.starts_at.value = toInput(ev.starts_at);
        $("event-title").textContent = "Edit activity";
        form.scrollIntoView({ behavior: "smooth" });
      } else if (target.dataset.cancelEvent) {
        if (!confirm("Cancel this activity? Registered volunteers will see it as cancelled.")) return;
        await api(`/volunteering/events/${id}/cancel`, { method: "POST" });
        await loadEvents();
      } else if (target.dataset.people) {
        const people = await api(`/volunteering/events/${id}/registrations`);
        const marking = card.querySelector(".people").dataset.past === "true";
        card.querySelector(".people").innerHTML = people.length ? `
          <table class="w-full text-sm"><thead><tr class="text-left text-gray-500">${marking ? "<th>Came</th>" : ""}<th>Name</th><th>Phone</th><th>E-mail</th>${marking ? "<th>Hours</th>" : ""}</tr></thead>
          <tbody>${people.map((p) => `<tr data-user="${p.user_id}">${marking ? `<td><input type="checkbox" name="came" ${p.attended ? "checked" : ""} aria-label="${esc(p.name)} came" /></td>` : ""}
            <td>${esc(p.name)}</td><td>${esc(p.phone)}</td><td>${esc(p.email)}</td>
            ${marking ? `<td><input class="input w-24" type="number" min="0.25" max="24" step="0.25" name="hours" placeholder="default" aria-label="Hours of ${esc(p.name)}" /></td>` : ""}</tr>`).join("")}</tbody></table>
          ${marking ? '<button class="btn-primary btn-sm mt-3" data-save-attendance>Save attendance and add hours</button><p class="muted mt-1">Leave hours empty to credit the length of the activity. You cannot mark yourself.</p>' : ""}`
          : '<p class="muted">Nobody has registered.</p>';
      } else if (target.hasAttribute("data-save-attendance")) {
        const attendees = [...card.querySelectorAll("tr[data-user]")].flatMap((row) => {
          if (!row.querySelector('[name="came"]').checked) return [];
          const hours = row.querySelector('[name="hours"]').value;
          return [{ user_id: Number(row.dataset.user), hours: hours === "" ? null : Number(hours) }];
        });
        await api(`/volunteering/events/${id}/attendance`, { method: "PUT", body: { attendees } });
        toast("Attendance saved. Hours were added.");
      }
    } catch (error) {
      showError(error);
    }
  });

  // ---------- Hours to approve (admin) ----------
  fillSelect($("hour-status"), [["pending", "Waiting for approval"], ["approved", "Approved"], ["rejected", "Rejected"], ["", "All"]], { selected: "pending" });
  async function loadHours() {
    const logs = await api("/volunteering/hours/review", { params: { status: $("hour-status").value } });
    $("hour-list").innerHTML = logs.map((h) => `
      <div class="card flex flex-wrap items-center justify-between gap-3">
        <div><p class="font-semibold">${esc(h.user_name || "Deleted member")} · ${hoursText(h.hours)} ${badge(h.status, HOUR_COLOR[h.status])}</p>
          <p class="text-sm">${esc(h.description)}</p><p class="muted">${esc(h.work_date)}${h.admin_note ? " · " + esc(h.admin_note) : ""}</p></div>
        ${h.status === "pending" ? `<div class="flex gap-2"><button class="btn-primary btn-sm" data-decide="approved" data-id="${h.id}">Approve</button>
          <button class="btn-danger btn-sm" data-decide="rejected" data-id="${h.id}">Reject</button></div>` : ""}
      </div>`).join("") || '<p class="empty">Nothing here.</p>';
  }
  $("hour-status").addEventListener("change", () => loadHours().catch(showError));
  $("hour-list").addEventListener("click", async (e) => {
    const button = e.target.closest("[data-decide]");
    if (!button) return;
    const body = { status: button.dataset.decide };
    if (body.status === "rejected") {
      const reason = prompt("Why is this entry rejected? The member will see this note.");
      if (!reason || !reason.trim()) return;
      body.admin_note = reason.trim();
    }
    try {
      await api(`/volunteering/hours/${button.dataset.id}`, { method: "PATCH", body });
      await loadHours();
    } catch (error) {
      showError(error);
    }
  });

  // ---------- Chat rooms (admin) ----------
  async function loadRooms() {
    const rooms = (await api("/volunteering/rooms")).filter((r) => r.kind === "group");
    $("room-list").innerHTML = rooms.map((r) => `
      <div class="card flex items-center justify-between gap-2"><div><p class="font-semibold">${esc(r.name)}</p>
        <p class="muted">${r.member_count} member(s)${r.description ? " · " + esc(r.description) : ""}</p></div>
        <button class="btn-danger btn-sm" data-delete-room="${r.id}">Delete</button></div>`).join("") || '<p class="empty md:col-span-2">No group rooms.</p>';
  }
  if (isAdmin) {
    onSubmit($("room-form"), async (data) => {
      await api("/volunteering/rooms", { method: "POST", body: data });
      $("room-form").reset();
      await loadRooms();
    });
    $("room-list").addEventListener("click", async (e) => {
      const button = e.target.closest("[data-delete-room]");
      if (!button || !confirm("Delete this room and all its messages?")) return;
      try {
        await api(`/volunteering/rooms/${button.dataset.deleteRoom}`, { method: "DELETE" });
        await loadRooms();
      } catch (error) {
        showError(error);
      }
    });
  }

  initTabs((tab) => ({ activities: loadEvents, hours: loadHours, rooms: loadRooms }[tab])().catch(showError));
})();
