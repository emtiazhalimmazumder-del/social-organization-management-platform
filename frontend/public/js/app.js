/* Shared helpers used by every page: login state, API calls, header and small UI utilities. */

// Forms are sent by JavaScript. This stops the browser from submitting one itself (which would
// put the typed values into the address bar) if a button is pressed while the page is loading.
document.addEventListener("submit", (event) => event.preventDefault());

const Auth = {
  get token() { return localStorage.getItem("somp_token"); },
  save(token) { localStorage.setItem("somp_token", token); },
  clear() { localStorage.removeItem("somp_token"); },
};

/** Calls the backend. `params` become the query string, `body` is sent as JSON. */
async function api(path, { method = "GET", body, params, headers: extra } = {}) {
  let url = "/api" + path;
  if (params) {
    const query = new URLSearchParams(
      Object.entries(params).filter(([, v]) => v !== "" && v !== null && v !== undefined)
    ).toString();
    if (query) url += "?" + query;
  }
  const headers = { ...extra };
  const isForm = body instanceof FormData; // a form with a photo: the browser sets its own content type
  if (body !== undefined && !isForm) headers["Content-Type"] = "application/json";
  if (Auth.token) headers["Authorization"] = "Bearer " + Auth.token;

  let response;
  try {
    response = await fetch(url, { method, headers, body: body === undefined ? undefined : isForm ? body : JSON.stringify(body) });
  } catch {
    throw new Error("Cannot reach the server. Is it running?");
  }
  if (response.status === 204) return null;
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const error = new Error(errorMessage(data, response.status));
    error.status = response.status;
    throw error;
  }
  return data;
}

function errorMessage(data, status) {
  const detail = data && data.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail
      .map((d) => `${String(d.loc[d.loc.length - 1]).replace(/_/g, " ")}: ${d.msg.replace(/^Value error, /, "")}`)
      .join(". ");
  }
  return `Request failed (${status})`;
}

/** Escapes text before it is placed inside HTML. Use it for every value typed by a user. */
function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]
  );
}

/** Shows text written by an AI or a user safely: escapes it, then turns **bold**, "- " lists and line breaks into HTML. */
function renderText(text) {
  const safe = esc(text).replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>");
  return safe.split(/\n{2,}/).map((block) => {
    const lines = block.split("\n");
    if (lines.every((l) => /^\s*[-*\u2022]\s+/.test(l))) {
      return `<ul class="list-disc space-y-1 pl-5">${lines.map((l) => `<li>${l.replace(/^\s*[-*\u2022]\s+/, "")}</li>`).join("")}</ul>`;
    }
    return `<p>${lines.join("<br>")}</p>`;
  }).join("");
}

function toast(message, type = "success") {
  const box = document.createElement("div");
  const color = type === "error" ? "bg-red-700" : "bg-emerald-700";
  box.className = `fixed bottom-4 right-4 z-[10000] max-w-sm rounded-lg ${color} px-4 py-3 text-sm text-white shadow-lg`;
  box.setAttribute("role", "status");
  box.textContent = message;
  document.body.appendChild(box);
  setTimeout(() => box.remove(), 4500);
}

function formatDate(value) {
  return value ? new Date(value).toLocaleString([], { dateStyle: "medium", timeStyle: "short" }) : "";
}

function label(value) {
  const text = String(value ?? "").replace(/_/g, " ");
  return text.charAt(0).toUpperCase() + text.slice(1);
}

const BADGE_COLORS = {
  red: "bg-red-100 text-red-800",
  amber: "bg-amber-100 text-amber-800",
  green: "bg-emerald-100 text-emerald-800",
  blue: "bg-sky-100 text-sky-800",
  gray: "bg-gray-100 text-gray-700",
};

function badge(text, color = "gray") {
  return `<span class="badge ${BADGE_COLORS[color]}">${esc(label(text))}</span>`;
}

/** Fills a <select>. Options are strings or [value, text] pairs. */
function fillSelect(select, options, { placeholder, selected } = {}) {
  const items = options.map((o) => (Array.isArray(o) ? o : [o, label(o)]));
  select.innerHTML =
    (placeholder !== undefined ? `<option value="">${esc(placeholder)}</option>` : "") +
    items.map(([v, t]) => `<option value="${esc(v)}">${esc(t)}</option>`).join("");
  if (selected !== undefined) select.value = selected;
}

/** Reads a form into an object. Empty fields are left out; number inputs become numbers. */
function formData(form) {
  const data = {};
  for (const field of form.elements) {
    if (!field.name || field.disabled) continue;
    if (field.type === "checkbox") {
      if ("group" in field.dataset) {
        data[field.name] = data[field.name] || [];
        if (field.checked) data[field.name].push(field.value);
      } else data[field.name] = field.checked;
    } else if (field.type === "password" || "password" in field.dataset) {
      data[field.name] = field.value; // passwords are sent exactly as typed
    } else if (field.value.trim() !== "") {
      data[field.name] = field.type === "number" ? Number(field.value) : field.value.trim();
    }
  }
  return data;
}

/** Runs `handler` on submit, disables the button meanwhile and shows errors. */
function onSubmit(form, handler) {
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const button = form.querySelector('[type="submit"]');
    if (button) button.disabled = true;
    try {
      await handler(formData(form));
    } catch (error) {
      toast(error.message, "error");
    } finally {
      if (button) button.disabled = false;
    }
  });
}

