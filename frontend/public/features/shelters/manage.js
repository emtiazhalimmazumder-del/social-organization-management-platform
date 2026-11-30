/* Page logic for volunteers (assistance requests) and admins (shelters and alerts). */
(async () => {
  const { user, meta } = await initPage({ auth: true });
  if (user.role !== "admin" && !user.is_volunteer) {
    location.href = "/features/shelters/";
    return;
  }
  const isAdmin = user.role === "admin";
  if (isAdmin) document.querySelectorAll("[data-admin]").forEach((t) => t.classList.remove("hidden"));

  const $ = (id) => document.getElementById(id);
  const showError = (error) => toast(error.message, "error");
  const filterForm = $("request-filter");
  const shelterForm = $("shelter-form");
  const alertForm = $("alert-form");
  const STATUSES = ["pending", "assigned", "resolved", "cancelled"];

  fillSelect(filterForm.elements.status, STATUSES, { placeholder: "All statuses" });
  fillSelect(shelterForm.elements.district, meta.districts, { placeholder: "Choose" });
  fillSelect(shelterForm.elements.status, ["open", "closed"]);
  $("types").innerHTML = DISASTERS.map((t) =>
    `<label class="flex items-center gap-1"><input type="checkbox" name="disaster_types" data-group value="${t}" /> ${label(t)}</label>`
  ).join("");
  fillSelect(alertForm.elements.disaster_type, DISASTERS, { placeholder: "Choose" });
  fillSelect(alertForm.elements.severity, ["low", "medium", "high"], { selected: "medium" });
  fillSelect(alertForm.elements.district, meta.districts, { placeholder: "Whole country" });
  alertForm.elements.expires_on.min = new Date().toLocaleDateString("en-CA");

  // ---------- Assistance requests ----------
  async function loadRequests() {
    const [requests, shelters] = await Promise.all([
      api("/assistance-requests", { params: formData(filterForm) }),
      api("/shelters"),
    ]);
    $("request-list").innerHTML = requests.length
      ? requests.map((r) => `
          <div class="card">
            ${assistanceSummary(r)}
            <p class="mt-1 text-sm">From <b>${esc(r.name)}</b>, <a class="link" href="tel:${esc(r.phone)}">${esc(r.phone)}</a>,
              <a class="link" target="_blank" rel="noopener" href="${mapsLink(r.latitude, r.longitude)}">see location</a></p>
            <form class="mt-3 grid gap-2 border-t pt-3" data-request="${r.id}">
              <select class="input" name="status" aria-label="Status">
                ${STATUSES.map((s) => `<option value="${s}" ${s === r.status ? "selected" : ""}>${label(s)}</option>`).join("")}
              </select>
              <select class="input" name="shelter_id" aria-label="Shelter">
                <option value="">No change of shelter</option>
                ${shelters.map((s) => `<option value="${s.id}" ${r.shelter?.id === s.id ? "selected" : ""}>${esc(s.name)} (${s.available_space} free)</option>`).join("")}
              </select>
              <input class="input" name="response_note" maxlength="300" placeholder="Note to the requester" value="${esc(r.response_note)}" aria-label="Note" />
              <button class="btn-primary btn-sm" type="submit">Save</button>
            </form>
          </div>`).join("")
      : '<p class="empty md:col-span-2">No assistance requests.</p>';
  }

  $("request-list").addEventListener("submit", async (e) => {
    e.preventDefault();
    const form = e.target;
    const body = formData(form);
    body.response_note = form.elements.response_note.value.trim(); // an empty note clears it
    if (body.shelter_id) body.shelter_id = Number(body.shelter_id);
    try {
      await api(`/assistance-requests/${form.dataset.request}`, { method: "PATCH", body });
      toast("Request updated");
      await loadRequests();
    } catch (error) {
      showError(error);
    }
  });

  // ---------- Shelters ----------
  let editing = null;
  let shelters = [];
  let picker = null;
  let map = null;

  function resetShelterForm() {
    editing = null;
    shelterForm.reset();
    $("shelter-title").textContent = "Add a shelter";
  }

  async function loadShelters() {
    if (!picker) {
      picker = {};
      map = await createMap($("shelter-map"), meta, { zoom: 7, onPick: (lat, lng) => picker.set(lat, lng) });
      Object.assign(picker, locationPicker({ form: shelterForm, map, button: $("shelter-here") }));
    }
    shelters = await api("/shelters");
    $("shelter-list").innerHTML = shelters.map((s) => `
      <div class="card">
        <p class="font-semibold">${esc(s.name)} ${badge(s.status, s.status === "open" ? "green" : "gray")}</p>
        <p class="muted">${esc(s.address)}, ${esc(s.district)} · ${s.occupancy}/${s.capacity} people</p>
        <div class="mt-3 flex gap-2">
          <button class="btn-outline btn-sm" data-edit="${s.id}">Edit</button>
          <button class="btn-danger btn-sm" data-delete="${s.id}">Delete</button>
        </div>
      </div>`).join("") || '<p class="empty md:col-span-2">No shelters yet.</p>';
  }

  onSubmit(shelterForm, async (data) => {
    if (!data.disaster_types.length) throw new Error("Choose at least one disaster type");
    await api(editing ? `/shelters/${editing}` : "/shelters", { method: editing ? "PUT" : "POST", body: data });
    toast("Shelter saved");
    resetShelterForm();
    await loadShelters();
  });
  $("shelter-reset").addEventListener("click", resetShelterForm);

  $("shelter-list").addEventListener("click", async (e) => {
    const edit = e.target.closest("[data-edit]");
    const remove = e.target.closest("[data-delete]");
    try {
      if (edit) {
        const s = shelters.find((x) => x.id === Number(edit.dataset.edit));
        resetShelterForm();
        editing = s.id;
        for (const name of ["name", "address", "district", "capacity", "occupancy", "contact_phone", "facilities", "status"]) {
          shelterForm.elements[name].value = s[name];
        }
        shelterForm.querySelectorAll('[name="disaster_types"]').forEach((c) => (c.checked = s.disaster_types.includes(c.value)));
        picker.set(s.latitude, s.longitude);
        map.setCenter(s.latitude, s.longitude, 14);
        $("shelter-title").textContent = `Edit: ${s.name}`;
        shelterForm.scrollIntoView({ behavior: "smooth" });
      } else if (remove && confirm("Delete this shelter?")) {
        await api(`/shelters/${remove.dataset.delete}`, { method: "DELETE" });
        resetShelterForm();
        await loadShelters();
      }
    } catch (error) {
      showError(error);
    }
  });

  // ---------- Alerts ----------
  async function loadAlerts() {
    const alerts = await api("/alerts", { params: { include_expired: true } });
    $("alert-list").innerHTML = alerts.map((a) =>
      alertCard(a, `<button class="btn-outline btn-sm mt-2" data-delete="${a.id}">Delete</button>`)
    ).join("") || '<p class="empty">No alerts published.</p>';
  }

  onSubmit(alertForm, async (data) => {
    await api("/alerts", { method: "POST", body: data });
    toast("Alert published");
    alertForm.reset();
    alertForm.elements.severity.value = "medium";
    await loadAlerts();
  });

  $("alert-list").addEventListener("click", async (e) => {
    const button = e.target.closest("[data-delete]");
    if (!button || !confirm("Delete this alert?")) return;
    try {
      await api(`/alerts/${button.dataset.delete}`, { method: "DELETE" });
      await loadAlerts();
    } catch (error) {
      showError(error);
    }
  });

  onSubmit(filterForm, loadRequests);
  initTabs((tab) => {
    const loader = { requests: loadRequests, shelters: loadShelters, alerts: loadAlerts }[tab];
    loader().catch(showError);
  });
})();
