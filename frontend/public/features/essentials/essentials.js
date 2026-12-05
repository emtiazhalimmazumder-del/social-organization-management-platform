/* Page logic: collection points, donating items, asking for help and my activity. */
(async () => {
  const { user, meta } = await initPage();
  const $ = (id) => document.getElementById(id);
  const showError = (error) => toast(error.message, "error");
  const searchForm = $("point-search");
  const donateForm = $("donate-form");
  const needForm = $("need-form");
  let origin = null;
  let map = null;
  let showTab = () => {};

  const [types, allPoints] = await Promise.all([api("/essentials/item-types"), api("/essentials/points")]);
  const staff = user && (user.role === "admin" || user.is_volunteer);
  if (staff) $("manage-link").classList.remove("hidden");

  fillSelect(searchForm.elements.district, meta.districts, { placeholder: "All districts" });
  fillSelect(donateForm.elements.point_id, allPoints.map((p) => [String(p.id), `${p.name} (${p.district})`]), { placeholder: "Choose a collection point" });
  fillSelect(needForm.elements.district, meta.districts, { selected: user?.district || "Dhaka" });
  const donateItems = itemBuilder($("donate-items"), types, { condition: true });
  const needItems = itemBuilder($("need-items"), types, { condition: false, max: 50 });
  $("donate-add").addEventListener("click", donateItems.add);
  $("need-add").addEventListener("click", needItems.add);

  // Open campaigns are offered as an optional link. If campaigns are unavailable the choice is simply hidden.
  api("/campaigns", { params: { status: "active" } }).then((campaigns) => {
    const open = campaigns.filter((c) => c.is_open);
    if (!open.length) return;
    fillSelect(donateForm.elements.campaign_id, open.map((c) => [String(c.id), c.title]), { placeholder: "No campaign" });
    $("campaign-box").classList.remove("hidden");
  }).catch(() => {});

  api("/essentials/impact").then((i) => {
    const card = (title, value) => `<div class="card"><p class="muted">${esc(title)}</p><p class="mt-1 text-2xl font-bold text-emerald-800">${esc(value)}</p></div>`;
    $("impact").innerHTML = card("Items in stock", i.in_stock) + card("Items given out", i.items_distributed)
      + card("Families helped", i.families_helped) + card("Collection points", i.collection_points);
  }).catch(() => {});

  // ---------- Collection points ----------
  async function loadPoints() {
    const points = await api("/essentials/points", { params: { ...formData(searchForm), ...(origin || {}) } });
    $("point-list").innerHTML = points.map((p) => `
      <div class="card">
        <div class="flex items-start justify-between gap-2">
          <p class="font-semibold">${esc(p.name)}</p>
          ${badge(`${p.items_in_stock} items in stock`, p.items_in_stock ? "green" : "gray")}
        </div>
        <p class="muted">${esc(p.address)}, ${esc(p.district)}${p.distance_km != null ? ` · <b>${p.distance_km} km away</b>` : ""}</p>
        ${p.open_hours ? `<p class="mt-1 text-sm">Open: ${esc(p.open_hours)}</p>` : ""}
        <p class="mt-2 flex flex-wrap gap-3 text-sm">
          <a class="link" href="tel:${esc(p.phone)}">Call ${esc(p.phone)}</a>
          <a class="link" target="_blank" rel="noopener" href="${directionsLink(p.latitude, p.longitude)}">Directions</a>
          <button type="button" class="link" data-donate="${p.id}">Donate here</button>
        </p>
      </div>`).join("") || '<p class="empty">No collection point matches.</p>';
    map.clear();
    points.forEach((p) => map.addMarker({
      lat: p.latitude, lng: p.longitude, title: p.name,
      info: `<b>${esc(p.name)}</b><br>${esc(p.address)}<br>${esc(p.open_hours)}<br>
             <a target="_blank" rel="noopener" href="${directionsLink(p.latitude, p.longitude)}">Directions</a>`,
    }));
    if (origin) map.addMarker({ ...origin, title: "You are here", color: "#b91c1c", zIndex: 1000 });
    map.fit();
  }

  $("point-list").addEventListener("click", (event) => {
    const button = event.target.closest("[data-donate]");
    if (!button) return;
    donateForm.elements.point_id.value = button.dataset.donate;
    history.replaceState(null, "", "#donate");
    showTab("donate");
  });

  $("near-me").addEventListener("click", async () => {
    try {
      origin = await currentPosition();
      await loadPoints();
      toast("Collection points are sorted by distance from you");
    } catch (error) {
      showError(error);
    }
  });
  onSubmit(searchForm, loadPoints);

  // ---------- Donate ----------
  const loginLink = (hash) => `<a class="link" href="/login.html?next=${encodeURIComponent("/features/essentials/" + hash)}">Log in</a> or <a class="link" href="/register.html">register</a>`;
  if (user) {
    donateForm.classList.remove("hidden");
    needForm.classList.remove("hidden");
    needForm.elements.name.value = user.name;
    needForm.elements.phone.value = user.phone;
    $("activity-box").classList.remove("hidden");
  } else {
    $("donate-login").innerHTML = loginLink("%23donate") + " to donate items.";
    $("need-login").innerHTML = loginLink("%23need") + " to ask for help.";
    $("activity-login").innerHTML = loginLink("%23activity") + " to see your activity.";
    ["donate-login", "need-login", "activity-login"].forEach((id) => $(id).classList.remove("hidden"));
  }

  onSubmit(donateForm, async (data) => {
    const body = { point_id: Number(data.point_id), note: data.note || "", items: donateItems.read() };
    if (data.campaign_id) body.campaign_id = Number(data.campaign_id);
    await api("/essentials/offers", { method: "POST", body });
    toast("Thank you! Bring the items to the collection point.");
    donateItems.set([]);
    donateForm.elements.note.value = "";
    history.replaceState(null, "", "#activity");
    showTab("activity");
  });

  onSubmit(needForm, async (data) => {
    await api("/essentials/needs", { method: "POST", body: { ...data, items: needItems.read() } });
    toast("Your request was sent. A volunteer will contact you.");
    needItems.set([]);
    history.replaceState(null, "", "#activity");
    showTab("activity");
  });

  // ---------- My activity ----------
  const lines = (items) => items.map((i) => `${esc(i.item_name)}${i.condition ? ` (${i.condition})` : ""} × ${i.received_quantity ?? i.quantity}`).join(", ");

  async function loadActivity() {
    if (!user) return;
    const [offers, needs] = await Promise.all([api("/essentials/offers", { params: { mine: true } }), api("/essentials/needs", { params: { mine: true } })]);
    $("my-offers").innerHTML = offers.map((o) => `
      <div class="card">
        <p class="font-semibold">${esc(o.point_name)} ${badge(o.status, OFFER_COLOR[o.status])}</p>
        <p class="text-sm">${lines(o.items)}</p>
        ${o.campaign_title ? `<p class="muted">For campaign: ${esc(o.campaign_title)}</p>` : ""}
        <p class="muted">${esc(formatDate(o.created_at))}</p>
        ${o.status === "pledged" ? `<button class="btn-outline btn-sm mt-2" data-cancel-offer="${o.id}">Cancel donation</button>` : ""}
      </div>`).join("") || '<p class="empty">You have not donated items yet.</p>';
    $("my-needs").innerHTML = needs.map((n) => `
      <div class="card">
        <p class="font-semibold">${esc(n.address)} ${badge(n.status, NEED_COLOR[n.status])}</p>
        <p class="text-sm">${lines(n.items)}</p>
        ${n.response_note ? `<p class="mt-1 text-sm">Reply: ${esc(n.response_note)}</p>` : ""}
        <p class="muted">${esc(formatDate(n.created_at))}</p>
        ${n.status === "pending" ? `<button class="btn-outline btn-sm mt-2" data-cancel-need="${n.id}">Cancel request</button>` : ""}
      </div>`).join("") || '<p class="empty">You have not asked for help.</p>';
  }

  $("activity-box").addEventListener("click", async (event) => {
    const offer = event.target.closest("[data-cancel-offer]");
    const need = event.target.closest("[data-cancel-need]");
    if (!offer && !need) return;
    if (!confirm("Cancel this?")) return;
    try {
      await api(offer ? `/essentials/offers/${offer.dataset.cancelOffer}/cancel` : `/essentials/needs/${need.dataset.cancelNeed}/cancel`, { method: "POST" });
      await loadActivity();
    } catch (error) {
      showError(error);
    }
  });

  map = await createMap($("point-map"), meta, { zoom: 11 });
  showTab = initTabs((tab) => {
    if (tab === "points") loadPoints().catch(showError);
    if (tab === "activity") loadActivity().catch(showError);
  });
})();
