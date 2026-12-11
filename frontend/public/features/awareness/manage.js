/* Page logic for admins: keep the support directory correct and write articles. */
(async () => {
  await initPage({ admin: true });
  const $ = (id) => document.getElementById(id);
  const showError = (error) => toast(error.message, "error");
  const resourceForm = $("resource-form");
  const articleForm = $("article-form");
  let resources = [];
  let articles = [];
  let editingResource = null;
  let editingArticle = null;
  fillSelect(resourceForm.elements.kind, RESOURCE_KINDS, { placeholder: "Choose" });
  fillSelect(articleForm.elements.category, ARTICLE_CATEGORIES, { placeholder: "Choose" });

  // ---------- Resources ----------
  function resetResource() {
    editingResource = null;
    resourceForm.reset();
    $("resource-title").textContent = "Add a support service";
  }
  async function loadResources() {
    resources = await api("/awareness/resources", { params: { include_hidden: true } });
    $("resource-list").innerHTML = resources.map((r) => resourceCard(r, "", `${r.is_active ? "" : '<p class="muted mt-2">Hidden from the public</p>'}
        <div class="mt-3 flex flex-wrap gap-2 border-t border-gray-200 pt-3">
          <button class="btn-${r.is_verified ? "outline" : "primary"} btn-sm" data-verify="${r.id}" data-on="${r.is_verified ? "0" : "1"}">${r.is_verified ? "Withdraw check" : "Mark as checked"}</button>
          <button class="btn-outline btn-sm" data-edit-resource="${r.id}">Edit</button><button class="btn-danger btn-sm" data-delete-resource="${r.id}">Delete</button></div>`)).join("");
  }
  onSubmit(resourceForm, async (data) => {
    for (const key of ["phone", "website", "hours"]) if (data[key] === undefined) data[key] = "";
    if (editingResource) await api(`/awareness/resources/${editingResource}`, { method: "PUT", body: data });
    else await api("/awareness/resources", { method: "POST", body: data });
    toast("Saved");
    resetResource();
    await loadResources();
  });
  $("resource-clear").addEventListener("click", resetResource);
  $("resource-list").addEventListener("click", async (e) => {
    const verify = e.target.closest("[data-verify]");
    const edit = e.target.closest("[data-edit-resource]");
    const del = e.target.closest("[data-delete-resource]");
    try {
      if (verify) {
        if (verify.dataset.on === "1" && !confirm("Have you checked that the name, phone number and details are correct?")) return;
        await api(`/awareness/resources/${verify.dataset.verify}/verify`, { method: "POST", params: { verified: verify.dataset.on === "1" } });
        await loadResources();
      } else if (edit) {
        const r = resources.find((x) => String(x.id) === edit.dataset.editResource);
        editingResource = r.id;
        for (const key of ["name", "kind", "description", "phone", "website", "area", "hours"]) resourceForm.elements[key].value = r[key];
        resourceForm.elements.is_active.checked = r.is_active;
        $("resource-title").textContent = "Edit support service";
        resourceForm.scrollIntoView({ behavior: "smooth" });
      } else if (del && confirm("Delete this entry?")) {
        await api(`/awareness/resources/${del.dataset.deleteResource}`, { method: "DELETE" });
        await loadResources();
      }
    } catch (error) {
      showError(error);
    }
  });

  // ---------- Articles ----------
  function resetArticle() {
    editingArticle = null;
    articleForm.reset();
    $("article-title").textContent = "Write an article";
  }
  async function loadArticles() {
    articles = await api("/awareness/articles", { params: { include_drafts: true } });
    $("article-list").innerHTML = articles.map((a) => `
      <div class="card"><div class="flex items-start justify-between gap-2"><h3 class="font-semibold">${esc(a.title)}</h3>
        <span>${badge(categoryLabel(a.category), "blue")} ${a.is_published ? "" : badge("draft", "amber")}</span></div>
        <p class="muted mt-1">${esc(a.summary)}</p>
        <div class="mt-3 flex gap-2"><a class="btn-outline btn-sm" href="/features/awareness/?article=${a.id}">View</a>
          <button class="btn-outline btn-sm" data-edit-article="${a.id}">Edit</button><button class="btn-danger btn-sm" data-delete-article="${a.id}">Delete</button></div></div>`).join("");
  }
  onSubmit(articleForm, async (data) => {
    data.audience = data.audience || "all";
    if (editingArticle) await api(`/awareness/articles/${editingArticle}`, { method: "PUT", body: data });
    else await api("/awareness/articles", { method: "POST", body: data });
    toast("Saved");
    resetArticle();
    await loadArticles();
  });
  $("article-clear").addEventListener("click", resetArticle);
  $("article-list").addEventListener("click", async (e) => {
    const edit = e.target.closest("[data-edit-article]");
    const del = e.target.closest("[data-delete-article]");
    try {
      if (edit) {
        const a = await api(`/awareness/articles/${edit.dataset.editArticle}`);
        editingArticle = a.id;
        for (const key of ["title", "category", "audience", "summary", "body"]) articleForm.elements[key].value = a[key];
        articleForm.elements.is_published.checked = a.is_published;
        $("article-title").textContent = "Edit article";
        articleForm.scrollIntoView({ behavior: "smooth" });
      } else if (del && confirm("Delete this article?")) {
        await api(`/awareness/articles/${del.dataset.deleteArticle}`, { method: "DELETE" });
        await loadArticles();
      }
    } catch (error) {
      showError(error);
    }
  });

  initTabs((tab) => ({ resources: loadResources, articles: loadArticles }[tab])().catch(showError));
})();
