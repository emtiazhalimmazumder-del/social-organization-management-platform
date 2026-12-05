/* Page logic for volunteers and admins: receive donations, answer requests, give out items, manage stock. */
(async () => {
  const { user, meta } = await initPage({ auth: true });
  if (user.role !== "admin" && !user.is_volunteer) {
    location.href = "/features/essentials/";
    return;
  }
  const isAdmin = user.role === "admin";
  if (isAdmin) {
    document.querySelectorAll("[data-admin]").forEach((t) => t.classList.remove("hidden"));
    $("adjust-form").classList.remove("hidden");
  }
  function $(id) { return document.getElementById(id); }
  const showError = (error) => toast(error.message, "error");
  const [types, points] = await Promise.all([api("/essentials/item-types", { params: { include_inactive: true } }),
                                             api("/essentials/points", { params: { include_inactive: true } })]);
  const activeTypes = types.filter((t) => t.is_active);
  const pointOptions = points.map((p) => [String(p.id), p.name + (p.is_active ? "" : " (not accepting)")]);

  const offerFilters = $("offer-filters");
  const needFilters = $("need-filters");
  const giveForm = $("give-form");
  const stockFilters = $("stock-filters");
  const adjustForm = $("adjust-form");
  const pointForm = $("point-form");
  let showTab = () => {};

  fillSelect(offerFilters.elements.status, [["pledged", "Waiting to arrive"], ["received", "Received"], ["cancelled", "Cancelled"], ["", "All"]], { selected: "pledged" });
  fillSelect(offerFilters.elements.point_id, pointOptions, { placeholder: "All collection points" });
  fillSelect(needFilters.elements.status, [["pending", "Waiting"], ["fulfilled", "Fulfilled"], ["rejected", "Rejected"], ["cancelled", "Cancelled"], ["", "All"]], { selected: "pending" });
  fillSelect(giveForm.elements.point_id, pointOptions.filter(([id]) => points.find((p) => String(p.id) === id).is_active), { placeholder: "Choose" });
  fillSelect(stockFilters.elements.point_id, pointOptions, { placeholder: "All collection points" });
  fillSelect(stockFilters.elements.category, Object.entries(CATEGORY_NAMES), { placeholder: "All categories" });
  fillSelect(adjustForm.elements.point_id, pointOptions, { placeholder: "Collection point" });
  fillSelect(adjustForm.elements.item_type_id, activeTypes.map((t) => [String(t.id), `${t.name} (${t.category})`]), { placeholder: "Item" });
  fillSelect(pointForm.elements.district, meta.districts, { placeholder: "Choose" });
  fillSelect($("type-form").elements.category, Object.entries(CATEGORY_NAMES), { placeholder: "Category" });

  // ---------- Incoming donations ----------
  async function loadOffers() {
    const offers = await api("/essentials/offers", { params: formData(offerFilters) });
    $("offer-list").innerHTML = offers.map((o) => `
      <div class="card">
        <p class="font-semibold">${esc(o.donor_name)} → ${esc(o.point_name)} ${badge(o.status, OFFER_COLOR[o.status])}</p>
        <p class="muted">${esc(formatDate(o.created_at))}${o.campaign_title ? " · for " + esc(o.campaign_title) : ""}</p>
        ${o.note ? `<p class="mt-1 text-sm">“${esc(o.note)}”</p>` : ""}
        ${o.status === "pledged" ? `
          <form class="mt-3 space-y-2" data-receive="${o.id}">
            <p class="text-sm font-medium">Count what arrived:</p>
            ${o.items.map((i) => `
              <label class="flex items-center justify-between gap-3 text-sm">
                <span>${esc(i.item_name)} (${esc(i.condition)}), promised ${i.quantity}</span>
                <input class="input w-24" type="number" min="0" max="10000" value="${i.quantity}" data-line="${i.id}" aria-label="Received quantity" />
              </label>`).join("")}
            <div class="flex gap-2">
              <button class="btn-primary btn-sm" type="submit">Mark as received</button>
              <button class="btn-outline btn-sm" type="button" data-cancel="${o.id}">Cancel donation</button>
            </div>
          </form>` : `<p class="mt-2 text-sm">${o.items.map((i) => `${esc(i.item_name)} (${esc(i.condition)}) × ${i.received_quantity ?? i.quantity}`).join(", ")}</p>`}
      </div>`).join("") || '<p class="empty md:col-span-2">No donations here.</p>';
  }

  $("offer-list").addEventListener("submit", async (event) => {
    const form = event.target.closest("[data-receive]");
    if (!form) return;
    event.preventDefault();
    const items = [...form.querySelectorAll("[data-line]")].map((i) => ({ line_id: Number(i.dataset.line), received_quantity: Number(i.value) }));
    try {
      await api(`/essentials/offers/${form.dataset.receive}/receive`, { method: "POST", body: { items } });
      toast("Received. The stock was updated.");
      await loadOffers();
    } catch (error) {
      showError(error);
    }
  });
  $("offer-list").addEventListener("click", async (event) => {
    const button = event.target.closest("[data-cancel]");
    if (!button || !confirm("Cancel this donation?")) return;
    try {
      await api(`/essentials/offers/${button.dataset.cancel}/cancel`, { method: "POST" });
      await loadOffers();
    } catch (error) {
      showError(error);
    }
  });
  onSubmit(offerFilters, loadOffers);

  // ---------- Help requests ----------
  let needs = [];
  async function loadNeeds() {
    needs = await api("/essentials/needs", { params: formData(needFilters) });
    $("need-list").innerHTML = needs.map((n) => `
      <div class="card">
        <p class="font-semibold">${esc(n.name)} · ${n.people_count} people ${badge(n.status, NEED_COLOR[n.status])}</p>
        <p class="text-sm">${esc(n.address)}, ${esc(n.district)} · <a class="link" href="tel:${esc(n.phone)}">${esc(n.phone)}</a></p>
        <p class="mt-1 text-sm">${n.items.map((i) => `${esc(i.item_name)} × ${i.quantity}`).join(", ")}</p>
        ${n.note ? `<p class="muted mt-1">“${esc(n.note)}”</p>` : ""}
        ${n.response_note ? `<p class="mt-1 text-sm">Reply: ${esc(n.response_note)}</p>` : ""}
        <p class="muted">${esc(formatDate(n.created_at))}</p>
        ${n.status === "pending" ? `<div class="mt-3 flex gap-2">
          <button class="btn-primary btn-sm" data-give="${n.id}">Give items</button>
          <button class="btn-outline btn-sm" data-reject="${n.id}">Reject</button></div>` : ""}
      </div>`).join("") || '<p class="empty md:col-span-2">No requests here.</p>';
  }

  $("need-list").addEventListener("click", async (event) => {
    const give = event.target.closest("[data-give]");
    const reject = event.target.closest("[data-reject]");
    if (give) {
      const need = needs.find((n) => n.id === Number(give.dataset.give));
      linkedNeed = need.id;
      giveForm.elements.beneficiary_name.value = need.name;
      giveForm.elements.beneficiary_phone.value = need.phone;
      giveForm.elements.people_count.value = need.people_count;
      giveItems.set(need.items.map((i) => ({ item_type_id: i.item_type_id, quantity: i.quantity, condition: "used" })));
      showLink();
      history.replaceState(null, "", "#distribute");
      showTab("distribute");
    } else if (reject) {
      const note = prompt("Why is this request rejected? The person will see this.");
      if (!note || note.trim().length < 3) return;
      try {
        await api(`/essentials/needs/${reject.dataset.reject}/reject`, { method: "POST", body: { note: note.trim() } });
        await loadNeeds();
      } catch (error) {
        showError(error);
      }
    }
  });
  onSubmit(needFilters, loadNeeds);

  // ---------- Give out items ----------
  let linkedNeed = null;
  let stockAtPoint = new Map(); // "type:condition" -> quantity at the chosen collection point
  const giveItems = itemBuilder($("give-items"), activeTypes, {
    condition: true,
    hint: (row) => {
      if (!giveForm.elements.point_id.value) return "Choose a collection point to see the stock.";
      return `In stock here: ${stockAtPoint.get(`${row.item_type_id}:${row.condition}`) || 0}`;
    },
  });
  $("give-add").addEventListener("click", giveItems.add);

  function showLink() {
    const box = $("give-link");
    box.classList.toggle("hidden", !linkedNeed);
    if (linkedNeed) box.textContent = `This will fulfil help request #${linkedNeed}.`;
  }

  async function loadStockHints() {
    stockAtPoint = new Map();
    const id = giveForm.elements.point_id.value;
    if (id) {
      const rows = await api("/essentials/stock", { params: { point_id: id } });
      rows.forEach((r) => stockAtPoint.set(`${r.item_type_id}:${r.condition}`, r.quantity));
    }
    giveItems.refresh();
  }
  giveForm.elements.point_id.addEventListener("change", () => loadStockHints().catch(showError));

  async function loadGiveHistory() {
    const list = await api("/essentials/distributions");
    $("give-history").innerHTML = list.slice(0, 20).map((d) => `
      <div class="card">
        <p class="font-semibold">${esc(d.beneficiary_name)} · ${d.people_count} people</p>
        <p class="text-sm">${d.items.map((i) => `${esc(i.item_name)} (${esc(i.condition)}) × ${i.quantity}`).join(", ")}</p>
        <p class="muted">${esc(d.point_name)} · by ${esc(d.by || "former volunteer")} · ${esc(formatDate(d.created_at))}</p>
      </div>`).join("") || '<p class="empty md:col-span-2">Nothing has been given out yet.</p>';
  }

  function clearGive() {
    linkedNeed = null;
    giveForm.reset();
    giveItems.set([]);
    showLink();
    loadStockHints().catch(showError);
  }
  $("give-clear").addEventListener("click", clearGive);

  onSubmit(giveForm, async (data) => {
    const body = { point_id: Number(data.point_id), beneficiary_name: data.beneficiary_name, people_count: data.people_count,
                   note: data.note || "", items: giveItems.read() };
    if (data.beneficiary_phone) body.beneficiary_phone = data.beneficiary_phone;
    if (linkedNeed) body.need_id = linkedNeed;
    await api("/essentials/distributions", { method: "POST", body });
    toast("Recorded. The stock was reduced.");
    clearGive();
    await loadGiveHistory();
  });

  // ---------- Inventory ----------
  async function loadInventory() {
    const params = formData(stockFilters);
    const [rows, moves] = await Promise.all([
      api("/essentials/stock", { params }),
      api("/essentials/movements", { params: { point_id: params.point_id, limit: 60 } }),
    ]);
    $("stock-list").innerHTML = rows.map((r) => `
      <div class="card">
        <p class="font-semibold">${esc(r.item_name)}</p>
        <p class="muted">${esc(r.point_name)} · ${esc(r.condition)}</p>
        <p class="mt-2 text-2xl font-bold ${r.low ? "text-red-700" : "text-emerald-800"}">${r.quantity} ${r.low ? badge("low", "red") : ""}</p>
      </div>`).join("") || '<p class="empty md:col-span-2 lg:col-span-3">No stock matches.</p>';
    $("movement-list").innerHTML = moves.map((m) => `
      <p class="flex flex-wrap items-center justify-between gap-2 px-4 py-2 text-sm">
        <span><b class="${m.change > 0 ? "text-emerald-700" : "text-red-700"}">${m.change > 0 ? "+" : ""}${m.change}</b>
          ${esc(m.item_name)} (${esc(m.condition)}) · ${esc(m.point_name)} · ${esc(label(m.reason))}${m.note ? ": " + esc(m.note) : ""}</span>
        <span class="muted">${esc(m.by || "")} · ${esc(formatDate(m.created_at))}</span></p>`).join("")
      || '<p class="px-4 py-3 text-sm text-gray-500">No movements yet.</p>';
  }
  onSubmit(stockFilters, loadInventory);
  onSubmit(adjustForm, async (data) => {
    await api("/essentials/stock/adjust", { method: "POST", body: { ...data, point_id: Number(data.point_id), item_type_id: Number(data.item_type_id) } });
    toast("Stock corrected");
    adjustForm.elements.change.value = "";
    adjustForm.elements.note.value = "";
    await loadInventory();
  });

  // ---------- Collection points (admin) ----------
  let editingPoint = null;
  let picker = null;
  let pointMap = null;

  function resetPointForm() {
    editingPoint = null;
    pointForm.reset();
    $("point-title").textContent = "Add a collection point";
  }

  async function loadPointAdmin() {
    if (!picker) {
      picker = {};
      pointMap = await createMap($("point-map"), meta, { zoom: 11, onPick: (lat, lng) => picker.set(lat, lng) });
      Object.assign(picker, locationPicker({ form: pointForm, map: pointMap, button: $("point-here") }));
    }
    const list = await api("/essentials/points", { params: { include_inactive: true } });
    points.splice(0, points.length, ...list);
    $("point-list").innerHTML = list.map((p) => `
      <div class="card">
        <p class="font-semibold">${esc(p.name)} ${p.is_active ? badge("accepting", "green") : badge("not accepting", "gray")}</p>
        <p class="muted">${esc(p.address)}, ${esc(p.district)} · ${p.items_in_stock} items</p>
        <div class="mt-3 flex gap-2">
          <button class="btn-outline btn-sm" data-edit="${p.id}">Edit</button>
          <button class="btn-danger btn-sm" data-delete="${p.id}">Delete</button>
        </div>
      </div>`).join("");
  }
  onSubmit(pointForm, async (data) => {
    await api(editingPoint ? `/essentials/points/${editingPoint}` : "/essentials/points", { method: editingPoint ? "PUT" : "POST", body: data });
    toast("Collection point saved");
    resetPointForm();
    await loadPointAdmin();
  });
  $("point-reset").addEventListener("click", resetPointForm);
  $("point-list").addEventListener("click", async (event) => {
    const edit = event.target.closest("[data-edit]");
    const remove = event.target.closest("[data-delete]");
    try {
      if (edit) {
        const p = points.find((x) => x.id === Number(edit.dataset.edit));
        resetPointForm();
        editingPoint = p.id;
        for (const name of ["name", "address", "district", "phone", "open_hours"]) pointForm.elements[name].value = p[name];
        pointForm.elements.is_active.checked = p.is_active;
        picker.set(p.latitude, p.longitude);
        pointMap.setCenter(p.latitude, p.longitude, 14);
        $("point-title").textContent = `Edit: ${p.name}`;
        pointForm.scrollIntoView({ behavior: "smooth" });
      } else if (remove && confirm("Delete this collection point? This only works if it has no records.")) {
        await api(`/essentials/points/${remove.dataset.delete}`, { method: "DELETE" });
        resetPointForm();
        await loadPointAdmin();
      }
    } catch (error) {
      showError(error);
    }
  });

  // ---------- Item types (admin) ----------
  async function loadTypes() {
    const list = await api("/essentials/item-types", { params: { include_inactive: true } });
    $("type-list").innerHTML = list.map((t) => `
      <div class="card flex items-center justify-between gap-2">
        <span>${esc(t.name)} <span class="muted">(${esc(t.category)})</span> ${t.is_active ? "" : badge("hidden", "gray")}</span>
        <button class="btn-outline btn-sm" data-toggle="${t.id}" data-active="${!t.is_active}">${t.is_active ? "Hide" : "Show"}</button>
      </div>`).join("");
  }
  onSubmit($("type-form"), async (data) => {
    await api("/essentials/item-types", { method: "POST", body: data });
    toast("Item type added. Reload the page to use it in the lists.");
    $("type-form").reset();
    await loadTypes();
  });
  $("type-list").addEventListener("click", async (event) => {
    const button = event.target.closest("[data-toggle]");
    if (!button) return;
    try {
      await api(`/essentials/item-types/${button.dataset.toggle}`, { method: "PATCH", body: { is_active: button.dataset.active === "true" } });
      await loadTypes();
    } catch (error) {
      showError(error);
    }
  });

  showTab = initTabs((tab) => {
    const loaders = { incoming: loadOffers, needs: loadNeeds, distribute: async () => { await loadStockHints(); await loadGiveHistory(); },
                      inventory: loadInventory, points: loadPointAdmin, types: loadTypes };
    loaders[tab]().catch(showError);
  });
})();
