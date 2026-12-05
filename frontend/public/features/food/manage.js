/* Page logic for admins: verify or suspend restaurants and watch every pickup. */
(async () => {
  await initPage({ admin: true });
  const $ = (id) => document.getElementById(id);
  const showError = (error) => toast(error.message, "error");
  const restaurantFilters = $("restaurant-filters");
  const pickupFilters = $("pickup-filters");

  fillSelect(restaurantFilters.elements.verified, [["", "Verified or not"], ["true", "Verified"], ["false", "Not verified"]]);
  fillSelect(restaurantFilters.elements.status, [["", "Any status"], ["active", "Active"], ["suspended", "Suspended"]]);
  fillSelect(pickupFilters.elements.status, [["active", "In progress"], ["all", "All"], ["delivered", "Delivered"], ["failed", "Failed"], ["declined", "Declined"], ["cancelled", "Cancelled"]], { selected: "active" });

  async function loadRestaurants() {
    const list = await api("/food/restaurants", { params: formData(restaurantFilters) });
    $("restaurant-list").innerHTML = list.map((r) => `
      <div class="card">
        <p class="font-semibold">${esc(r.name)} ${r.verified ? badge("verified", "blue") : badge("not verified", "gray")}
          ${r.status === "suspended" ? badge("suspended", "red") : ""}</p>
        <p class="muted">${esc(r.address)}, ${esc(r.district)} · ${esc(r.phone)}</p>
        <p class="muted">Owner: ${esc(r.owner_name)} · ${esc(r.owner_email)}</p>
        <div class="mt-3 flex flex-wrap gap-2">
          <button class="btn-primary btn-sm" data-id="${r.id}" data-verified="${!r.verified}">${r.verified ? "Remove verification" : "Verify"}</button>
          <button class="btn-outline btn-sm" data-id="${r.id}" data-status="${r.status === "active" ? "suspended" : "active"}">${r.status === "active" ? "Suspend" : "Reactivate"}</button>
        </div>
      </div>`).join("") || '<p class="empty md:col-span-2">No restaurants match.</p>';
  }

  $("restaurant-list").addEventListener("click", async (event) => {
    const button = event.target.closest("button[data-id]");
    if (!button) return;
    const body = button.dataset.status ? { status: button.dataset.status } : { verified: button.dataset.verified === "true" };
    if (body.status === "suspended" && !confirm("Suspend this restaurant? Its food will be hidden and it cannot report new food.")) return;
    try {
      await api(`/food/restaurants/${button.dataset.id}`, { method: "PATCH", body });
      await loadRestaurants();
    } catch (error) {
      showError(error);
    }
  });

  async function loadPickups() {
    const pickups = await api("/food/pickups", { params: { ...formData(pickupFilters), view: "all" } });
    $("pickup-list").innerHTML = pickups.map((p) => `
      <div class="card">
        <p class="font-semibold">${esc(p.listing_title)} · ${p.portions} portion(s) ${badge(p.status, PICKUP_COLOR[p.status])}</p>
        <p class="text-sm">${esc(p.restaurant_name)} → volunteer ${esc(p.volunteer_name)}</p>
        ${pickupTimeline(p)}
        ${p.delivered_to ? `<p class="mt-1 text-sm">Delivered to ${esc(p.delivered_to)}: ${p.people_served} people served.</p>` : ""}
        ${p.note ? `<p class="mt-1 text-sm">Note: ${esc(p.note)}</p>` : ""}
      </div>`).join("") || '<p class="empty md:col-span-2">No pickups match.</p>';
  }

  onSubmit(restaurantFilters, loadRestaurants);
  onSubmit(pickupFilters, loadPickups);
  initTabs((tab) => (tab === "pickups" ? loadPickups() : loadRestaurants()).catch(showError));
})();
