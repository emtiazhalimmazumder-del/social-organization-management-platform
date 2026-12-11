/* Page logic: read articles, get suggestions, find support and browse the directory. */
(async () => {
  const { user } = await initPage();
  const $ = (id) => document.getElementById(id);
  const showError = (error) => toast(error.message, "error");
  if (user && user.role === "admin") $("manage-link").classList.remove("hidden");

  // ---------- One article ----------
  const articleId = new URLSearchParams(location.search).get("article");
  if (articleId && /^\d+$/.test(articleId)) {
    $("main-view").classList.add("hidden");
    $("reader").classList.remove("hidden");
    try {
      const a = await api(`/awareness/articles/${articleId}`);
      $("reader").innerHTML = `
        <a class="link" href="/features/awareness/">&larr; All articles</a>
        <article class="card space-y-3">
          <div class="flex items-start justify-between gap-2"><h2 class="text-2xl font-bold">${esc(a.title)}</h2>${badge(categoryLabel(a.category), "blue")}</div>
          <p class="muted">${esc(a.summary)}</p>
          <div class="space-y-3 leading-relaxed">${renderText(a.body)}</div>
          <p class="muted">${esc(DISCLAIMER)} Updated ${esc(formatDate(a.updated_at))}.</p>
          <a class="btn-outline btn-sm" href="/features/awareness/#directory">Find support</a>
        </article>`;
    } catch (error) {
      $("reader").innerHTML = `<a class="link" href="/features/awareness/">&larr; All articles</a><p class="empty">${esc(error.message)}</p>`;
    }
    return;
  }

  // ---------- Learn ----------
  const articleFilters = $("article-filters");
  fillSelect(articleFilters.elements.category, ARTICLE_CATEGORIES, { placeholder: "All topics" });
  async function loadArticles() {
    const articles = await api("/awareness/articles", { params: formData(articleFilters) });
    $("article-list").innerHTML = articles.map((a) => articleCard(a)).join("") || '<p class="empty sm:col-span-2 lg:col-span-3">No articles match.</p>';
  }
  onSubmit(articleFilters, loadArticles);

  // ---------- Suggestions for me ----------
  const personalizeForm = $("personalize-form");
  fillSelect(personalizeForm.elements.audience, AUDIENCE_OPTIONS, { placeholder: "Choose" });
  onSubmit(personalizeForm, async (data) => {
    $("personalize-result").innerHTML = '<p class="muted">Choosing articles for you...</p>';
    const r = await api("/awareness/personalize", { method: "POST", body: data });
    $("personalize-result").innerHTML = `
      ${r.message ? `<div class="card border-emerald-300 bg-emerald-50"><p>${esc(r.message)}</p><p class="muted mt-1">Written by Groq AI from our articles. AI can make mistakes.</p></div>` : ""}
      ${r.note ? `<p class="rounded-lg bg-amber-50 p-3 text-sm">${esc(r.note)}</p>` : ""}
      <div class="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">${r.picks.map((p) => articleCard(p.article, p.reason)).join("")}</div>
      ${r.picks.length ? "" : '<p class="empty">No articles found.</p>'}
      <p class="muted">${esc(DISCLAIMER)}</p>`;
  });

  // ---------- Find help ----------
  onSubmit($("help-form"), async (data) => {
    $("help-result").innerHTML = '<p class="muted">Looking for support...</p>';
    const r = await api("/awareness/find-help", { method: "POST", body: data });
    $("help-result").innerHTML = `
      ${r.urgent ? `<div class="rounded-lg border border-red-300 bg-red-50 p-4" role="alert"><p class="font-bold text-red-900">What you describe may be urgent.</p>
        <p class="text-sm text-red-900">If you or someone else is in danger, call 999 now. You can also call the helplines below. You do not have to face this alone.</p></div>` : ""}
      ${r.message ? `<div class="card border-emerald-300 bg-emerald-50"><p>${esc(r.message)}</p><p class="muted mt-1">Written by Groq AI. AI can make mistakes.</p></div>` : ""}
      ${r.note ? `<p class="rounded-lg bg-amber-50 p-3 text-sm">${esc(r.note)}</p>` : ""}
      <h3 class="section-title">Suggested for what you described</h3>
      <div class="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">${r.picks.map((p) => resourceCard(p.resource, p.reason)).join("") || '<p class="empty">No match found. Try the emergency and helpline numbers below.</p>'}</div>
      <h3 class="section-title">Emergency and helplines</h3>
      <div class="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">${r.emergency.map((e) => resourceCard(e)).join("")}</div>
      <p class="muted">${esc(DISCLAIMER)}</p>`;
    if (r.urgent) $("help-result").scrollIntoView({ behavior: "smooth" });
  });

  // ---------- Directory ----------
  const resourceFilters = $("resource-filters");
  fillSelect(resourceFilters.elements.kind, RESOURCE_KINDS, { placeholder: "All types" });
  async function loadResources() {
    const resources = await api("/awareness/resources", { params: formData(resourceFilters) });
    $("resource-list").innerHTML = resources.map((r) => resourceCard(r)).join("") || '<p class="empty sm:col-span-2 lg:col-span-3">Nothing listed.</p>';
  }
  onSubmit(resourceFilters, loadResources);

  initTabs((tab) => ({ learn: loadArticles, foryou: async () => {}, help: async () => {}, directory: loadResources }[tab])().catch(showError));
})();
