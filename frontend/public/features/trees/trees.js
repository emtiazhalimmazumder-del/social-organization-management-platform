/* Page logic: campaigns, registering planted trees with a photo (and AI species suggestions), my trees and the gallery. */
(async () => {
  const { user } = await initPage();
  const $ = (id) => document.getElementById(id);
  const showError = (error) => toast(error.message, "error");
  const loginNote = (box, tab) => {
    box.innerHTML = `<a class="link" href="/login.html?next=${encodeURIComponent(location.pathname + "#" + tab)}">Log in</a> to use this.`;
    box.classList.remove("hidden");
  };
  if (user && user.role === "admin") $("manage-link").classList.remove("hidden");
  let campaigns = [];
  let showTab = () => {};

  // ---------- Tree cards ----------
  function treeCard(t) {
    const canEdit = t.mine || (user && user.role === "admin");
    const where = t.latitude !== null ? `<a class="link text-sm" target="_blank" rel="noopener noreferrer" href="https://www.google.com/maps?q=${t.latitude},${t.longitude}">View on map</a>` : "";
    return `
      <div class="card" data-tree="${t.id}">
        <img class="h-44 w-full rounded-lg object-cover" loading="lazy" src="${esc(t.photo_url)}" alt="${esc(t.species)} planted by ${esc(t.user_name)}" />
        <div class="mt-3 flex items-start justify-between gap-2"><h3 class="font-semibold">${esc(t.species)} × ${t.quantity}</h3>${badge(t.status, TREE_COLOR[t.status])}</div>
        <p class="muted">${esc(t.user_name)} · planted ${esc(t.planted_on)}${t.campaign_title ? " · " + esc(t.campaign_title) : ""}</p>
        ${t.notes ? `<p class="mt-1 text-sm">${esc(t.notes)}</p>` : ""}
        ${t.ai_species ? `<p class="muted mt-1">AI suggested: ${esc(t.ai_species)} (${esc(t.ai_confidence)} confidence)</p>` : ""}
        <div class="mt-2 flex flex-wrap items-center gap-2">${where}
          <button class="btn-outline btn-sm" data-history="${t.id}">History</button>
          ${canEdit ? `<button class="btn-outline btn-sm" data-update="${t.id}">Update status</button><button class="btn-danger btn-sm" data-remove="${t.id}">Remove</button>` : ""}</div>
        <div class="extra mt-3"></div>
      </div>`;
  }

  async function treeAction(e, reload) {
    const card = e.target.closest("[data-tree]");
    const button = e.target.closest("button");
    if (!card || !button) return;
    const id = card.dataset.tree;
    const extra = card.querySelector(".extra");
    try {
      if (button.dataset.history) {
        const t = await api(`/trees/${id}`);
        extra.innerHTML = t.checks.length ? `<ul class="space-y-2 text-sm">${t.checks.map((c) => `
          <li class="rounded-lg bg-gray-50 p-2"><b>${esc(label(c.status))}</b> · ${esc(formatDate(c.created_at))}${c.note ? "<br>" + esc(c.note) : ""}
            ${c.photo_url ? `<br><img class="mt-1 h-24 rounded" loading="lazy" src="${esc(c.photo_url)}" alt="Check-up photo" />` : ""}</li>`).join("")}</ul>` : '<p class="muted">No check-ups yet.</p>';
      } else if (button.dataset.update) {
        extra.innerHTML = `
          <form class="space-y-2" data-check-form>
            <select class="input" name="status" aria-label="Status">${TREE_STATUS.map(([v, t]) => `<option value="${v}">${esc(t)}</option>`).join("")}</select>
            <input class="input" name="note" maxlength="300" placeholder="Note (optional)" aria-label="Note" />
            <input class="input" name="photo" type="file" accept="image/jpeg,image/png,image/webp" aria-label="New photo (optional)" />
            <button class="btn-primary btn-sm" type="submit">Save update</button>
          </form>`;
      } else if (button.dataset.remove) {
        if (!confirm("Remove these trees and their photos? This cannot be undone.")) return;
        await api(`/trees/${id}`, { method: "DELETE" });
        toast("Removed");
        await reload();
      }
    } catch (error) {
      showError(error);
    }
  }
  async function checkSubmit(e, reload) {
    const form = e.target.closest("[data-check-form]");
    if (!form) return;
    e.preventDefault();
    const card = form.closest("[data-tree]");
    const body = new FormData();
    body.append("status", form.elements.status.value);
    body.append("note", form.elements.note.value.trim());
    const file = form.elements.photo.files[0];
    if (file) body.append("photo", await shrinkPhoto(file));
    try {
      await api(`/trees/${card.dataset.tree}/checks`, { method: "POST", body });
      toast("Update saved");
      await reload();
    } catch (error) {
      showError(error);
    }
  }

  // ---------- Campaigns ----------
  async function loadCampaigns() {
    campaigns = await api("/trees/campaigns");
    $("campaign-list").innerHTML = campaigns.map((c) => {
      let action = "";
      if (!user) action = '<span class="muted">Log in to join</span>';
      else if (c.joined) action = `<button class="btn-primary btn-sm" data-plant="${c.id}"${c.is_open ? "" : " disabled"}>Register trees</button> <button class="btn-outline btn-sm" data-leave="${c.id}">Leave</button>`;
      else if (c.is_open) action = `<button class="btn-primary btn-sm" data-join="${c.id}">Join campaign</button>`;
      return `<div class="card">${campaignSummary(c)}<div class="mt-3 flex flex-wrap gap-2">${action}</div></div>`;
    }).join("") || '<p class="empty md:col-span-2">No campaigns yet.</p>';
    if (user) {
      const rows = await api("/trees/leaders");
      $("leaders").classList.toggle("hidden", !rows.length);
      $("leaders").innerHTML = `<h2 class="section-title">Top planters</h2><ol class="mt-2 space-y-1 text-sm">${rows.map((r) =>
        `<li class="flex justify-between ${r.is_me ? "font-semibold text-emerald-800" : ""}"><span>${r.rank}. ${esc(r.name)}${r.is_me ? " (you)" : ""}</span><span>${r.trees} trees</span></li>`).join("")}</ol>`;
    }
  }
  $("campaign-list").addEventListener("click", async (e) => {
    const join = e.target.closest("[data-join]");
    const leave = e.target.closest("[data-leave]");
    const plant = e.target.closest("[data-plant]");
    try {
      if (join) {
        await api(`/trees/campaigns/${join.dataset.join}/join`, { method: "POST" });
        toast("You joined the campaign");
      } else if (leave) {
        await api(`/trees/campaigns/${leave.dataset.leave}/join`, { method: "DELETE" });
      } else if (plant) {
        $("plant-form").dataset.campaign = plant.dataset.plant;
        history.replaceState(null, "", "#plant");
        showTab("plant");
        return;
      } else return;
      await loadCampaigns();
    } catch (error) {
      showError(error);
    }
  });

  // ---------- Register trees ----------
  const form = $("plant-form");
  const today = new Date().toLocaleDateString("en-CA");
  form.elements.planted_on.max = today;
  form.elements.planted_on.value = today;
  $("species-list").innerHTML = SPECIES.map((s) => `<option value="${esc(s)}"></option>`).join("");
  let suggestion = null;
  let chosenFile = null;

  async function loadPlant() {
    if (!user) return loginNote($("plant-login"), "plant");
    if (!campaigns.length) campaigns = await api("/trees/campaigns");
    const mine = campaigns.filter((c) => c.joined && c.is_open);
    $("plant-none").classList.toggle("hidden", mine.length > 0);
    form.classList.toggle("hidden", mine.length === 0);
    const wanted = form.dataset.campaign;
    fillSelect(form.elements.campaign_id, mine.map((c) => [String(c.id), c.title]), { selected: mine.some((c) => String(c.id) === wanted) ? wanted : undefined });
  }

  $("photo").addEventListener("change", async () => {
    const file = $("photo").files[0];
    $("identify-result").innerHTML = "";
    suggestion = null;
    $("identify").disabled = !file;
    $("preview").classList.toggle("hidden", !file);
    chosenFile = file ? await shrinkPhoto(file) : null;
    if (file) $("preview").src = URL.createObjectURL(chosenFile);
  });
  $("identify").addEventListener("click", async (event) => {
    if (!chosenFile) return;
    event.target.disabled = true;
    $("identify-result").innerHTML = '<p class="muted">Looking at your photo...</p>';
    try {
      const body = new FormData();
      body.append("photo", chosenFile);
      const r = await api("/trees/identify", { method: "POST", body });
      if (!r.is_tree) {
        $("identify-result").innerHTML = `<p class="rounded-lg bg-amber-50 p-3 text-sm">The AI does not see a tree in this photo. ${esc(r.notes)}</p>`;
      } else {
        suggestion = r;
        $("identify-result").innerHTML = `
          <div class="rounded-lg bg-emerald-50 p-3 text-sm">
            <p><b>${esc(r.common_name)}</b>${r.scientific_name ? ` <i>(${esc(r.scientific_name)})</i>` : ""} · ${esc(r.confidence)} confidence</p>
            <p class="mt-1">${esc(r.notes)}</p>
            <button class="btn-primary btn-sm mt-2" type="button" id="use-suggestion">Use this species</button>
            <p class="muted mt-1">Suggested by Google Gemini. AI can be wrong, especially with young saplings. Please check it.</p>
          </div>`;
        $("use-suggestion").addEventListener("click", () => { form.elements.species.value = r.common_name; });
      }
    } catch (error) {
      $("identify-result").innerHTML = `<p class="rounded-lg bg-amber-50 p-3 text-sm">${esc(error.message)} You can type the species yourself.</p>`;
    } finally {
      event.target.disabled = false;
    }
  });
  $("locate").addEventListener("click", () => {
    if (!navigator.geolocation) return toast("Your browser cannot find your location", "error");
    navigator.geolocation.getCurrentPosition((p) => {
      form.elements.latitude.value = p.coords.latitude.toFixed(6);
      form.elements.longitude.value = p.coords.longitude.toFixed(6);
    }, () => toast("Could not get your location. You can type it or leave it empty.", "error"), { timeout: 10000 });
  });
  onSubmit(form, async (data) => {
    if (!chosenFile) throw new Error("Choose a photo of the trees");
    const body = new FormData();
    for (const key of ["campaign_id", "species", "quantity", "planted_on", "latitude", "longitude", "notes"]) {
      if (data[key] !== undefined) body.append(key, data[key]);
    }
    if (suggestion && suggestion.common_name) {
      body.append("ai_species", suggestion.common_name);
      body.append("ai_confidence", suggestion.confidence);
    }
    body.append("photo", chosenFile);
    await api("/trees", { method: "POST", body });
    toast("Trees registered. Thank you for planting!");
    form.reset();
    form.elements.planted_on.value = today;
    $("preview").classList.add("hidden");
    $("identify-result").innerHTML = "";
    $("identify").disabled = true;
    suggestion = chosenFile = null;
    campaigns = [];
    showTab("mine");
  });

  // ---------- My trees ----------
  async function loadMine() {
    if (!user) return loginNote($("mine-login"), "mine");
    const trees = await api("/trees", { params: { mine: true, limit: 100 } });
    const total = trees.reduce((sum, t) => sum + t.quantity, 0);
    $("mine-summary").classList.toggle("hidden", !trees.length);
    $("mine-summary").innerHTML = `<p class="muted">Trees I planted</p><p class="text-2xl font-bold text-emerald-800">${total}</p>`;
    $("mine-list").innerHTML = trees.map(treeCard).join("") || '<p class="empty md:col-span-2">You have not registered any trees yet.</p>';
  }
  $("mine-list").addEventListener("click", (e) => treeAction(e, loadMine));
  $("mine-list").addEventListener("submit", (e) => checkSubmit(e, loadMine));

  // ---------- Gallery ----------
  const filters = $("gallery-filters");
  let offset = 0;
  async function loadGallery(more = false) {
    if (!user) return loginNote($("gallery-login"), "gallery");
    filters.classList.remove("hidden");
    if (!campaigns.length) campaigns = await api("/trees/campaigns");
    if (!filters.elements.campaign_id.options.length) {
      fillSelect(filters.elements.campaign_id, campaigns.map((c) => [String(c.id), c.title]), { placeholder: "All campaigns" });
      fillSelect(filters.elements.status, TREE_STATUS, { placeholder: "Any status" });
    }
    offset = more ? offset : 0;
    const trees = await api("/trees", { params: { ...formData(filters), limit: 12, offset } });
    $("gallery-list").innerHTML = (more ? $("gallery-list").innerHTML : "") + trees.map(treeCard).join("")
      || '<p class="empty sm:col-span-2 lg:col-span-3">No trees match.</p>';
    offset += trees.length;
    $("more").classList.toggle("hidden", trees.length < 12);
  }
  onSubmit(filters, () => loadGallery());
  $("more").addEventListener("click", () => loadGallery(true).catch(showError));
  $("gallery-list").addEventListener("click", (e) => treeAction(e, () => loadGallery()));
  $("gallery-list").addEventListener("submit", (e) => checkSubmit(e, () => loadGallery()));

  showTab = initTabs((tab) => {
    const load = { campaigns: loadCampaigns, plant: loadPlant, mine: loadMine, gallery: () => loadGallery() }[tab];
    load().catch(showError);
  });
})();
