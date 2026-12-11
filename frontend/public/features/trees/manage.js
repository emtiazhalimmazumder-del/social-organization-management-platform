/* Page logic for admins: create and edit tree plantation campaigns. */
(async () => {
  await initPage({ admin: true });
  const $ = (id) => document.getElementById(id);
  const form = $("campaign-form");
  let campaigns = [];
  let editing = null;
  form.elements.start_date.value = new Date().toLocaleDateString("en-CA");

  function reset() {
    editing = null;
    form.reset();
    form.elements.start_date.value = new Date().toLocaleDateString("en-CA");
    $("form-title").textContent = "Start a campaign";
  }
  async function load() {
    campaigns = await api("/trees/campaigns");
    $("campaign-list").innerHTML = campaigns.map((c) => `
      <div class="card">${campaignSummary(c)}
        <div class="mt-3 flex gap-2"><button class="btn-outline btn-sm" data-edit="${c.id}">Edit</button>
          <button class="btn-danger btn-sm" data-delete="${c.id}">Delete</button></div></div>`).join("") || '<p class="empty md:col-span-2">No campaigns yet.</p>';
  }
  onSubmit(form, async (data) => {
    data.target_trees = Number(data.target_trees);
    if (editing) await api(`/trees/campaigns/${editing}`, { method: "PUT", body: data });
    else await api("/trees/campaigns", { method: "POST", body: data });
    toast("Saved");
    reset();
    await load();
  });
  $("clear-form").addEventListener("click", reset);
  $("campaign-list").addEventListener("click", async (e) => {
    const edit = e.target.closest("[data-edit]");
    const del = e.target.closest("[data-delete]");
    try {
      if (edit) {
        const c = campaigns.find((x) => String(x.id) === edit.dataset.edit);
        editing = c.id;
        for (const key of ["title", "description", "location", "target_trees", "start_date", "status"]) form.elements[key].value = c[key];
        form.elements.end_date.value = c.end_date || "";
        $("form-title").textContent = "Edit campaign";
        form.scrollIntoView({ behavior: "smooth" });
      } else if (del && confirm("Delete this campaign and every tree and photo registered in it? This cannot be undone.")) {
        await api(`/trees/campaigns/${del.dataset.delete}`, { method: "DELETE" });
        await load();
      }
    } catch (error) {
      toast(error.message, "error");
    }
  });
  load().catch((error) => toast(error.message, "error"));
})();
