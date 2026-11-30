/* Page logic: send an SOS, follow it, and coordinate volunteers. */
const TYPES = ["medical", "fire", "flood", "accident", "violence", "other"];
const SOS_COLOR = { open: "red", responding: "amber", resolved: "green", cancelled: "gray" };
const MAIL_COLOR = { sent: "green", failed: "red", queued: "amber", skipped: "gray" };
const REFRESH_MS = 15000;

(async () => {
  const { user, meta } = await initPage({ auth: true });
  const $ = (id) => document.getElementById(id);
  const showError = (error) => toast(error.message, "error");
  const alertId = new URLSearchParams(location.search).get("alert");
  if (alertId && /^\d+$/.test(alertId)) await detailPage(alertId);
  else await listPage();

  function alertCard(a) {
    return `
      <a class="card block hover:border-red-500" href="/features/sos/?alert=${a.id}">
        <div class="flex items-center justify-between gap-2">
          <p class="font-semibold">${esc(label(a.emergency_type))} emergency</p>
          ${badge(a.status, SOS_COLOR[a.status])}
        </div>
        <p class="text-sm">${esc(a.name)} · ${esc(a.district)}${a.location_note ? " · " + esc(a.location_note) : ""}</p>
        <p class="muted">${esc(formatDate(a.created_at))} · ${a.responder_count} responding</p>
      </a>`;
  }

  async function listPage() {
    $("list-view").classList.remove("hidden");
    const form = $("sos-form");
    const filter = $("board-filter");
    const volunteer = user.is_volunteer || user.role === "admin";
    if (volunteer) $("board-tab").classList.remove("hidden");

    fillSelect(form.elements.emergency_type, TYPES, { placeholder: "Choose" });
    fillSelect(form.elements.district, meta.districts, { selected: user.district });
    form.elements.phone.value = user.phone;
    fillSelect(filter.elements.status, ["active", "open", "responding", "resolved", "cancelled", "all"], { selected: "active" });
    fillSelect(filter.elements.emergency_type, TYPES, { placeholder: "Any type" });
    fillSelect(filter.elements.district, meta.districts, { placeholder: "All districts" });

    let picker = null;
    async function setupMap() {
      if (picker) return;
      picker = {};
      const map = await createMap($("sos-map"), meta, { onPick: (lat, lng) => picker.set(lat, lng) });
      Object.assign(picker, locationPicker({ form, map, button: $("sos-here") }));
      // Ask for the location immediately: in an emergency every step counts.
      currentPosition().then((p) => picker.set(p.lat, p.lng, true)).catch(() => {});
    }

    async function loadMine() {
      const alerts = await api("/sos", { params: { mine: true, status: "all" } });
      $("mine-list").innerHTML = alerts.map(alertCard).join("") || '<p class="empty md:col-span-2">You have not sent an SOS.</p>';
      const active = alerts.find((a) => ["open", "responding"].includes(a.status));
      $("active-banner").innerHTML = active
        ? `<a class="block rounded-xl border border-red-300 bg-red-50 p-4 font-semibold text-red-800" href="/features/sos/?alert=${active.id}">
             You have an active SOS alert. Open it to follow the response.</a>`
        : "";
    }

    async function loadBoard() {
      const alerts = await api("/sos", { params: formData(filter) });
      $("board-list").innerHTML = alerts.map(alertCard).join("") || '<p class="empty md:col-span-2">No alerts match.</p>';
    }

    onSubmit(form, async (data) => {
      if (!confirm("Send an SOS alert to the volunteers now?")) return;
      const alert = await api("/sos", { method: "POST", body: data });
      location.href = `/features/sos/?alert=${alert.id}`;
    });
    onSubmit(filter, loadBoard);

    let currentTab = "send";
    initTabs((tab) => {
      currentTab = tab;
      if (tab === "send") setupMap().catch(showError);
      if (tab === "mine") loadMine().catch(showError);
      if (tab === "board") loadBoard().catch(showError);
    });
    loadMine().catch(showError);
    setInterval(() => {
      if (currentTab === "board" && !document.hidden) loadBoard().catch(() => {});
    }, REFRESH_MS);
  }

  async function detailPage(id) {
    $("detail-view").classList.remove("hidden");
    let map = null;

    function render(a) {
      $("detail-info").innerHTML = `
        <div class="flex items-center justify-between gap-2">
          <h2 class="text-xl font-bold text-red-700">${esc(label(a.emergency_type))} emergency</h2>
          ${badge(a.status, SOS_COLOR[a.status])}
        </div>
        <p class="mt-1">${esc(a.name)}, <a class="link" href="tel:${esc(a.phone)}">${esc(a.phone)}</a></p>
        ${a.message ? `<p class="mt-1 text-sm">${esc(a.message)}</p>` : ""}
        <p class="mt-1 text-sm">${esc([a.location_note, a.district].filter(Boolean).join(", "))}</p>
        <p class="muted">Sent ${esc(formatDate(a.created_at))}${a.closed_at ? ` · closed ${esc(formatDate(a.closed_at))}` : ""}</p>
        <a class="link text-sm" target="_blank" rel="noopener" href="${directionsLink(a.latitude, a.longitude)}">Directions to the location</a>`;

      const actions = [];
      if (a.can_respond) actions.push('<button class="btn-danger" data-action="respond">I will help</button>');
      if (a.my_response === "on_the_way" && a.can_post_update) {
        actions.push('<button class="btn-primary" data-action="arrived">I have arrived</button>');
      }
      if (a.my_response && a.can_post_update) actions.push('<button class="btn-outline" data-action="withdraw">I cannot help anymore</button>');
      if (a.can_resolve) actions.push('<button class="btn-primary" data-action="resolved">Mark resolved</button>');
      if (a.can_cancel) {
        actions.push('<button class="btn-outline" data-action="notify">Notify volunteers again</button>');
        actions.push('<button class="btn-outline" data-action="cancelled">Cancel SOS</button>');
      }
      $("detail-actions").innerHTML = actions.join("");

      $("detail-responders").innerHTML = a.responders.map((r) => `
        <p class="text-sm"><b>${esc(r.name)}</b> <a class="link" href="tel:${esc(r.phone)}">${esc(r.phone)}</a>
          ${badge(r.status, r.status === "arrived" ? "green" : "amber")}</p>`).join("")
        || '<p class="muted">No volunteer has responded yet.</p>';

      $("detail-updates").innerHTML = a.updates.map((u) => `
        <li class="text-sm"><b>${esc(u.author)}:</b> ${esc(u.message)}
          <span class="muted">${esc(formatDate(u.created_at))}</span></li>`).join("")
        || '<li class="muted">No updates yet.</li>';
      $("update-form").classList.toggle("hidden", !a.can_post_update);

      $("detail-shelters").innerHTML = a.nearby_shelters.map((s) => `
        <p class="text-sm"><b>${esc(s.name)}</b> (${s.distance_km} km, ${s.available_space} free)
          <a class="link" href="tel:${esc(s.contact_phone)}">${esc(s.contact_phone)}</a>
          <a class="link" target="_blank" rel="noopener" href="${directionsLink(s.latitude, s.longitude)}">directions</a></p>`).join("")
        || '<p class="muted">No open shelter within 50 km.</p>';

      $("detail-notifications").innerHTML = a.notifications.map((n) => `
        <p class="text-sm">${esc(n.volunteer_name)} ${badge(n.status, MAIL_COLOR[n.status])}
          <span class="muted">${esc(n.detail)}</span></p>`).join("")
        || '<p class="muted">No designated volunteer was available to notify.</p>';
    }

    async function load() {
      const a = await api(`/sos/${id}`);
      render(a);
      if (!map) {
        map = await createMap($("detail-map"), meta, { center: { lat: a.latitude, lng: a.longitude }, zoom: 14 });
        map.addMarker({ lat: a.latitude, lng: a.longitude, title: "SOS location", color: "#b91c1c", zIndex: 1000,
          info: `<b>${esc(a.name)}</b><br>${esc(label(a.emergency_type))}` });
        a.nearby_shelters.forEach((s) =>
          map.addMarker({ lat: s.latitude, lng: s.longitude, title: s.name, info: `<b>${esc(s.name)}</b><br>${s.distance_km} km` }));
      }
      return a;
    }

    $("detail-actions").addEventListener("click", async (e) => {
      const button = e.target.closest("[data-action]");
      if (!button) return;
      const action = button.dataset.action;
      if (["resolved", "cancelled", "withdraw"].includes(action) && !confirm("Are you sure?")) return;
      button.disabled = true;
      const base = `/sos/${id}`;
      try {
        if (action === "respond") render(await api(`${base}/respond`, { method: "POST" }));
        else if (action === "arrived") render(await api(`${base}/respond`, { method: "PATCH", body: { status: "arrived" } }));
        else if (action === "withdraw") render(await api(`${base}/respond`, { method: "DELETE" }));
        else if (action === "notify") {
          const result = await api(`${base}/notify`, { method: "POST" });
          toast(`${result.new_volunteers} new volunteer(s), ${result.retried} retried`);
          await load();
        } else render(await api(`${base}/status`, { method: "PATCH", body: { status: action } }));
      } catch (error) {
        showError(error);
        button.disabled = false;
      }
    });

    onSubmit($("update-form"), async (data) => {
      render(await api(`/sos/${id}/updates`, { method: "POST", body: data }));
      $("update-form").reset();
    });

    try {
      await load();
    } catch (error) {
      $("detail-info").innerHTML = `<p>${esc(error.message)}</p>`;
      return;
    }
    // Keep volunteers and the sender up to date. Stops once the alert is closed.
    const timer = setInterval(async () => {
      if (document.hidden) return;
      const a = await load().catch(() => null);
      if (a && !["open", "responding"].includes(a.status)) clearInterval(timer);
    }, REFRESH_MS);
  }
})();
