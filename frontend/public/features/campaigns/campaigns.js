/* Page logic: browse campaigns, donate, and see my own donations. */
(async () => {
  const { user } = await initPage();
  const $ = (id) => document.getElementById(id);
  const showError = (error) => toast(error.message, "error");
  if (user && user.role === "admin") $("manage-link").classList.remove("hidden");
  const id = new URLSearchParams(location.search).get("campaign");
  if (id && /^\d+$/.test(id)) await detailPage(id);
  else await listPage();

  // ---------- Campaign list ----------
  async function listPage() {
    const filters = $("filters");
    fillSelect(filters.elements.category, CATEGORIES, { placeholder: "All categories" });
    fillSelect(filters.elements.status, [["active", "Active"], ["closed", "Closed"], ["all", "All"]], { selected: "active" });

    async function loadCampaigns() {
      const campaigns = await api("/campaigns", { params: formData(filters) });
      $("campaign-list").innerHTML = campaigns.map(campaignCard).join("")
        || '<p class="empty sm:col-span-2 lg:col-span-3">No campaigns match.</p>';
    }

    async function loadMine() {
      if (!user) {
        $("mine-list").innerHTML = '<p class="empty"><a class="link" href="/login.html?next=/features/campaigns/%23mine">Log in</a> to see your donations.</p>';
        return;
      }
      const donations = await api("/donations/mine");
      const total = donations.filter((d) => d.status === "confirmed").reduce((sum, d) => sum + d.amount, 0);
      $("mine-summary").classList.toggle("hidden", !donations.length);
      $("mine-summary").innerHTML = `<p class="muted">Total confirmed</p><p class="text-2xl font-bold text-emerald-800">${money(total)}</p>`;
      $("mine-list").innerHTML = donations.map((d) => `
        <div class="card flex flex-wrap items-center justify-between gap-3">
          <div>
            <p class="font-semibold">${money(d.amount)} to ${esc(d.campaign_title)} ${badge(d.status, DONATION_COLOR[d.status])}</p>
            <p class="muted">${esc(methodLabel(d.method))}${d.transaction_ref ? " · " + esc(d.transaction_ref) : ""} · ${esc(formatDate(d.created_at))}</p>
            ${d.admin_note ? `<p class="mt-1 text-sm">Note from admin: ${esc(d.admin_note)}</p>` : ""}
          </div>
          ${d.receipt_no ? `<a class="btn-outline btn-sm" href="/features/campaigns/receipt.html?id=${d.id}">Receipt ${esc(d.receipt_no)}</a>` : ""}
        </div>`).join("") || '<p class="empty">You have not donated yet.</p>';
    }

    onSubmit(filters, loadCampaigns);
    initTabs((tab) => (tab === "mine" ? loadMine() : loadCampaigns()).catch(showError));
  }

  // ---------- One campaign ----------
  async function detailPage(campaignId) {
    $("list-view").classList.add("hidden");
    $("detail-view").classList.remove("hidden");
    const form = $("donate-form");
    fillSelect(form.elements.method, METHODS, { placeholder: "Choose" });

    let c;
    try {
      c = await api(`/campaigns/${campaignId}`);
    } catch (error) {
      $("detail-info").innerHTML = `<p>${esc(error.message)}</p>`;
      return;
    }
    $("detail-info").innerHTML = `
      <div class="flex items-start justify-between gap-2">
        <h2 class="text-2xl font-bold">${esc(c.title)}</h2>${badge(c.category, "blue")}
      </div>
      <p class="mt-3 whitespace-pre-line">${esc(c.description)}</p>
      <div class="mt-5">${progressBar(c.percent)}</div>
      <div class="mt-2 flex flex-wrap justify-between gap-2">
        <span class="text-lg"><b>${money(c.raised_amount)}</b> raised of ${money(c.goal_amount)}</span>
        <span class="font-semibold text-emerald-800">${c.percent}%</span>
      </div>
      <p class="muted mt-1">${c.donations_count} donation(s) · ${esc(deadlineText(c))}</p>`;
    $("detail-donors").innerHTML = c.recent_donors.map((d) => `
      <p class="text-sm"><b>${esc(d.name)}</b> donated ${money(d.amount)}
        <span class="muted">${esc(formatDate(d.created_at))}</span>
        ${d.message ? `<br><span class="muted">“${esc(d.message)}”</span>` : ""}</p>`).join("")
      || '<p class="muted">Be the first to donate.</p>';

    if (!c.is_open) {
      $("donate-closed").classList.remove("hidden");
      return;
    }
    if (!user) {
      $("donate-login").innerHTML = `<a class="link" href="/login.html?next=${encodeURIComponent(location.pathname + location.search)}">Log in</a>
        or <a class="link" href="/register.html">register</a> to donate.`;
      $("donate-login").classList.remove("hidden");
      return;
    }
    form.classList.remove("hidden");
    $("payment-info").textContent = c.payment_info;
    form.elements.transaction_ref.required = true;
    form.elements.method.addEventListener("change", () => {
      const cash = form.elements.method.value === "cash";
      $("ref-box").classList.toggle("hidden", cash);
      form.elements.transaction_ref.required = !cash;
    });
    form.querySelectorAll("[data-amount]").forEach((button) =>
      button.addEventListener("click", () => (form.elements.amount.value = button.dataset.amount)));

    onSubmit(form, async (data) => {
      if (data.method === "cash") delete data.transaction_ref;
      const donation = await api(`/campaigns/${c.id}/donations`, { method: "POST", body: data });
      form.classList.add("hidden");
      $("donate-done").innerHTML = `
        <p class="font-semibold">Thank you! Your donation of ${money(donation.amount)} was recorded.</p>
        <p class="mt-1 text-sm">It is <b>pending</b> until an admin confirms the payment. You will see it, with a receipt, under My donations.</p>
        <a class="link mt-2 inline-block" href="/features/campaigns/#mine">Go to My donations</a>`;
      $("donate-done").classList.remove("hidden");
    });
  }
})();
