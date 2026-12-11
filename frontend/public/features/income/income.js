/* Page logic: every member can see what each project earns, spends and makes in profit. */
(async () => {
  const { user } = await initPage();
  const $ = (id) => document.getElementById(id);
  if (!user) {
    $("login-note").innerHTML = '<a class="link" href="/login.html?next=/features/income/">Log in</a> to see how our income projects are doing.';
    $("login-note").classList.remove("hidden");
    return;
  }
  if (user.role === "admin") $("manage-link").classList.remove("hidden");
  const filters = $("filters");
  filters.classList.remove("hidden");
  fillSelect(filters.elements.kind, KINDS, { placeholder: "All types" });
  fillSelect(filters.elements.status, STATUSES, { placeholder: "All statuses" });

  async function load() {
    const projects = await api("/income/projects", { params: formData(filters) });
    const sum = (key) => projects.reduce((total, p) => total + Number(p[key]), 0);
    $("overall").classList.toggle("hidden", !projects.length);
    $("overall").innerHTML = `<h2 class="section-title">All shown projects together</h2><div class="mt-2">${totalsRow({
      revenue: sum("revenue"), expenses: sum("expenses"), profit: sum("profit"), margin_percent: null })}</div>`;
    $("project-list").innerHTML = projects.map((p) => `
      <div class="card">
        <div class="flex items-start justify-between gap-2"><h3 class="font-semibold">${esc(p.name)}</h3>${badge(p.status, STATUS_COLOR[p.status])}</div>
        <p class="muted mt-1">${esc(kindLabel(p.kind))} · started ${esc(p.start_date)} · ${p.sales_count} sale(s)</p>
        <p class="mt-2 text-sm">${esc(p.description)}</p>
        <div class="mt-3">${totalsRow(p)}</div>
      </div>`).join("") || '<p class="empty md:col-span-2">No projects match.</p>';
  }
  onSubmit(filters, load);
  load().catch((error) => toast(error.message, "error"));
})();
