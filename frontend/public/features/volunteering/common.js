/* Constants and small renderers shared by the Volunteering pages. */
const CATEGORIES = ["teaching", "health", "environment", "relief", "fundraising", "community", "other"];
const HOUR_COLOR = { pending: "amber", approved: "green", rejected: "red" };

const hoursText = (h) => `${Number(h).toLocaleString("en-US", { maximumFractionDigits: 2 })} h`;

function activityCard(e, user, { reason } = {}) {
  let action = "";
  if (e.status === "cancelled") action = badge("cancelled", "red");
  else if (e.is_past) action = e.attended ? '<span class="text-sm text-emerald-800">You took part. Thank you!</span>' : '<span class="muted">Finished</span>';
  else if (!user) action = '<span class="muted">Log in to register</span>';
  else if (e.registered) action = `<span class="text-sm text-emerald-800">You are registered.</span>
      <button class="btn-outline btn-sm" data-unregister="${e.id}">Cancel</button>
      ${e.room_id ? `<a class="link text-sm" href="/features/volunteering/?room=${e.room_id}#chat">Open chat</a>` : ""}`;
  else if (e.spots_left === 0) action = '<span class="muted">Full</span>';
  else action = `<button class="btn-primary btn-sm" data-register="${e.id}">Register</button>`;
  return `
    <div class="card flex flex-col">
      <div class="flex items-start justify-between gap-2"><h3 class="font-semibold">${esc(e.title)}</h3>${badge(e.category, "blue")}</div>
      <p class="muted mt-1">${esc(formatDate(e.starts_at))} · ${hoursText(e.duration_hours)} · ${esc(e.venue)}</p>
      <p class="muted">${e.registered_count} registered${e.spots_left === null ? "" : " · " + (e.spots_left > 0 ? e.spots_left + " spots left" : "full")}</p>
      <p class="mt-2 flex-1 text-sm">${esc(e.description)}</p>
      ${e.skills_needed ? `<p class="muted mt-1">Helpful skills: ${esc(e.skills_needed)}</p>` : ""}
      ${reason ? `<p class="mt-2 rounded-lg bg-emerald-50 p-2 text-sm">${esc(reason)}</p>` : ""}
      <div class="mt-3 flex flex-wrap items-center gap-2">${action}</div>
    </div>`;
}