/** Turns buttons with data-tab="x" into tabs that show the element data-panel="x". */
function initTabs(onChange) {
  const tabs = [...document.querySelectorAll("[data-tab]")].filter((t) => !t.classList.contains("hidden"));
  function show(name) {
    if (!tabs.some((t) => t.dataset.tab === name)) name = tabs[0].dataset.tab;
    tabs.forEach((t) => t.setAttribute("aria-selected", String(t.dataset.tab === name)));
    document.querySelectorAll("[data-panel]").forEach((p) => p.classList.toggle("hidden", p.dataset.panel !== name));
    if (onChange) onChange(name);
  }
  tabs.forEach((t) =>
    t.addEventListener("click", () => {
      history.replaceState(null, "", "#" + t.dataset.tab);
      show(t.dataset.tab);
    })
  );
  show(location.hash.slice(1));
  return show;
}

/** Adds a "Show password" button under every password box on the page. */
function addPasswordToggles() {
  document.querySelectorAll('input[type="password"]').forEach((input) => {
    input.dataset.password = ""; // still treated as a password while it is visible
    const button = document.createElement("button");
    button.type = "button";
    button.className = "link mt-1 text-xs";
    const show = (visible) => {
      input.type = visible ? "text" : "password";
      button.textContent = visible ? "Hide password" : "Show password";
    };
    show(false);
    button.addEventListener("click", () => show(input.type === "password"));
    input.form?.addEventListener("reset", () => show(false));
    input.after(button);
  });
}
addPasswordToggles();

function goToLogin() {
  const next = encodeURIComponent(location.pathname + location.search + location.hash);
  location.href = `/login.html?next=${next}`;
}

function renderHeader(user, meta) {
  const header = document.getElementById("header");
  if (!header) return;
  const path = location.pathname.replace(/index\.html$/, "");
  const link = ([href, text]) => {
    const active = path === href ? "bg-emerald-800" : "hover:bg-emerald-600";
    return `<a class="rounded-lg px-3 py-2 ${active}" href="${esc(href)}">${esc(text)}</a>`;
  };
  const before = user ? [["/dashboard.html", "Dashboard"]] : [];
  const after = [];
  if (user && user.role === "admin") after.push(["/admin-users.html", "Members"]);
  if (user) after.push(["/profile.html", "Profile"]);

  // All services sit in one drop-down, so the menu stays short however many services there are.
  const inServices = meta.features.some((f) => path.startsWith(f.page));
  const services = meta.features.length ? `
    <details id="services" class="relative">
      <summary class="cursor-pointer list-none rounded-lg px-3 py-2 ${inServices ? "bg-emerald-800" : "hover:bg-emerald-600"}">Services &#9662;</summary>
      <div class="mt-1 flex flex-col rounded-lg bg-white p-1 text-gray-800 shadow-lg lg:absolute lg:left-0 lg:z-50 lg:w-60">
        ${meta.features.map((f) => `<a class="rounded-md px-3 py-2 hover:bg-emerald-50 ${path.startsWith(f.page) ? "font-semibold text-emerald-800" : ""}" href="${esc(f.page)}">${esc(f.title)}</a>`).join("")}
      </div>
    </details>` : "";
  const nav = before.map(link).join("") + services + after.map(link).join("");
  const account = user
    ? `<button id="logout" class="rounded-lg border border-white/50 px-3 py-2 hover:bg-emerald-600">Log out</button>`
    : `<a class="rounded-lg px-3 py-2 hover:bg-emerald-600" href="/login.html">Log in</a>
       <a class="rounded-lg bg-white px-3 py-2 font-semibold text-emerald-800" href="/register.html">Register</a>`;

  header.className = "bg-emerald-700 text-white";
  header.innerHTML = `
    <div class="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-2 px-4 py-3 sm:px-6">
      <a href="/" class="text-lg font-bold" title="Social Organization Management Platform">SOMP</a>
      <button id="menu-button" class="rounded-lg border border-white/50 px-3 py-1 text-sm lg:hidden" aria-label="Menu">Menu</button>
      <nav id="menu" class="hidden w-full flex-col gap-1 text-sm lg:flex lg:w-auto lg:flex-row lg:items-center">${nav}${account}</nav>
    </div>`;
  document.getElementById("menu-button").addEventListener("click", () => {
    const menu = document.getElementById("menu");
    menu.classList.toggle("hidden");
    menu.classList.toggle("flex");
  });
  document.getElementById("logout")?.addEventListener("click", () => {
    Auth.clear();
    location.href = "/";
  });
  // The Services menu closes when you click elsewhere or press Escape.
  const closeServices = () => document.getElementById("services")?.removeAttribute("open");
  document.addEventListener("click", (event) => {
    if (!event.target.closest("#services")) closeServices();
  });
  document.addEventListener("keydown", (event) => event.key === "Escape" && closeServices());
}

/**
 * Call at the start of every page.
 * Returns { user, meta }. With auth/admin set, visitors without permission are redirected
 * and the returned promise never resolves, so the rest of the page script does not run.
 */
async function initPage({ auth = false, admin = false } = {}) {
  let meta;
  try {
    meta = await api("/meta");
  } catch (error) {
    toast(error.message, "error");
    throw error;
  }
  let user = null;
  if (Auth.token) {
    try {
      user = await api("/auth/me");
    } catch (error) {
      if (error.status === 401) Auth.clear();
    }
  }
  if ((auth || admin) && !user) {
    goToLogin();
    return new Promise(() => {});
  }
  if (admin && user.role !== "admin") {
    location.href = "/dashboard.html";
    return new Promise(() => {});
  }
  renderHeader(user, meta);
  return { user, meta };
}
