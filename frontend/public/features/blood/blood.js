/* Page logic for blood donation. */
const GROUPS = ["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"].map((g) => [g, g]);
const URGENCY_COLOR = { normal: "gray", urgent: "amber", critical: "red" };
const STATUS_COLOR = { open: "blue", fulfilled: "green", cancelled: "gray" };

// Management codes of requests posted from this browser, so guests can manage them later.
const Codes = {
  all() { try { return JSON.parse(localStorage.getItem("somp_blood_codes")) || {}; } catch { return {}; } },
  get(id) { return this.all()[id]; },
  save(id, code) { localStorage.setItem("somp_blood_codes", JSON.stringify({ ...this.all(), [id]: code })); },
};
const codeHeader = (id) => (Codes.get(id) ? { "X-Manage-Code": Codes.get(id) } : {});

(async () => {
  const { user, meta } = await initPage();
  const $ = (id) => document.getElementById(id);
  const searchForm = $("donor-search");
  const filterForm = $("request-filter");
  const requestForm = $("request-form");
  const donorForm = $("donor-form");

  fillSelect(searchForm.elements.blood_group, GROUPS, { placeholder: "Any blood group" });
  fillSelect(filterForm.elements.blood_group, GROUPS, { placeholder: "Any blood group" });
  fillSelect(requestForm.elements.blood_group, GROUPS, { placeholder: "Choose" });
  fillSelect(donorForm.elements.blood_group, GROUPS, { placeholder: "Choose" });
  [searchForm, filterForm].forEach((f) => fillSelect(f.elements.district, meta.districts, { placeholder: "All districts" }));
  fillSelect(requestForm.elements.district, meta.districts, { placeholder: "Choose", selected: user?.district || "" });
  fillSelect(donorForm.elements.district, meta.districts, { selected: user?.district });
  fillSelect(filterForm.elements.urgency, ["normal", "urgent", "critical"], { placeholder: "Any urgency" });
  fillSelect(filterForm.elements.status, ["open", "fulfilled", "cancelled", "all"], { selected: "open" });
  fillSelect(requestForm.elements.urgency, ["normal", "urgent", "critical"]);

  const today = new Date().toLocaleDateString("en-CA"); // YYYY-MM-DD in local time
  requestForm.elements.needed_by.min = today;
  requestForm.elements.needed_by.value = today;
  donorForm.elements.last_donation_date.max = today;
  if (user) {
    requestForm.elements.requester_name.value = user.name;
    requestForm.elements.contact_phone.value = user.phone;
  } else {
    filterForm.elements.mine.closest("label").classList.add("hidden");
  }

  // ---------- Donors ----------
  async function loadDonors() {
    const params = formData(searchForm);
    const donors = await api("/donors", { params });
    $("donor-list").innerHTML = donors.length
      ? donors.map((d) => `
          <div class="card">
            <div class="flex items-center justify-between">
              <p class="font-semibold">${esc(d.name)}</p>
              <span class="badge bg-red-100 text-base text-red-800">${esc(d.blood_group)}</span>
            </div>
            <p class="muted mt-1">${esc([d.area, d.district].filter(Boolean).join(", "))}</p>
            <p class="mt-2 text-sm">${d.eligible
              ? badge("can donate now", "green")
              : badge(`can donate from ${d.next_eligible_date}`, "amber")}</p>
            <p class="mt-2 text-sm">${d.phone
              ? `<a class="link" href="tel:${esc(d.phone)}">${esc(d.phone)}</a>`
              : '<a class="link" href="/login.html?next=/features/blood/">Log in to see the phone number</a>'}</p>
          </div>`).join("")
      : '<p class="empty sm:col-span-2 lg:col-span-3">No donors found. Try another district or blood group.</p>';
  }

  // ---------- Requests ----------
  async function loadRequests() {
    const params = formData(filterForm);
    const requests = await api("/blood-requests", { params });
    $("request-list").innerHTML = requests.length
      ? requests.map((r) => `
          <div class="card">
            <div class="flex flex-wrap items-center justify-between gap-2">
              <p class="text-lg font-bold text-red-700">${esc(r.blood_group)} · ${r.units} unit(s)</p>
              <span>${badge(r.urgency, URGENCY_COLOR[r.urgency])} ${badge(r.status, STATUS_COLOR[r.status])}</span>
            </div>
            <p class="mt-1 text-sm">${esc(r.hospital)}, ${esc(r.district)}</p>
            <p class="muted">Needed by ${esc(r.needed_by)} · posted by ${esc(r.requester_name)}</p>
            <p class="muted">${r.notified} donor(s) matched · ${r.responders} responded</p>
            <button class="btn-outline btn-sm mt-3" data-open="${r.id}">View details</button>
          </div>`).join("")
      : '<p class="empty md:col-span-2">No blood requests match.</p>';
  }

  async function openRequest(id) {
    const r = await api(`/blood-requests/${id}`, { headers: codeHeader(id) });
    const manage = r.can_manage ? `
      <div class="border-t pt-3">
        <h3 class="font-semibold">Donors who can help (${r.responses.length})</h3>
        ${r.responses.map((x) => `<p class="text-sm">${esc(x.donor_name)} (${esc(x.blood_group)}):
            <a class="link" href="tel:${esc(x.phone)}">${esc(x.phone)}</a> ${esc(x.message)}</p>`).join("") || '<p class="muted">No responses yet.</p>'}
        <h3 class="mt-3 font-semibold">Notified donors (${r.notifications.length})</h3>
        ${r.notifications.map((n) => `<p class="text-sm" title="${esc(n.detail)}">${esc(n.donor_name)} (${esc(n.blood_group)})
            ${badge(n.status, { sent: "green", failed: "red", queued: "amber", skipped: "gray" }[n.status])}
            <span class="muted">${esc(n.detail)}</span></p>`).join("") || '<p class="muted">No suitable donor in this district yet.</p>'}
        <div class="mt-3 flex flex-wrap gap-2">
          ${r.status === "open" ? `
            <button class="btn-primary btn-sm" data-status="fulfilled" data-id="${r.id}">Mark fulfilled</button>
            <button class="btn-outline btn-sm" data-notify="${r.id}">Notify donors again</button>
            <button class="btn-danger btn-sm" data-status="cancelled" data-id="${r.id}">Cancel request</button>`
          : `<button class="btn-outline btn-sm" data-status="open" data-id="${r.id}">Reopen</button>`}
        </div>
      </div>` : "";

    let respond = "";
    if (r.can_respond) {
      respond = `<form id="respond-form" data-id="${r.id}" class="space-y-2 border-t pt-3">
          <input class="input" name="message" maxlength="200" placeholder="Message (optional), e.g. I can come at 5 pm" />
          <button class="btn-danger w-full" type="submit">I can donate</button></form>`;
    } else if (r.already_responded) {
      respond = `<p class="text-sm text-emerald-700">You have responded. Thank you!</p>`;
    } else if (!user && r.status === "open") {
      respond = `<p class="muted"><a class="link" href="/login.html?next=${encodeURIComponent(`/features/blood/?request=${r.id}#requests`)}">Log in</a> as a donor to respond.</p>`;
    }

    $("detail-body").innerHTML = `
      <h2 class="text-xl font-bold text-red-700">${esc(r.blood_group)} blood, ${r.units} unit(s)</h2>
      <p class="my-1">${badge(r.urgency, URGENCY_COLOR[r.urgency])} ${badge(r.status, STATUS_COLOR[r.status])}</p>
      <p class="text-sm">${esc(r.hospital)}, ${esc(r.district)}</p>
      <p class="text-sm">Needed by ${esc(r.needed_by)}</p>
      <p class="text-sm">Contact: ${esc(r.requester_name)} ${r.contact_phone
        ? `<a class="link" href="tel:${esc(r.contact_phone)}">${esc(r.contact_phone)}</a>` : "(log in to see the phone number)"}</p>
      ${r.note ? `<p class="muted">${esc(r.note)}</p>` : ""}
      ${respond}${manage}`;
    const respondForm = $("respond-form");
    if (respondForm) {
      onSubmit(respondForm, async (data) => {
        const result = await api(`/blood-requests/${r.id}/responses`, { method: "POST", body: data });
        toast(result.message);
        await openRequest(r.id);
        await loadRequests();
      });
    }
    if (!$("detail").open) $("detail").showModal();
  }

  const showError = (error) => toast(error.message, "error");

  $("request-list").addEventListener("click", (e) => {
    const button = e.target.closest("[data-open]");
    if (button) openRequest(button.dataset.open).catch(showError);
  });

  $("detail-body").addEventListener("click", async (e) => {
    const status = e.target.closest("[data-status]");
    const notify = e.target.closest("[data-notify]");
    try {
      if (status) {
        const id = status.dataset.id;
        if (status.dataset.status === "cancelled" && !confirm("Cancel this blood request?")) return;
        await api(`/blood-requests/${id}/status`, { method: "PATCH", body: { status: status.dataset.status }, headers: codeHeader(id) });
        toast("Request updated");
        await openRequest(id);
        await loadRequests();
      } else if (notify) {
        const id = notify.dataset.notify;
        const result = await api(`/blood-requests/${id}/notify`, { method: "POST", headers: codeHeader(id) });
        toast(`${result.new_donors} new donor(s), ${result.retried} retried`);
        setTimeout(() => openRequest(id).catch(showError), 1500);
      }
    } catch (error) {
      showError(error);
    }
  });

  onSubmit(searchForm, loadDonors);
  onSubmit(filterForm, loadRequests);

  onSubmit(requestForm, async (data) => {
    const r = await api("/blood-requests", { method: "POST", body: data });
    Codes.save(r.id, r.manage_code);
    const mail = r.email_configured
      ? "They are being e-mailed now."
      : "E-mail is not configured yet, so no e-mail was sent.";
    $("posted").innerHTML = `
      <p class="font-semibold">Request posted. ${r.notified} suitable donor(s) matched. ${r.notified ? mail : ""}</p>
      <p class="mt-1 text-sm">Management code: <b>${esc(r.manage_code)}</b> (saved in this browser).</p>
      <a class="link" href="/features/blood/?request=${r.id}#requests">View your request</a>`;
    $("posted").classList.remove("hidden");
    requestForm.elements.note.value = "";
    requestForm.elements.hospital.value = "";
    $("posted").scrollIntoView({ behavior: "smooth" });
  });

  // ---------- My donor profile ----------
  async function loadMyProfile() {
    if (!user) return $("me-login").classList.remove("hidden");
    const donor = await api("/donors/me");
    donorForm.classList.remove("hidden"); // shown only once the saved values are known
    $("donor-delete").classList.toggle("hidden", !donor);
    if (!donor) {
      donorForm.elements.phone.value = user.phone;
      donorForm.elements.district.value = user.district;
      $("donor-status").innerHTML = "You are not registered as a donor yet. Fill in the form to join.";
      return;
    }
    for (const name of ["blood_group", "phone", "district", "area", "last_donation_date"]) {
      donorForm.elements[name].value = donor[name] || "";
    }
    donorForm.elements.available.checked = donor.available;
    $("donor-status").innerHTML = "You are a registered donor. " + (donor.eligible
      ? badge("can donate now", "green")
      : badge(`can donate from ${donor.next_eligible_date}`, "amber"));
  }

  onSubmit(donorForm, async (data) => {
    await api("/donors/me", { method: "PUT", body: data });
    toast("Donor profile saved");
    await loadMyProfile();
  });

  $("donor-delete").addEventListener("click", async () => {
    if (!confirm("Remove your donor profile?")) return;
    try {
      await api("/donors/me", { method: "DELETE" });
      donorForm.reset();
      toast("Donor profile removed");
      await loadMyProfile();
    } catch (error) {
      showError(error);
    }
  });

  initTabs((tab) => {
    const loader = { donors: loadDonors, requests: loadRequests, me: loadMyProfile }[tab];
    if (loader) loader().catch(showError);
  });
  const shared = new URLSearchParams(location.search).get("request");
  if (shared && /^\d+$/.test(shared)) openRequest(shared).catch(showError);
})();
