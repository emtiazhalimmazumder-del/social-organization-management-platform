/* Page logic for admins: confirm donations, manage campaigns and read reports. */
(async () => {
  const { user } = await initPage({ admin: true });
  const $ = (id) => document.getElementById(id);
  const showError = (error) => toast(error.message, "error");
  const donationFilters = $("donation-filters");
  const campaignForm = $("campaign-form");
  const reportFilters = $("report-filters");
  let campaigns = [];
  let editing = null;

  fillSelect(donationFilters.elements.status, [["pending", "Waiting for confirmation"], ["confirmed", "Confirmed"], ["rejected", "Rejected"], ["", "All statuses"]], { selected: "pending" });
  fillSelect(donationFilters.elements.method, METHODS, { placeholder: "Any method" });
  fillSelect(campaignForm.elements.category, CATEGORIES, { placeholder: "Choose" });
  campaignForm.elements.deadline.min = new Date().toLocaleDateString("en-CA");

  async function loadCampaignChoices() {
    campaigns = await api("/campaigns", { params: { status: "all" } });
    const options = campaigns.map((c) => [String(c.id), c.title]);
    fillSelect(donationFilters.elements.campaign_id, options, { placeholder: "All campaigns", selected: donationFilters.elements.campaign_id.value });
    fillSelect(reportFilters.elements.campaign_id, options, { placeholder: "All campaigns", selected: reportFilters.elements.campaign_id.value });
  }

  // ---------- Donations ----------
  async function loadDonations() {
    const donations = await api("/donations", { params: formData(donationFilters) });
    $("donation-list").innerHTML = donations.map((d) => `
      <div class="card">
        <div class="flex flex-wrap items-start justify-between gap-2">
          <p class="font-semibold">${money(d.amount)} · ${esc(d.donor_name)}
            ${d.is_anonymous ? badge("anonymous", "gray") : ""} ${badge(d.status, DONATION_COLOR[d.status])}</p>
          <p class="muted">${esc(formatDate(d.created_at))}</p>
        </div>
        <p class="text-sm">${esc(d.campaign_title)}</p>
        <p class="muted">${esc(methodLabel(d.method))}${d.transaction_ref ? " · " + esc(d.transaction_ref) : ""}
          · ${esc(d.donor_email || "account deleted")}${d.donor_phone ? " · " + esc(d.donor_phone) : ""}</p>
        ${d.message ? `<p class="mt-1 text-sm">“${esc(d.message)}”</p>` : ""}
        ${d.admin_note ? `<p class="mt-1 text-sm">Note: ${esc(d.admin_note)}</p>` : ""}
        ${d.receipt_no ? `<p class="mt-1 text-sm text-emerald-800">Receipt ${esc(d.receipt_no)}</p>` : ""}
        ${d.status === "pending" ? `
          <div class="mt-3 flex gap-2">
            <button class="btn-primary btn-sm" data-decide="confirmed" data-id="${d.id}">Confirm payment received</button>
            <button class="btn-danger btn-sm" data-decide="rejected" data-id="${d.id}">Reject</button>
          </div>` : ""}
      </div>`).join("") || '<p class="empty">No donations match.</p>';
  }

  $("donation-list").addEventListener("click", async (e) => {
    const button = e.target.closest("[data-decide]");
    if (!button) return;
    const body = { status: button.dataset.decide };
    if (body.status === "confirmed") {
      if (!confirm("Confirm that this payment arrived? This cannot be undone.")) return;
    } else {
      const reason = prompt("Why is this donation rejected? The donor will see this note.");
      if (!reason || !reason.trim()) return;
      body.admin_note = reason.trim();
    }
    try {
      await api(`/donations/${button.dataset.id}`, { method: "PATCH", body });
      toast(body.status === "confirmed" ? "Donation confirmed. A receipt was e-mailed if e-mail is set up." : "Donation rejected");
      await Promise.all([loadDonations(), loadCampaigns()]);
    } catch (error) {
      showError(error);
    }
  });

  $("export").addEventListener("click", async () => {
    // The login token must be sent, so the file is fetched here and then saved.
    const query = new URLSearchParams(Object.entries(formData(donationFilters))).toString();
    try {
      const response = await fetch(`/api/donation-reports/donations.csv?${query}`, { headers: { Authorization: "Bearer " + Auth.token } });
      if (!response.ok) throw new Error("The file could not be created");
      const link = document.createElement("a");
      link.href = URL.createObjectURL(await response.blob());
      link.download = "donations.csv";
      link.click();
      URL.revokeObjectURL(link.href);
    } catch (error) {
      showError(error);
    }
  });

  // ---------- Campaigns ----------
  function resetCampaignForm() {
    editing = null;
    campaignForm.reset();
    $("campaign-title").textContent = "Create a campaign";
  }

  async function loadCampaigns() {
    await loadCampaignChoices();
    $("campaign-list").innerHTML = campaigns.map((c) => `
      <div class="card">
        <p class="font-semibold">${esc(c.title)} ${badge(c.status, c.status === "active" ? "green" : "gray")}</p>
        <div class="mt-2">${progressBar(c.percent)}</div>
        <p class="muted mt-1">${money(c.raised_amount)} of ${money(c.goal_amount)} (${c.percent}%) · ${c.donations_count} confirmed · ${esc(deadlineText(c))}</p>
        <div class="mt-3 flex flex-wrap gap-2">
          <button class="btn-outline btn-sm" data-edit="${c.id}">Edit</button>
          <button class="btn-outline btn-sm" data-status="${c.status === "active" ? "closed" : "active"}" data-id="${c.id}">${c.status === "active" ? "Close" : "Reopen"}</button>
          <button class="btn-danger btn-sm" data-delete="${c.id}">Delete</button>
        </div>
      </div>`).join("") || '<p class="empty md:col-span-2">No campaigns yet.</p>';
  }

  onSubmit(campaignForm, async (data) => {
    await api(editing ? `/campaigns/${editing}` : "/campaigns", { method: editing ? "PUT" : "POST", body: data });
    toast("Campaign saved");
    resetCampaignForm();
    await loadCampaigns();
  });
  $("campaign-reset").addEventListener("click", resetCampaignForm);

  $("campaign-list").addEventListener("click", async (e) => {
    const edit = e.target.closest("[data-edit]");
    const status = e.target.closest("[data-status]");
    const remove = e.target.closest("[data-delete]");
    try {
      if (edit) {
        const c = campaigns.find((x) => x.id === Number(edit.dataset.edit));
        resetCampaignForm();
        editing = c.id;
        for (const name of ["title", "description", "category", "goal_amount", "payment_info"]) campaignForm.elements[name].value = c[name];
        campaignForm.elements.deadline.value = c.deadline || "";
        $("campaign-title").textContent = `Edit: ${c.title}`;
        campaignForm.scrollIntoView({ behavior: "smooth" });
      } else if (status) {
        await api(`/campaigns/${status.dataset.id}/status`, { method: "PATCH", body: { status: status.dataset.status } });
        await loadCampaigns();
      } else if (remove && confirm("Delete this campaign? This only works if it has no donations.")) {
        await api(`/campaigns/${remove.dataset.delete}`, { method: "DELETE" });
        resetCampaignForm();
        await loadCampaigns();
      }
    } catch (error) {
      showError(error);
    }
  });

  // ---------- Reports ----------
  const stat = (title, value) => `<div class="card"><p class="muted">${esc(title)}</p><p class="mt-1 text-2xl font-bold text-emerald-800">${esc(value)}</p></div>`;

  async function loadReport() {
    const r = await api("/donation-reports/summary", { params: formData(reportFilters) });
    $("report-period").textContent = `Confirmed donations from ${r.period.from} to ${r.period.to}.`;
    const t = r.totals;
    const maxDay = Math.max(...r.by_day.map((d) => d.amount), 1);
    const maxMethod = Math.max(...r.by_method.map((m) => m.amount), 1);
    $("report").innerHTML = `
      <div class="grid grid-cols-2 gap-4 lg:grid-cols-5">
        ${stat("Raised", money(t.raised))}${stat("Donations", t.donations)}${stat("Donors", t.donors)}
        ${stat("Average donation", money(t.average))}${stat("Waiting for confirmation", `${t.pending_count} (${money(t.pending_amount)})`)}
      </div>
      <div class="card mt-4">
        <h2 class="section-title">Donations per day</h2>
        <div class="flex h-40 items-end gap-px" role="img" aria-label="Bar chart of donations per day">
          ${r.by_day.map((d) => `<div class="min-h-px flex-1 rounded-t bg-emerald-600" style="height:${Math.round(d.amount * 100 / maxDay)}%"
              title="${esc(d.date)}: ${esc(money(d.amount))} (${d.count})"></div>`).join("")}
        </div>
        <div class="muted mt-1 flex justify-between"><span>${esc(r.period.from)}</span><span>${esc(r.period.to)}</span></div>
      </div>
      <div class="mt-4 grid gap-4 lg:grid-cols-2">
        <div class="card">
          <h2 class="section-title">By campaign</h2>
          ${r.by_campaign.map((c) => `
            <div class="mb-3">
              <p class="text-sm font-medium">${esc(c.title)}</p>
              ${progressBar(Math.round(c.total_raised * 100 / c.goal_amount))}
              <p class="muted">${money(c.total_raised)} of ${money(c.goal_amount)} in total · ${money(c.period_raised)} in this period (${c.period_count})</p>
            </div>`).join("") || '<p class="muted">No campaigns.</p>'}
        </div>
        <div class="space-y-4">
          <div class="card">
            <h2 class="section-title">By payment method</h2>
            ${r.by_method.map((m) => `
              <div class="mb-2"><p class="text-sm">${esc(methodLabel(m.method))}: <b>${money(m.amount)}</b> (${m.count})</p>
                <div class="h-2 rounded-full bg-emerald-600" style="width:${Math.round(m.amount * 100 / maxMethod)}%"></div></div>`).join("")
              || '<p class="muted">No donations in this period.</p>'}
          </div>
          <div class="card">
            <h2 class="section-title">Top donors</h2>
            ${r.top_donors.map((d, i) => `<p class="text-sm">${i + 1}. ${esc(d.name)}: <b>${money(d.amount)}</b> (${d.count})</p>`).join("")
              || '<p class="muted">No donors in this period.</p>'}
            ${r.anonymous.count ? `<p class="muted mt-2">Anonymous donors: ${money(r.anonymous.amount)} (${r.anonymous.count})</p>` : ""}
          </div>
        </div>
      </div>`;
  }

  onSubmit(reportFilters, loadReport);
  onSubmit(donationFilters, loadDonations);
  await loadCampaignChoices();
  initTabs((tab) => {
    const loader = { donations: loadDonations, campaigns: loadCampaigns, reports: loadReport }[tab];
    loader().catch(showError);
  });
})();
