/* Page logic for staff: hand over copies, run events and publish results. Admins also manage materials. */
(async () => {
  const { user } = await initPage({ auth: true });
  const $ = (id) => document.getElementById(id);
  const showError = (error) => toast(error.message, "error");
  const isAdmin = user.role === "admin";
  if (!isAdmin && !user.is_volunteer) {
    location.href = "/features/learning/";
    return;
  }
  document.querySelectorAll(".admin-only").forEach((el) => el.classList.toggle("hidden", !isAdmin));

  // ---------- Copy requests ----------
  async function loadRequests() {
    const requests = await api("/learning/material-requests", { params: { status: "requested" } });
    $("request-list").innerHTML = requests.map((r) => `
      <div class="card flex flex-wrap items-center justify-between gap-3">
        <div><p class="font-semibold">${esc(r.material_title)}</p>
          <p class="muted">${esc(r.user_name)}${r.user_phone ? " · " + esc(r.user_phone) : ""} · ${esc(formatDate(r.created_at))}</p></div>
        <div class="flex gap-2"><button class="btn-primary btn-sm" data-handover="${r.id}">Handed over</button>
          <button class="btn-outline btn-sm" data-cancel="${r.id}">Cancel</button></div>
      </div>`).join("") || '<p class="empty">No copies are waiting to be collected.</p>';
  }
  $("request-list").addEventListener("click", async (e) => {
    const hand = e.target.closest("[data-handover]");
    const cancel = e.target.closest("[data-cancel]");
    const id = hand ? hand.dataset.handover : cancel && cancel.dataset.cancel;
    if (!id || (cancel && !confirm("Cancel this request and put the copy back?"))) return;
    try {
      await api(`/learning/material-requests/${id}`, { method: "PATCH", body: { status: hand ? "handed_over" : "cancelled" } });
      await loadRequests();
    } catch (error) {
      showError(error);
    }
  });

  // ---------- Events ----------
  const eventForm = $("event-form");
  let editingEvent = null;
  fillSelect(eventForm.elements.kind, KINDS, { placeholder: "Choose" });
  const toInput = (iso) => { const d = new Date(iso); d.setMinutes(d.getMinutes() - d.getTimezoneOffset()); return d.toISOString().slice(0, 16); };

  function resetEventForm() {
    editingEvent = null;
    eventForm.reset();
    $("event-title").textContent = "Add a seminar or competition";
  }
  async function loadEvents() {
    const events = await api("/learning/events", { params: { when: "all" } });
    $("event-list").innerHTML = events.map((e) => `
      <div class="card" data-event="${e.id}">
        <div class="flex flex-wrap items-start justify-between gap-2">
          <div><h3 class="font-semibold">${esc(e.title)}</h3>${eventSummary(e)}</div>
          <div class="flex flex-wrap gap-2">
            <button class="btn-outline btn-sm" data-people="${e.id}">People</button>
            ${isAdmin && !e.is_past && e.status === "scheduled" ? `<button class="btn-outline btn-sm" data-edit="${e.id}">Edit</button>
              <button class="btn-danger btn-sm" data-cancel-event="${e.id}">Cancel event</button>` : ""}
            ${isAdmin && e.kind === "competition" && e.is_past ? `<button class="btn-primary btn-sm" data-publish="${e.id}">Results</button>` : ""}
          </div>
        </div>
        <div class="people mt-3"></div>
      </div>`).join("") || '<p class="empty">No events yet.</p>';
  }

  onSubmit(eventForm, async (data) => {
    data.starts_at = new Date(data.starts_at).toISOString();
    data.capacity = data.capacity || 0;
    if (editingEvent) await api(`/learning/events/${editingEvent}`, { method: "PUT", body: data });
    else await api("/learning/events", { method: "POST", body: data });
    toast("Saved");
    resetEventForm();
    await loadEvents();
  });
  $("event-reset").addEventListener("click", resetEventForm);

  $("event-list").addEventListener("click", async (e) => {
    const card = e.target.closest("[data-event]");
    if (!card) return;
    const id = card.dataset.event;
    const target = e.target.closest("button");
    if (!target) return;
    try {
      if (target.dataset.edit) {
        const ev = await api(`/learning/events/${id}`);
        editingEvent = id;
        for (const key of ["kind", "title", "description", "venue", "capacity"]) eventForm.elements[key].value = ev[key];
        eventForm.elements.starts_at.value = toInput(ev.starts_at);
        $("event-title").textContent = "Edit event";
        eventForm.scrollIntoView({ behavior: "smooth" });
      } else if (target.dataset.cancelEvent) {
        if (!confirm("Cancel this event? Registered members will see it as cancelled.")) return;
        await api(`/learning/events/${id}/cancel`, { method: "POST" });
        await loadEvents();
      } else if (target.dataset.people || target.dataset.publish) {
        const people = await api(`/learning/events/${id}/registrations`);
        const publishing = !!target.dataset.publish;
        card.querySelector(".people").innerHTML = (people.length ? `
          <table class="w-full text-sm"><thead><tr class="text-left text-gray-500"><th>Name</th><th>Phone</th><th>E-mail</th>${publishing ? "<th>Rank</th><th>Score</th>" : "<th>Rank</th>"}</tr></thead>
          <tbody>${people.map((p) => `<tr data-user="${p.user_id}"><td>${esc(p.name)}</td><td>${esc(p.phone)}</td><td>${esc(p.email)}</td>
            ${publishing ? `<td><input class="input w-20" type="number" min="1" name="rank" value="${p.rank ?? ""}" aria-label="Rank of ${esc(p.name)}" /></td>
              <td><input class="input w-24" type="number" min="0" name="score" value="${p.score ?? ""}" aria-label="Score of ${esc(p.name)}" /></td>`
              : `<td>${p.rank ?? ""}</td>`}</tr>`).join("")}</tbody></table>
          ${publishing ? '<button class="btn-primary btn-sm mt-3" data-save-results>Publish results</button><p class="muted mt-1">Leave the rank empty for people who did not place.</p>' : ""}`
          : '<p class="muted">Nobody has registered.</p>');
      } else if (target.hasAttribute("data-save-results")) {
        const results = [...card.querySelectorAll("tr[data-user]")].flatMap((row) => {
          const rank = row.querySelector('[name="rank"]').value;
          const score = row.querySelector('[name="score"]').value;
          return rank ? [{ user_id: Number(row.dataset.user), rank: Number(rank), score: score === "" ? null : Number(score) }] : [];
        });
        if (!results.length) throw new Error("Enter at least one rank");
        await api(`/learning/events/${id}/results`, { method: "POST", body: { results } });
        toast("Results published");
        await loadEvents();
      }
    } catch (error) {
      showError(error);
    }
  });

  // ---------- Materials (admin) ----------
  const materialForm = $("material-form");
  let editingMaterial = null;
  async function loadMaterials() {
    if (!isAdmin) return;
    const materials = await api("/learning/materials", { params: { include_hidden: true } });
    $("material-list").innerHTML = materials.map((m) => `
      <div class="card">
        <div class="flex items-start justify-between gap-2"><h3 class="font-semibold">${esc(m.title)}</h3>
          <span>${badge(m.kind, m.kind === "digital" ? "blue" : "amber")} ${m.is_active ? "" : badge("hidden", "gray")}</span></div>
        <p class="muted">${esc(m.subject)} · ${esc(m.level)}${m.kind === "physical" ? ` · ${m.copies_available}/${m.copies_total} copies` : ""}</p>
        <div class="mt-2 flex gap-2"><button class="btn-outline btn-sm" data-edit-material="${m.id}">Edit</button>
          <button class="btn-danger btn-sm" data-delete-material="${m.id}">Delete</button></div>
      </div>`).join("");
    window.materialsCache = materials;
  }
  if (isAdmin) {
    fillSelect(materialForm.elements.subject, SUBJECTS, { placeholder: "Choose" });
    fillSelect(materialForm.elements.level, LEVELS, { selected: "general" });
    fillSelect(materialForm.elements.kind, [["digital", "Read online (link)"], ["physical", "Printed copies"]], { selected: "digital" });
    const syncKind = () => {
      const physical = materialForm.elements.kind.value === "physical";
      $("url-box").classList.toggle("hidden", physical);
      $("copies-box").classList.toggle("hidden", !physical);
    };
    materialForm.elements.kind.addEventListener("change", syncKind);
    const resetMaterial = () => {
      editingMaterial = null;
      materialForm.reset();
      $("material-title").textContent = "Add a material";
      syncKind();
    };
    $("material-reset").addEventListener("click", resetMaterial);
    onSubmit(materialForm, async (data) => {
      const physical = data.kind === "physical";
      if (physical) delete data.url;
      else data.copies_total = 0;
      if (editingMaterial) await api(`/learning/materials/${editingMaterial}`, { method: "PUT", body: data });
      else await api("/learning/materials", { method: "POST", body: data });
      toast("Saved");
      resetMaterial();
      await loadMaterials();
    });
    $("material-list").addEventListener("click", async (e) => {
      const edit = e.target.closest("[data-edit-material]");
      const del = e.target.closest("[data-delete-material]");
      try {
        if (edit) {
          const m = window.materialsCache.find((x) => String(x.id) === edit.dataset.editMaterial);
          editingMaterial = m.id;
          for (const key of ["title", "subject", "level", "kind", "description", "topics", "copies_total"]) materialForm.elements[key].value = m[key];
          materialForm.elements.url.value = m.url || "";
          materialForm.elements.is_active.checked = m.is_active;
          $("material-title").textContent = "Edit material";
          syncKind();
          materialForm.scrollIntoView({ behavior: "smooth" });
        } else if (del && confirm("Delete this material? Materials that were requested can only be hidden.")) {
          await api(`/learning/materials/${del.dataset.deleteMaterial}`, { method: "DELETE" });
          await loadMaterials();
        }
      } catch (error) {
        showError(error);
      }
    });
    syncKind();
  }

  initTabs((tab) => ({ requests: loadRequests, events: loadEvents, materials: loadMaterials }[tab])().catch(showError));
})();
