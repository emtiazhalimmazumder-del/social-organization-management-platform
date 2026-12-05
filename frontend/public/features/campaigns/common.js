/* Constants and small renderers shared by the campaign pages. */
const CATEGORIES = ["education", "health", "food", "relief", "environment", "other"];
const METHODS = [["bkash", "bKash"], ["nagad", "Nagad"], ["rocket", "Rocket"], ["bank", "Bank transfer"], ["cash", "Cash to a volunteer"]];
const DONATION_COLOR = { pending: "amber", confirmed: "green", rejected: "red" };

const money = (n) => "Tk " + Number(n).toLocaleString("en-US");
const methodLabel = (code) => (METHODS.find((m) => m[0] === code) || [code, label(code)])[1];

function progressBar(percent) {
  const width = Math.min(Math.max(Number(percent) || 0, 0), 100);
  return `<div class="h-3 w-full overflow-hidden rounded-full bg-gray-200" role="progressbar" aria-valuenow="${width}" aria-valuemin="0" aria-valuemax="100">
    <div class="h-full rounded-full bg-emerald-600" style="width:${width}%"></div></div>`;
}

function deadlineText(c) {
  if (c.status === "closed") return "Closed";
  if (c.days_left === null) return "No deadline";
  if (c.days_left < 0) return "Ended";
  return c.days_left === 0 ? "Last day" : `${c.days_left} days left`;
}

function campaignCard(c) {
  return `
    <a class="card block hover:border-emerald-600" href="/features/campaigns/?campaign=${c.id}">
      <div class="flex items-start justify-between gap-2">
        <h3 class="font-semibold">${esc(c.title)}</h3>
        ${badge(c.category, "blue")}
      </div>
      <p class="muted mt-1 line-clamp-2">${esc(c.description)}</p>
      <div class="mt-4">${progressBar(c.percent)}</div>
      <div class="mt-2 flex justify-between text-sm">
        <span><b>${money(c.raised_amount)}</b> raised</span>
        <span class="muted">${c.percent}% of ${money(c.goal_amount)}</span>
      </div>
      <p class="muted mt-1">${c.donations_count} donation(s) · ${esc(deadlineText(c))}</p>
    </a>`;
}
