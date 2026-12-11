/* Page logic for admins: edit what the assistant knows. */
(async () => {
  await initPage({ admin: true });
  const $ = (id) => document.getElementById(id);
  const form = $("entry-form");
  const KINDS = { about: "About", procedure: "Procedure", faq: "Question", contact: "Contact" };
  let entries = [];
  let editing = null;

  function resetForm() {
    editing = null;
    form.reset();
    $("entry-title").textContent = "Add an entry";
  }
  async function load() {
    entries = await api("/assistant/entries");
    $("entry-list").innerHTML = entries.map((e) => `
      <div class="card space-y-2">
        <div class="flex items-start justify-between gap-2"><h3 class="font-semibold">${esc(e.title)}</h3>${badge(KINDS[e.kind] || e.kind, "blue")}</div>
        <p class="whitespace-pre-line text-sm">${esc(e.content)}</p>
        ${e.is_active ? "" : '<p class="muted">Not used by the assistant</p>'}
        <div class="flex gap-2 border-t border-gray-200 pt-3"><button class="btn-outline btn-sm" data-edit="${e.id}">Edit</button><button class="btn-danger btn-sm" data-delete="${e.id}">Delete</button></div>
      </div>`).join("") || '<p class="empty md:col-span-2">No entries yet.</p>';
  }
  onSubmit(form, async (data) => {
    data.sort_order = Number(data.sort_order || 100);
    data.is_active = form.elements.is_active.checked;
    if (editing) await api(`/assistant/entries/${editing}`, { method: "PUT", body: data });
    else await api("/assistant/entries", { method: "POST", body: data });
    toast("Saved");
    resetForm();
    await load();
  });
  $("entry-clear").addEventListener("click", resetForm);
  $("entry-list").addEventListener("click", async (e) => {
    const edit = e.target.closest("[data-edit]");
    const del = e.target.closest("[data-delete]");
    try {
      if (edit) {
        const x = entries.find((y) => String(y.id) === edit.dataset.edit);
        editing = x.id;
        for (const key of ["title", "kind", "content", "sort_order"]) form.elements[key].value = x[key];
        form.elements.is_active.checked = x.is_active;
        $("entry-title").textContent = "Edit entry";
        form.scrollIntoView({ behavior: "smooth" });
      } else if (del && confirm("Delete this entry?")) {
        await api(`/assistant/entries/${del.dataset.delete}`, { method: "DELETE" });
        await load();
      }
    } catch (error) {
      toast(error.message, "error");
    }
  });
  await load();
})();
