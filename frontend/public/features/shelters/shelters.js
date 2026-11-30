/* Page logic: shelter map, weather, alerts and assistance requests. */
(async () => {
  const { user, meta } = await initPage();
  const $ = (id) => document.getElementById(id);
  const showError = (error) => toast(error.message, "error");
  const searchForm = $("shelter-search");
  const weatherForm = $("weather-form");
  const helpForm = $("help-form");
  let origin = null; // the visitor's position, once shared
  let shelterMap = null;
  let helpPicker = null;
  let markers = new Map();

  fillSelect(searchForm.elements.district, meta.districts, { placeholder: "All districts" });
  fillSelect(searchForm.elements.disaster_type, DISASTERS, { placeholder: "Any disaster" });
  fillSelect(searchForm.elements.radius_km,
    [["5", "Within 5 km"], ["10", "Within 10 km"], ["25", "Within 25 km"], ["100", "Within 100 km"]],
    { placeholder: "Any distance" });
  searchForm.elements.radius_km.disabled = true;
  fillSelect(weatherForm.elements.district, meta.districts, { selected: user?.district || "Dhaka" });
  fillSelect(helpForm.elements.assistance_type, HELP_TYPES, { placeholder: "Choose" });
  if (user && (user.role === "admin" || user.is_volunteer)) $("manage-link").classList.remove("hidden");

  // ---------- Shelters ----------
  async function loadShelters() {
    const params = { ...formData(searchForm), ...(origin || {}) };
    const shelters = await api("/shelters", { params });
    $("shelter-list").innerHTML = shelters.length
      ? shelters.map((s) => `
          <div class="card">
            <div class="flex items-start justify-between gap-2">
              <p class="font-semibold">${esc(s.name)}</p>
              ${s.status === "closed" ? badge("closed", "gray")
                : s.available_space ? badge(`${s.available_space} places free`, "green") : badge("full", "red")}
            </div>
            <p class="muted">${esc(s.address)}, ${esc(s.district)}${s.distance_km != null ? ` · <b>${s.distance_km} km away</b>` : ""}</p>
            <p class="mt-2 flex flex-wrap gap-1">${s.disaster_types.map((t) => badge(t, "blue")).join("")}</p>
            ${s.facilities ? `<p class="mt-2 text-sm">${esc(s.facilities)}</p>` : ""}
            <p class="mt-2 flex flex-wrap gap-3 text-sm">
              <a class="link" href="tel:${esc(s.contact_phone)}">Call ${esc(s.contact_phone)}</a>
              <a class="link" target="_blank" rel="noopener" href="${directionsLink(s.latitude, s.longitude)}">Directions</a>
              <button type="button" class="link" data-show="${s.id}">Show on map</button>
            </p>
          </div>`).join("")
      : '<p class="empty">No shelters match. Try a wider search.</p>';

    shelterMap.clear();
    markers = new Map(shelters.map((s) => [String(s.id), {
      shelter: s,
      marker: shelterMap.addMarker({
        lat: s.latitude, lng: s.longitude, title: s.name,
        color: s.status === "open" && s.available_space ? "#047857" : "#6b7280",
        info: `<b>${esc(s.name)}</b><br>${esc(s.address)}<br>${s.available_space} places free<br>
               <a target="_blank" rel="noopener" href="${directionsLink(s.latitude, s.longitude)}">Directions</a>`,
      }),
    }]));
    if (origin) shelterMap.addMarker({ ...origin, title: "You are here", color: "#b91c1c", zIndex: 1000 });
    shelterMap.fit();
  }

  $("shelter-list").addEventListener("click", (e) => {
    const button = e.target.closest("[data-show]");
    if (!button) return;
    const { shelter } = markers.get(button.dataset.show);
    if (!shelterMap.ready) return window.open(mapsLink(shelter.latitude, shelter.longitude), "_blank", "noopener");
    shelterMap.setCenter(shelter.latitude, shelter.longitude, 16);
    $("shelter-map").scrollIntoView({ behavior: "smooth", block: "nearest" });
  });

  $("near-me").addEventListener("click", async () => {
    try {
      origin = await currentPosition();
      searchForm.elements.radius_km.disabled = false;
      await loadShelters();
      toast("Shelters are sorted by distance from you");
    } catch (error) {
      showError(error);
    }
  });

  // ---------- Weather and alerts ----------
  async function loadWeather(params) {
    const box = $("weather");
    box.innerHTML = '<p class="muted">Loading weather…</p>';
    try {
      const w = await api("/weather", { params });
      box.innerHTML = `
        <div class="card flex flex-wrap items-center gap-4">
          <img src="${esc(w.current.icon)}" alt="" class="h-16 w-16" />
          <div>
            <p class="font-semibold">${esc(w.location)}</p>
            <p class="text-3xl font-bold">${w.current.temp_c}°C</p>
            <p class="muted">${esc(w.current.condition)} · feels like ${w.current.feels_like_c}°C · humidity ${w.current.humidity}% · wind ${w.current.wind_kph} km/h</p>
          </div>
        </div>
        <div class="grid gap-3 sm:grid-cols-3">${w.forecast.map((d) => `
          <div class="card text-center">
            <p class="font-semibold">${esc(d.date)}</p>
            <img src="${esc(d.icon)}" alt="" class="mx-auto h-12 w-12" />
            <p class="text-sm">${esc(d.condition)}</p>
            <p class="text-sm">${d.min_temp_c}° to ${d.max_temp_c}°C</p>
            <p class="muted">Rain ${d.rain_mm} mm (${d.rain_chance}%) · wind ${d.max_wind_kph} km/h</p>
          </div>`).join("")}
        </div>
        ${w.official_alerts.map((a) => `
          <div class="rounded-xl border border-red-300 bg-red-50 p-4">
            <p class="font-semibold">Official weather alert: ${esc(a.headline)}</p>
            <p class="mt-1 text-sm">${esc(a.description)}</p>
          </div>`).join("")}
        <h2 class="section-title">Preparedness advice</h2>
        ${w.advice.map((a) => `
          <div class="rounded-xl border p-4 ${SEVERITY_BOX[a.level]}">
            <p class="font-semibold">${esc(a.title)}</p>
            <ul class="mt-1 list-disc pl-5 text-sm">${a.tips.map((t) => `<li>${esc(t)}</li>`).join("")}</ul>
          </div>`).join("")}`;
    } catch (error) {
      box.innerHTML = `<p class="empty">${esc(error.message)}</p>`;
    }
  }

  async function loadAlerts() {
    const alerts = await api("/alerts", { params: { district: weatherForm.elements.district.value } });
    $("alert-list").innerHTML = alerts.length
      ? alerts.map((a) => alertCard(a)).join("")
      : '<p class="empty">No active alerts for this district.</p>';
  }

  onSubmit(weatherForm, async (data) => {
    await Promise.all([loadWeather(data), loadAlerts()]);
  });
  $("weather-here").addEventListener("click", async () => {
    try {
      await loadWeather(await currentPosition());
    } catch (error) {
      showError(error);
    }
  });

  // High-severity alerts for the member's district are shown at the top of the page.
  api("/alerts", { params: { district: user?.district, severity: "high" } })
    .then((alerts) => ($("urgent").innerHTML = alerts.slice(0, 3).map((a) => alertCard(a)).join("")))
    .catch(showError);

  // ---------- Request help ----------
  async function setupHelp() {
    if (!user) return $("help-login").classList.remove("hidden");
    if (helpPicker) return;
    helpForm.classList.remove("hidden");
    helpForm.elements.name.value = user.name;
    helpForm.elements.phone.value = user.phone;
    // The map is created only now, because a map cannot be drawn inside a hidden element.
    helpPicker = {};
    const map = await createMap($("help-map"), meta, { onPick: (lat, lng) => helpPicker.set(lat, lng) });
    Object.assign(helpPicker, locationPicker({ form: helpForm, map, button: $("help-here") }));
  }

  onSubmit(helpForm, async (data) => {
    const r = await api("/assistance-requests", { method: "POST", body: data });
    toast(r.shelter ? `Request sent. Nearest shelter: ${r.shelter.name}` : "Request sent. Volunteers can now see it.");
    helpForm.elements.description.value = "";
    location.hash = "mine";
    showTab("mine");
  });

  // ---------- My requests ----------
  async function loadMine() {
    if (!user) {
      $("mine-list").innerHTML = '<p class="empty"><a class="link" href="/login.html?next=/features/shelters/%23mine">Log in</a> to see your requests.</p>';
      return;
    }
    const requests = await api("/assistance-requests", { params: { mine: true } });
    $("mine-list").innerHTML = requests.length
      ? requests.map((r) => `
          <div class="card">${assistanceSummary(r)}
            ${["pending", "assigned"].includes(r.status)
              ? `<button class="btn-outline btn-sm mt-3" data-cancel="${r.id}">Cancel request</button>` : ""}
          </div>`).join("")
      : '<p class="empty">You have not requested assistance.</p>';
  }

  $("mine-list").addEventListener("click", async (e) => {
    const button = e.target.closest("[data-cancel]");
    if (!button || !confirm("Cancel this assistance request?")) return;
    try {
      await api(`/assistance-requests/${button.dataset.cancel}`, { method: "PATCH", body: { status: "cancelled" } });
      await loadMine();
    } catch (error) {
      showError(error);
    }
  });

  onSubmit(searchForm, loadShelters);
  shelterMap = await createMap($("shelter-map"), meta, { zoom: 7 });
  let weatherShown = false;
  const showTab = initTabs((tab) => {
    if (tab === "shelters") loadShelters().catch(showError);
    if (tab === "weather" && !weatherShown) {
      weatherShown = true;
      weatherForm.requestSubmit();
    }
    if (tab === "help") setupHelp().catch(showError);
    if (tab === "mine") loadMine().catch(showError);
  });
})();
