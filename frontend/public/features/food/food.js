/* Page logic: the food board, pickups, the restaurant's own listings and the impact numbers. */
(async () => {
  const { user, meta } = await initPage();
  const $ = (id) => document.getElementById(id);
  const showError = (error) => toast(error.message, "error");
  const filters = $("filters");
  const restaurantForm = $("restaurant-form");
  const listingForm = $("listing-form");
  let origin = null;
  let foodMap = null;
  let restaurant = null;
  let picker = null;
  let showTab = () => {};
  const isAdmin = user && user.role === "admin";
  if (isAdmin) $("manage-link").classList.remove("hidden");

  fillSelect(filters.elements.district, meta.districts, { placeholder: "All districts" });
  fillSelect(filters.elements.food_type, FOOD_TYPES, { placeholder: "Any food" });
  fillSelect(filters.elements.state, [["available", "Available now"], ["claimed", "Fully reserved"], ["expired", "Expired"], ["all", "All"]], { selected: "available" });
  fillSelect(restaurantForm.elements.district, meta.districts, { selected: user?.district || "Dhaka" });
  fillSelect(listingForm.elements.food_type, FOOD_TYPES, { placeholder: "Choose" });

  // ---------- Food board ----------
  async function loadBoard() {
    const listings = await api("/food/listings", { params: { ...formData(filters), ...(origin || {}) } });
    $("listing-list").innerHTML = listings.map(listingCard).join("") || '<p class="empty">No food matches right now.</p>';
    foodMap.clear();
    listings.forEach((l) => foodMap.addMarker({
      lat: l.restaurant.latitude, lng: l.restaurant.longitude, title: l.title,
      info: `<b>${esc(l.title)}</b><br>${esc(l.restaurant.name)}<br>${l.portions_available} portions left`,
    }));
    if (origin) foodMap.addMarker({ ...origin, title: "You are here", color: "#b91c1c", zIndex: 1000 });
    foodMap.fit();
  }
  onSubmit(filters, loadBoard);
  $("near-me").addEventListener("click", async () => {
    try {
      origin = await currentPosition();
      await loadBoard();
      toast("Food is sorted by distance from you");
    } catch (error) {
      showError(error);
    }
  });

  document.addEventListener("click", (event) => {
    const button = event.target.closest("[data-open]");
    if (button) openListing(button.dataset.open).catch(showError);
  });

  async function openListing(id) {
    const l = await api(`/food/listings/${id}`);
    const r = l.restaurant;
    const request = l.can_request ? `
      <form id="request-form" class="space-y-2 border-t pt-3">
        <label class="label" for="portions">How many portions can you carry?</label>
        <input class="input" id="portions" name="portions" type="number" min="1" max="${l.portions_available}" value="${Math.min(l.portions_available, 10)}" required />
        <button class="btn-danger w-full" type="submit">Request pickup</button>
        <p class="muted">The restaurant must accept your request before you collect the food.</p>
      </form>` : l.my_pickup ? `<p class="border-t pt-3 text-sm">You already have a request for this food (${esc(l.my_pickup)}). See My pickups.</p>`
      : (!user ? `<p class="border-t pt-3 text-sm"><a class="link" href="/login.html?next=${encodeURIComponent("/features/food/?listing=" + l.id)}">Log in</a> as a volunteer to request a pickup.</p>`
        : !user.is_volunteer && !l.can_manage ? '<p class="border-t pt-3 text-sm muted">Only designated volunteers can request pickups.</p>' : "");
    const manage = l.can_manage ? `
      <div class="space-y-2 border-t pt-3">
        <p class="text-sm font-medium">${l.notified_count} volunteer(s) were e-mailed about this food.</p>
        ${l.pickups.map((p) => `<p class="text-sm">${esc(p.volunteer_name)}${p.volunteer_phone ? ` (<a class="link" href="tel:${esc(p.volunteer_phone)}">${esc(p.volunteer_phone)}</a>)` : ""}:
          ${p.portions} portion(s) ${badge(p.status, PICKUP_COLOR[p.status])}</p>`).join("") || '<p class="muted">No pickup requests yet.</p>'}
        ${l.state !== "cancelled" ? `<button class="btn-outline btn-sm" data-cancel-listing="${l.id}">Cancel this listing</button>` : ""}
      </div>` : "";
    $("detail-body").innerHTML = `
      <h2 class="text-xl font-bold">${esc(l.title)}</h2>
      <p class="my-1">${badge(l.state, STATE_COLOR[l.state])} ${badge(foodTypeName(l.food_type), "gray")} ${l.minutes_left !== null ? badge(timeLeft(l.minutes_left), "blue") : ""}</p>
      ${l.description ? `<p class="text-sm">${esc(l.description)}</p>` : ""}
      <p class="mt-2 text-sm"><b>${esc(r.name)}</b> ${r.verified ? badge("verified", "blue") : ""}<br>${esc(r.address)}, ${esc(r.district)}
        ${r.phone ? `<br><a class="link" href="tel:${esc(r.phone)}">${esc(r.phone)}</a>` : "<br><span class='muted'>Log in to see the phone number</span>"}
        <br><a class="link" target="_blank" rel="noopener" href="${directionsLink(r.latitude, r.longitude)}">Directions</a></p>
      <p class="mt-2 text-sm">Ready from ${esc(formatDate(l.ready_at))}<br>Best before ${esc(formatDate(l.expires_at))}</p>
      ${l.pickup_note ? `<p class="mt-1 text-sm">Pickup: ${esc(l.pickup_note)}</p>` : ""}
      <div class="mt-3">${portionBar(l)}</div><p class="muted mt-1">${l.portions_available} of ${l.portions_total} portions left</p>
      ${request}${manage}`;
    const form = $("request-form");
    if (form) {
      onSubmit(form, async (data) => {
        await api(`/food/listings/${l.id}/pickups`, { method: "POST", body: data });
        toast("Request sent. You will be e-mailed when the restaurant answers.");
        $("detail").close();
        await Promise.all([loadBoard(), loadPickups()]);
        history.replaceState(null, "", "#pickups");
        showTab("pickups");
      });
    }
    if (!$("detail").open) $("detail").showModal();
  }

  $("detail-body").addEventListener("click", async (event) => {
    const button = event.target.closest("[data-cancel-listing]");
    if (!button || !confirm("Cancel this food listing?")) return;
    try {
      await api(`/food/listings/${button.dataset.cancelListing}/cancel`, { method: "POST" });
      $("detail").close();
      await Promise.all([loadBoard(), loadRestaurantTab()]);
    } catch (error) {
      showError(error);
    }
  });

  // ---------- Pickup cards (volunteer and restaurant side) ----------
  const ACTION_BUTTONS = {
    accepted: ["btn-primary", "Accept"], declined: ["btn-outline", "Decline"], cancelled: ["btn-outline", "Cancel"],
    picked_up: ["btn-primary", "I picked it up"], delivered: ["btn-primary", "Record delivery"], failed: ["btn-danger", "Could not deliver"],
  };

  function pickupCard(p, side) {
    const who = side === "owner" ? `Volunteer: <b>${esc(p.volunteer_name)}</b>${p.volunteer_phone ? ` · <a class="link" href="tel:${esc(p.volunteer_phone)}">${esc(p.volunteer_phone)}</a>` : ""}`
      : `${esc(p.restaurant_name)} · ${esc(p.restaurant_address)}${p.restaurant_phone ? ` · <a class="link" href="tel:${esc(p.restaurant_phone)}">${esc(p.restaurant_phone)}</a>` : ""}
         · <a class="link" target="_blank" rel="noopener" href="${directionsLink(p.restaurant_latitude, p.restaurant_longitude)}">Directions</a>`;
    const buttons = p.actions.filter((a) => side === "owner" ? ["accepted", "declined", "cancelled"].includes(a) : !["accepted", "declined"].includes(a))
      .map((a) => `<button class="${ACTION_BUTTONS[a][0]} btn-sm" data-pickup="${p.id}" data-act="${a}">${ACTION_BUTTONS[a][1]}</button>`).join("");
    return `
      <div class="card">
        <p class="font-semibold">${esc(p.listing_title)} · ${p.portions} portion(s) ${badge(p.status, PICKUP_COLOR[p.status])}</p>
        <p class="text-sm">${who}</p>
        ${pickupTimeline(p)}
        ${p.delivered_to ? `<p class="mt-1 text-sm">Delivered to ${esc(p.delivered_to)}${p.shelter_name ? ` (near ${esc(p.shelter_name)})` : ""}: ${p.people_served} people served.</p>` : ""}
        ${p.note ? `<p class="mt-1 text-sm">Note: ${esc(p.note)}</p>` : ""}
        ${["accepted", "picked_up"].includes(p.status) ? `<p class="muted mt-1">Food is good until ${esc(formatDate(p.expires_at))}</p>` : ""}
        ${buttons ? `<div class="mt-3 flex flex-wrap gap-2">${buttons}</div>` : ""}
      </div>`;
  }

  let currentPickups = [];
  async function act(button) {
    const id = Number(button.dataset.pickup);
    const status = button.dataset.act;
    const pickup = currentPickups.find((p) => p.id === id);
    const body = { status };
    if (status === "delivered") return openDelivery(pickup);
    if (status === "failed") {
      const reason = prompt("Why could the food not be delivered?");
      if (!reason || !reason.trim()) return;
      body.note = reason.trim();
    } else if (status === "declined") {
      body.note = (prompt("Reason for declining (optional):") || "").trim();
    } else if (status === "cancelled" && !confirm("Cancel this pickup?")) return;
    await api(`/food/pickups/${id}`, { method: "PATCH", body });
    toast("Updated");
    await refreshPickupViews();
  }

  async function refreshPickupViews() {
    await Promise.all([loadPickups(), loadRestaurantTab(), loadBoard()]);
  }

  ["pickup-list", "owner-requests"].forEach((id) => $(id).addEventListener("click", (event) => {
    const button = event.target.closest("[data-pickup]");
    if (button) act(button).catch(showError);
  }));

  // ---------- Delivery dialog ----------
  let deliveringId = null;
  async function openDelivery(pickup) {
    deliveringId = pickup.id;
    $("deliver-form").reset();
    fillSelect($("shelter"), [], { placeholder: "No shelter" });
    $("deliver").showModal();
    try {
      const shelters = await api("/food/nearby-shelters", { params: { lat: pickup.restaurant_latitude, lng: pickup.restaurant_longitude } });
      fillSelect($("shelter"), shelters.map((s) => [String(s.id), `${s.name} (${s.distance_km} km from the restaurant)`]), { placeholder: "No shelter" });
    } catch { /* the shelter list is optional */ }
  }
  $("shelter").addEventListener("change", () => {
    const text = $("shelter").selectedOptions[0]?.textContent || "";
    if ($("shelter").value && !$("delivered_to").value) $("delivered_to").value = text.replace(/ \(.*\)$/, "");
  });
  onSubmit($("deliver-form"), async (data) => {
    const body = { status: "delivered", delivered_to: data.delivered_to, people_served: data.people_served, note: data.note || "" };
    if (data.shelter_id) body.shelter_id = Number(data.shelter_id);
    await api(`/food/pickups/${deliveringId}`, { method: "PATCH", body });
    $("deliver").close();
    toast("Thank you! The delivery was recorded.");
    $("pickup-status").value = "all"; // so the finished delivery stays visible
    await refreshPickupViews();
  });

  // ---------- My pickups ----------
  async function loadPickups() {
    if (!user) return;
    const all = await api("/food/pickups", { params: { status: $("pickup-status").value } });
    currentPickups = all;
    $("pickup-list").innerHTML = all.filter((p) => p.as_volunteer).map((p) => pickupCard(p, "volunteer")).join("")
      || '<p class="empty md:col-span-2">No pickups here. Find food on the Food available tab.</p>';
    renderOwnerRequests(all);
  }
  $("pickup-status").addEventListener("change", () => loadPickups().catch(showError));

  // ---------- My restaurant ----------
  function renderOwnerRequests(pickups) {
    const mine = pickups.filter((p) => p.as_owner);
    $("owner-requests-box").classList.toggle("hidden", !restaurant);
    $("owner-requests").innerHTML = mine.map((p) => pickupCard(p, "owner")).join("") || '<p class="empty md:col-span-2">No pickup requests at the moment.</p>';
  }

  async function loadRestaurantTab() {
    if (!user) return;
    restaurant = await api("/food/restaurants/me");
    $("restaurant-summary").classList.toggle("hidden", !restaurant);
    restaurantForm.classList.toggle("hidden", Boolean(restaurant));
    listingForm.classList.toggle("hidden", !restaurant || restaurant.status !== "active");
    $("my-listings-box").classList.toggle("hidden", !restaurant);
    if (!restaurant) {
      await ensurePicker(); // the map can only be drawn while its form is visible
      restaurantForm.elements.phone.value = restaurantForm.elements.phone.value || user.phone;
      return;
    }
    $("restaurant-summary").innerHTML = `
      <div class="flex flex-wrap items-start justify-between gap-2">
        <div>
          <p class="text-lg font-semibold">${esc(restaurant.name)} ${restaurant.verified ? badge("verified", "blue") : badge("not verified yet", "gray")}
            ${restaurant.status === "suspended" ? badge("suspended", "red") : ""}</p>
          <p class="muted">${esc(restaurant.address)}, ${esc(restaurant.district)} · ${esc(restaurant.phone)}</p>
        </div>
        <button id="edit-restaurant" class="btn-outline btn-sm" type="button">Edit details</button>
      </div>
      ${restaurant.status === "suspended" ? '<p class="mt-2 text-sm text-red-700">Your restaurant is suspended, so you cannot report food. Please contact an admin.</p>' : ""}`;
    const [pickups, listings] = await Promise.all([api("/food/pickups"), api("/food/listings", { params: { mine: true, state: "all" } })]);
    renderOwnerRequests(pickups);
    $("my-listings").innerHTML = listings.map((l) => `
      <div class="card">
        <p class="font-semibold">${esc(l.title)} ${badge(l.state, STATE_COLOR[l.state])}</p>
        <p class="muted">${l.portions_available} of ${l.portions_total} portions left · best before ${esc(formatDate(l.expires_at))}</p>
        <button class="btn-outline btn-sm mt-2" data-open="${l.id}">Details</button>
      </div>`).join("") || '<p class="empty md:col-span-2">You have not reported any food yet.</p>';
  }

  async function ensurePicker() {
    if (picker) return;
    picker = {};
    const map = await createMap($("restaurant-map"), meta, { zoom: 11, onPick: (lat, lng) => picker.set(lat, lng) });
    Object.assign(picker, locationPicker({ form: restaurantForm, map, button: $("restaurant-here") }));
  }

  $("restaurant-box").addEventListener("click", async (event) => {
    if (!event.target.closest("#edit-restaurant")) return;
    for (const name of ["name", "address", "district", "phone"]) restaurantForm.elements[name].value = restaurant[name];
    $("restaurant-title").textContent = "Edit your restaurant";
    restaurantForm.classList.remove("hidden");
    try {
      await ensurePicker(); // created now that the form is visible
      picker.set(restaurant.latitude, restaurant.longitude);
    } catch (error) {
      showError(error);
    }
    restaurantForm.scrollIntoView({ behavior: "smooth" });
  });

  onSubmit(restaurantForm, async (data) => {
    await api("/food/restaurants/me", { method: "PUT", body: data });
    toast("Restaurant saved");
    await loadRestaurantTab();
  });

  const now = new Date();
  listingForm.elements.ready_at.value = localInputValue(now);
  listingForm.elements.expires_at.value = localInputValue(new Date(now.getTime() + 4 * 3600 * 1000));
  onSubmit(listingForm, async (data) => {
    // the date fields are in the visitor's time zone; the server needs an exact moment in time
    const body = { ...data, ready_at: new Date(data.ready_at).toISOString(), expires_at: new Date(data.expires_at).toISOString() };
    await api("/food/listings", { method: "POST", body });
    toast("Reported. Volunteers have been notified.");
    listingForm.elements.title.value = "";
    listingForm.elements.description.value = "";
    await Promise.all([loadRestaurantTab(), loadBoard()]);
  });

  // ---------- Impact ----------
  async function loadImpact() {
    const i = await api("/food/impact");
    const card = (title, value) => `<div class="card"><p class="muted">${esc(title)}</p><p class="mt-1 text-3xl font-bold text-emerald-800">${esc(value)}</p></div>`;
    $("impact").innerHTML = card("Portions delivered", i.portions_delivered) + card("People served", i.people_served)
      + card("Deliveries", i.deliveries) + card("Volunteers who delivered", i.volunteers)
      + card("Portions available now", i.portions_available) + card("Listings open now", i.listings_available)
      + card("Partner restaurants", i.restaurants);
  }

  // ---------- Start ----------
  const loginLink = (hash) => `<a class="link" href="/login.html?next=${encodeURIComponent("/features/food/" + hash)}">Log in</a> or <a class="link" href="/register.html">register</a>`;
  if (user) {
    $("pickups-box").classList.remove("hidden");
    $("restaurant-box").classList.remove("hidden");
  } else {
    $("pickups-login").innerHTML = loginLink("%23pickups") + " to see your pickups.";
    $("restaurant-login").innerHTML = loginLink("%23restaurant") + " to register your restaurant.";
    $("pickups-login").classList.remove("hidden");
    $("restaurant-login").classList.remove("hidden");
  }

  foodMap = await createMap($("food-map"), meta, { zoom: 11 });
  showTab = initTabs((tab) => {
    const loader = { board: loadBoard, pickups: loadPickups, restaurant: loadRestaurantTab, impact: loadImpact }[tab];
    loader().catch(showError);
  });
  const shared = new URLSearchParams(location.search).get("listing");
  if (shared && /^\d+$/.test(shared)) openListing(shared).catch(showError);
})();
