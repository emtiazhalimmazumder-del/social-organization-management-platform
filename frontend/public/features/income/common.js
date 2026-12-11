/* Constants and small renderers shared by the Income Projects pages. */
const KINDS = [["handicraft", "Handicraft sales"], ["skill_program", "Skill-development programme"], ["other", "Other"]];
const STATUSES = [["active", "Active"], ["paused", "Paused"], ["closed", "Closed"]];
const EXPENSE_CATEGORIES = ["materials", "wages", "rent", "transport", "marketing", "equipment", "training", "other"];
const PAYMENT_METHODS = [["cash", "Cash"], ["bkash", "bKash"], ["nagad", "Nagad"], ["bank", "Bank"], ["other", "Other"]];
const STATUS_COLOR = { active: "green", paused: "amber", closed: "gray" };

const taka = (n) => {
  const value = Number(n);
  return (value < 0 ? "-Tk " : "Tk ") + Math.abs(value).toLocaleString("en-US", { maximumFractionDigits: 2 });
};
const profitClass = (n) => (Number(n) < 0 ? "text-red-700" : "text-emerald-800");
const kindLabel = (code) => (KINDS.find((k) => k[0] === code) || [code, label(code)])[1];

function totalsRow(t) {
  return `<div class="grid grid-cols-3 gap-2 text-sm">
    <div><p class="muted">Sales</p><p class="font-semibold">${taka(t.revenue)}</p></div>
    <div><p class="muted">Expenses</p><p class="font-semibold">${taka(t.expenses)}</p></div>
    <div><p class="muted">${Number(t.profit) < 0 ? "Loss" : "Profit"}</p><p class="font-semibold ${profitClass(t.profit)}">${taka(t.profit)}</p></div></div>
    ${t.margin_percent === null ? "" : `<p class="muted mt-1">Margin: ${t.margin_percent}% of sales</p>`}`;
}
