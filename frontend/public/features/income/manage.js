/* Page logic for admins: record sales and expenses, manage products and projects, and read reports. */
(async () => {
  const { user } = await initPage({ admin: true });
  const $ = (id) => document.getElementById(id);
  const showError = (error) => toast(error.message, "error");
  const today = new Date().toLocaleDateString("en-CA");
  const forms = { sale: $("sale-form"), expense: $("expense-form"), product: $("product-form"), report: $("report-form"), project: $("project-form") };
  let projects = [];
  let products = [];
  let editingProduct = null;
  let editingProject = null;

  fillSelect(forms.sale.elements.payment_method, PAYMENT_METHODS, { selected: "cash" });
  fillSelect(forms.expense.elements.category, EXPENSE_CATEGORIES, { placeholder: "Choose" });
  fillSelect(forms.project.elements.kind, KINDS, { placeholder: "Choose" });
  fillSelect(forms.project.elements.status, STATUSES, { selected: "active" });
  for (const input of [forms.sale.elements.sale_date, forms.expense.elements.expense_date, forms.project.elements.start_date]) {
    input.max = today;
    input.value = today;
  }
  const current = () => $("project-select").value;
  const needProject = () => { if (!current()) throw new Error("Create a project first"); return current(); };

  async function loadProjects(keep) {
    projects = await api("/income/projects");
    fillSelect($("project-select"), projects.map((p) => [String(p.id), p.name]), { selected: keep || undefined });
    if (keep) $("project-select").value = keep;
    const p = projects.find((x) => String(x.id) === current());
    $("project-state").innerHTML = p ? badge(p.status, STATUS_COLOR[p.status]) : "";
    $("project-list").innerHTML = projects.map((p) => `
      <div class="card"><div class="flex items-start justify-between gap-2"><h3 class="font-semibold">${esc(p.name)}</h3>${badge(p.status, STATUS_COLOR[p.status])}</div>
        <p class="muted">${esc(kindLabel(p.kind))} · started ${esc(p.start_date)}</p><div class="mt-2">${totalsRow(p)}</div>
        <div class="mt-3 flex gap-2"><button class="btn-outline btn-sm" data-edit-project="${p.id}">Edit</button>
          <button class="btn-danger btn-sm" data-delete-project="${p.id}">Delete</button></div></div>`).join("");
  }

  // ---------- Sales ----------
  const saleForm = forms.sale;
  const updateTotal = () => {
    const product = products.find((x) => String(x.id) === saleForm.elements.product_id.value);
    const price = Number(saleForm.elements.unit_price.value || (product ? product.unit_price : 0));
    $("sale-total").textContent = price ? `Total: ${taka(price * Number(saleForm.elements.quantity.value || 0))}` : "";
    $("item-box").classList.toggle("hidden", !!product);
    saleForm.elements.unit_price.placeholder = product ? taka(product.unit_price) : "price each";
  };
  ["product_id", "quantity", "unit_price"].forEach((name) => saleForm.elements[name].addEventListener("input", updateTotal));

  async function loadSales() {
    const id = needProject();
    const loaded = await api(`/income/projects/${id}/products`);
    if (id !== current()) return; // the project was changed meanwhile: this answer is out of date
    products = loaded;
    fillSelect(saleForm.elements.product_id, products.filter((p) => p.is_active).map((p) =>
      [String(p.id), `${p.name} (${taka(p.unit_price)}${p.stock === null ? "" : ", " + p.stock + " in stock"})`]), { placeholder: "Something else (type its name)" });
    updateTotal();
    const sales = await api(`/income/projects/${id}/sales`);
    if (id !== current()) return;
    $("sale-list").innerHTML = sales.map((s) => `
      <div class="card flex flex-wrap items-center justify-between gap-2 ${s.status === "voided" ? "opacity-60" : ""}">
        <div><p class="font-semibold ${s.status === "voided" ? "line-through" : ""}">${esc(s.item_name)} × ${s.quantity} = ${taka(s.total)} ${s.status === "voided" ? badge("voided", "red") : ""}</p>
          <p class="muted">${esc(s.sale_date)} · ${esc(label(s.payment_method))}${s.customer_name ? " · " + esc(s.customer_name) : ""}${s.note ? " · " + esc(s.note) : ""}${s.void_reason ? " · Voided: " + esc(s.void_reason) : ""}</p></div>
        ${s.status === "valid" ? `<button class="btn-outline btn-sm" data-void-sale="${s.id}">Void</button>` : ""}
      </div>`).join("") || '<p class="empty">No sales yet.</p>';
  }
  onSubmit(saleForm, async (data) => {
    const id = needProject();
    if (!data.product_id) delete data.product_id;
    else { data.product_id = Number(data.product_id); delete data.item_name; }
    await api(`/income/projects/${id}/sales`, { method: "POST", body: data });
    toast("Sale saved");
    saleForm.elements.quantity.value = 1;
    saleForm.elements.unit_price.value = "";
    await Promise.all([loadSales(), loadProjects(id)]);
  });
  $("sale-list").addEventListener("click", async (e) => {
    const button = e.target.closest("[data-void-sale]");
    if (!button) return;
    const reason = prompt("Why is this sale cancelled? It will stay in the list, marked as voided.");
    if (!reason || !reason.trim()) return;
    try {
      await api(`/income/sales/${button.dataset.voidSale}/void`, { method: "POST", body: { reason: reason.trim() } });
      await Promise.all([loadSales(), loadProjects(current())]);
    } catch (error) {
      showError(error);
    }
  });

  // ---------- Expenses ----------
  async function loadExpenses() {
    const id = needProject();
    const expenses = await api(`/income/projects/${id}/expenses`);
    if (id !== current()) return;
    $("expense-list").innerHTML = expenses.map((x) => `
      <div class="card flex flex-wrap items-center justify-between gap-2 ${x.status === "voided" ? "opacity-60" : ""}">
        <div><p class="font-semibold ${x.status === "voided" ? "line-through" : ""}">${taka(x.amount)} · ${esc(x.description)} ${x.status === "voided" ? badge("voided", "red") : ""}</p>
          <p class="muted">${esc(x.expense_date)} · ${esc(label(x.category))}${x.void_reason ? " · Voided: " + esc(x.void_reason) : ""}</p></div>
        ${x.status === "valid" ? `<button class="btn-outline btn-sm" data-void-expense="${x.id}">Void</button>` : ""}
      </div>`).join("") || '<p class="empty">No expenses yet.</p>';
  }
  onSubmit(forms.expense, async (data) => {
    const id = needProject();
    await api(`/income/projects/${id}/expenses`, { method: "POST", body: data });
    toast("Expense saved");
    forms.expense.elements.description.value = "";
    forms.expense.elements.amount.value = "";
    await Promise.all([loadExpenses(), loadProjects(id)]);
  });
  $("expense-list").addEventListener("click", async (e) => {
    const button = e.target.closest("[data-void-expense]");
    if (!button) return;
    const reason = prompt("Why is this expense cancelled? It will stay in the list, marked as voided.");
    if (!reason || !reason.trim()) return;
    try {
      await api(`/income/expenses/${button.dataset.voidExpense}/void`, { method: "POST", body: { reason: reason.trim() } });
      await Promise.all([loadExpenses(), loadProjects(current())]);
    } catch (error) {
      showError(error);
    }
  });

  // ---------- Products ----------
  function resetProduct() {
    editingProduct = null;
    forms.product.reset();
    $("product-title").textContent = "Add a product or service";
  }
  async function loadProducts() {
    const id = needProject();
    const loaded = await api(`/income/projects/${id}/products`);
    if (id !== current()) return;
    products = loaded;
    $("product-list").innerHTML = products.map((p) => `
      <div class="card flex items-center justify-between gap-2"><div><p class="font-semibold">${esc(p.name)} ${p.is_active ? "" : badge("hidden", "gray")}</p>
        <p class="muted">${taka(p.unit_price)} · ${p.stock === null ? "stock not counted" : p.stock + " in stock"}</p></div>
        <div class="flex gap-2"><button class="btn-outline btn-sm" data-edit-product="${p.id}">Edit</button><button class="btn-danger btn-sm" data-delete-product="${p.id}">Delete</button></div></div>`).join("")
      || '<p class="empty md:col-span-2">No products yet.</p>';
  }
  onSubmit(forms.product, async (data) => {
    const id = needProject();
    data.stock = data.stock === undefined ? null : data.stock;
    if (editingProduct) await api(`/income/products/${editingProduct}`, { method: "PUT", body: data });
    else await api(`/income/projects/${id}/products`, { method: "POST", body: data });
    toast("Saved");
    resetProduct();
    await loadProducts();
  });
  $("product-reset").addEventListener("click", resetProduct);
  $("product-list").addEventListener("click", async (e) => {
    const edit = e.target.closest("[data-edit-product]");
    const del = e.target.closest("[data-delete-product]");
    try {
      if (edit) {
        const p = products.find((x) => String(x.id) === edit.dataset.editProduct);
        editingProduct = p.id;
        forms.product.elements.name.value = p.name;
        forms.product.elements.unit_price.value = p.unit_price;
        forms.product.elements.stock.value = p.stock ?? "";
        forms.product.elements.is_active.checked = p.is_active;
        $("product-title").textContent = "Edit product";
        forms.product.scrollIntoView({ behavior: "smooth" });
      } else if (del && confirm("Delete this product? Products that were sold can only be hidden.")) {
        await api(`/income/products/${del.dataset.deleteProduct}`, { method: "DELETE" });
        await loadProducts();
      }
    } catch (error) {
      showError(error);
    }
  });

  // ---------- Report ----------
  const reportQuery = () => {
    const data = formData(forms.report);
    const params = { date_from: data.date_from, date_to: data.date_to };
    if (!data.all_projects) params.project_id = needProject();
    return params;
  };
  async function loadReport() {
    const r = await api("/income/report", { params: reportQuery() });
    const maxMonth = Math.max(1, ...r.by_month.flatMap((m) => [Number(m.revenue), Number(m.expenses)]));
    const bar = (value, color) => `<div class="h-3 rounded ${color}" style="width:${Math.round((Number(value) / maxMonth) * 100)}%"></div>`;
    $("report").innerHTML = `
      <div class="grid gap-3 sm:grid-cols-4">
        ${[["Sales", taka(r.revenue), ""], ["Expenses", taka(r.expenses), ""], [Number(r.profit) < 0 ? "Loss" : "Profit", taka(r.profit), profitClass(r.profit)],
           ["Margin", r.margin_percent === null ? "-" : r.margin_percent + "%", ""]]
          .map(([k, v, c]) => `<div class="card"><p class="muted">${k}</p><p class="text-2xl font-bold ${c || "text-emerald-800"}">${v}</p></div>`).join("")}
      </div>
      <div class="card mt-4"><h2 class="section-title">By month</h2>
        <div class="mt-2 space-y-3">${r.by_month.map((m) => `<div><div class="flex justify-between text-sm"><span>${esc(m.month)}</span>
          <span>${taka(m.revenue)} sales · ${taka(m.expenses)} expenses · <b class="${profitClass(m.profit)}">${taka(m.profit)}</b></span></div>
          ${bar(m.revenue, "bg-emerald-600")}<div class="mt-1"></div>${bar(m.expenses, "bg-amber-500")}</div>`).join("") || '<p class="muted">Nothing in this period.</p>'}</div>
        <p class="muted mt-2"><span class="inline-block h-2 w-4 rounded bg-emerald-600"></span> sales &nbsp; <span class="inline-block h-2 w-4 rounded bg-amber-500"></span> expenses</p></div>
      <div class="mt-4 grid gap-4 md:grid-cols-3">
        <div class="card"><h2 class="section-title">Where the money went</h2>${list(r.expenses_by_category, (x) => label(x.name))}</div>
        <div class="card"><h2 class="section-title">Best sellers</h2>${list(r.top_items, (x) => `${x.name} (${x.quantity})`)}</div>
        <div class="card"><h2 class="section-title">Paid by</h2>${list(r.by_payment_method, (x) => label(x.name))}</div>
      </div>`;
  }
  const list = (rows, name) => rows.length ? `<ul class="mt-2 space-y-1 text-sm">${rows.map((x) => `<li class="flex justify-between gap-2"><span>${esc(name(x))}</span><b>${taka(x.amount)}</b></li>`).join("")}</ul>` : '<p class="muted mt-2">Nothing yet.</p>';
  onSubmit(forms.report, loadReport);
  async function download(what) {
    // The login token must be sent, so the file is fetched here and then saved.
    const params = reportQuery();
    const query = new URLSearchParams(Object.entries(params).filter(([, v]) => v)).toString();
    try {
      const response = await fetch(`/api/income/export/${what}.csv?${query}`, { headers: { Authorization: "Bearer " + Auth.token } });
      if (!response.ok) throw new Error("The file could not be created");
      const link = document.createElement("a");
      link.href = URL.createObjectURL(await response.blob());
      link.download = what + ".csv";
      link.click();
      URL.revokeObjectURL(link.href);
    } catch (error) {
      showError(error);
    }
  }
  $("export-sales").addEventListener("click", () => download("sales"));
  $("export-expenses").addEventListener("click", () => download("expenses"));

  // ---------- Projects ----------
  function resetProject() {
    editingProject = null;
    forms.project.reset();
    forms.project.elements.start_date.value = today;
    $("project-title").textContent = "Start a project";
  }
  onSubmit(forms.project, async (data) => {
    const saved = editingProject
      ? await api(`/income/projects/${editingProject}`, { method: "PUT", body: data })
      : await api("/income/projects", { method: "POST", body: data });
    toast("Saved");
    resetProject();
    await loadProjects(String(saved.id));
  });
  $("project-reset").addEventListener("click", resetProject);
  $("project-list").addEventListener("click", async (e) => {
    const edit = e.target.closest("[data-edit-project]");
    const del = e.target.closest("[data-delete-project]");
    try {
      if (edit) {
        const p = projects.find((x) => String(x.id) === edit.dataset.editProject);
        editingProject = p.id;
        for (const key of ["name", "kind", "description", "start_date", "status"]) forms.project.elements[key].value = p[key];
        $("project-title").textContent = "Edit project";
        forms.project.scrollIntoView({ behavior: "smooth" });
      } else if (del && confirm("Delete this project? Projects with sales or expenses cannot be deleted. Close them instead.")) {
        await api(`/income/projects/${del.dataset.deleteProject}`, { method: "DELETE" });
        await loadProjects();
      }
    } catch (error) {
      showError(error);
    }
  });

  await loadProjects();
  let tab = "sales";
  const refresh = () => ({ sales: loadSales, expenses: loadExpenses, products: loadProducts, report: loadReport, projects: async () => {} }[tab])().catch(showError);
  $("project-select").addEventListener("change", async () => { await loadProjects(current()); refresh(); });
  initTabs((name) => {
    tab = name;
    $("project-bar").classList.toggle("hidden", name === "projects" || (name === "report" && forms.report.elements.all_projects.checked));
    refresh();
  });
})();
