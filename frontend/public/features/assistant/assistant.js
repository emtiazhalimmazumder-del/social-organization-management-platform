/* Page logic: a simple chat. The earlier turns are kept in this page only and sent with each question. */
(async () => {
  const { user } = await initPage();
  const $ = (id) => document.getElementById(id);
  if (user && user.role === "admin") $("manage-link").classList.remove("hidden");
  const log = $("chat-log");
  const form = $("chat-form");
  const MAX_TURNS = 8;
  const GREETING = "Hello! I can tell you about our projects, events, donations and how to volunteer. What would you like to know?";
  const SUGGESTIONS = ["How can I donate?", "How do I register as a volunteer?", "What events are coming up?", "How do I donate blood?"];
  let history = [];
  let busy = false;

  function addBubble(role, html) {
    const mine = role === "user";
    const div = document.createElement("div");
    div.className = `flex ${mine ? "justify-end" : "justify-start"}`;
    div.innerHTML = `<div class="max-w-[85%] space-y-2 rounded-2xl px-4 py-2 text-sm leading-relaxed ${mine ? "bg-emerald-600 text-white" : "bg-gray-100"}">${html}</div>`;
    log.appendChild(div);
    log.scrollTop = log.scrollHeight;
    return div;
  }

  function reset() {
    history = [];
    log.innerHTML = "";
    addBubble("assistant", `<p>${esc(GREETING)}</p>`);
    $("suggestions").innerHTML = SUGGESTIONS.map((s) => `<button type="button" class="btn-outline btn-sm" data-suggest="${esc(s)}">${esc(s)}</button>`).join("");
  }

  async function ask(message) {
    if (busy) return;
    busy = true;
    $("suggestions").innerHTML = "";
    addBubble("user", `<p>${esc(message)}</p>`);
    const waiting = addBubble("assistant", '<p class="opacity-70">Thinking...</p>');
    try {
      const r = await api("/assistant/chat", { method: "POST", body: { message, history: history.slice(-MAX_TURNS) } });
      const links = r.pages.map((p) => `<a class="btn-outline btn-sm" href="${esc(p.url)}">${esc(p.title)}</a>`).join(" ");
      waiting.remove();
      addBubble("assistant", `${renderText(r.answer)}${links ? `<div class="flex flex-wrap gap-2">${links}</div>` : ""}${r.note ? `<p class="text-xs text-amber-700">${esc(r.note)}</p>` : ""}`);
      history.push({ role: "user", text: message }, { role: "assistant", text: r.answer.slice(0, 1200) });
      history = history.slice(-MAX_TURNS);
    } catch (error) {
      waiting.remove();
      addBubble("assistant", `<p class="text-red-700">${esc(error.message)}</p>`);
    } finally {
      busy = false;
    }
  }

  onSubmit(form, async (data) => {
    form.elements.message.value = "";
    await ask(data.message);
    form.elements.message.focus();
  });
  $("suggestions").addEventListener("click", (e) => {
    const button = e.target.closest("[data-suggest]");
    if (button) ask(button.dataset.suggest);
  });
  $("new-chat").addEventListener("click", reset);
  reset();
})();
