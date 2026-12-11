/* Page logic: materials, seminars and competitions, quizzes and my progress. */
(async () => {
  const { user } = await initPage();
  const $ = (id) => document.getElementById(id);
  const showError = (error) => toast(error.message, "error");
  if (user && (user.role === "admin" || user.is_volunteer)) $("manage-link").classList.remove("hidden");
  const loginLink = (what) => `<a class="link" href="/login.html?next=${encodeURIComponent(location.pathname + "#" + what)}">Log in</a> to use this.`;

  // ---------- Materials ----------
  const materialFilters = $("material-filters");
  fillSelect(materialFilters.elements.subject, SUBJECTS, { placeholder: "All subjects" });
  fillSelect(materialFilters.elements.kind, [["digital", "Read online"], ["physical", "Printed copy"]], { placeholder: "Any type" });

  async function loadMaterials() {
    const materials = await api("/learning/materials", { params: formData(materialFilters) });
    $("material-list").innerHTML = materials.map((m) => materialCard(m, !!user)).join("")
      || '<p class="empty sm:col-span-2 lg:col-span-3">No materials match.</p>';
    if (!user) return;
    const requests = (await api("/learning/material-requests")).filter((r) => r.status !== "cancelled");
    $("my-requests").innerHTML = requests.length ? `<h2 class="section-title">My copy requests</h2>` + requests.map((r) => `
      <div class="card flex flex-wrap items-center justify-between gap-2">
        <span>${esc(r.material_title)} ${badge(r.status === "requested" ? "waiting for you to collect" : r.status, REQUEST_COLOR[r.status])}</span>
        <span class="muted">${esc(formatDate(r.created_at))}</span>
      </div>`).join("") : "";
  }
  $("material-list").addEventListener("click", async (e) => {
    const ask = e.target.closest("[data-request]");
    const cancel = e.target.closest("[data-cancel-request]");
    try {
      if (ask) {
        await api(`/learning/materials/${ask.dataset.request}/request`, { method: "POST" });
        toast("Copy reserved. Collect it from the office.");
      } else if (cancel) {
        const mine = (await api("/learning/material-requests", { params: { status: "requested" } })).find((r) => String(r.material_id) === cancel.dataset.cancelRequest);
        if (mine) await api(`/learning/material-requests/${mine.id}`, { method: "PATCH", body: { status: "cancelled" } });
        toast("Request cancelled");
      } else return;
      await loadMaterials();
    } catch (error) {
      showError(error);
    }
  });
  onSubmit(materialFilters, loadMaterials);

  // ---------- Seminars and competitions ----------
  const eventFilters = $("event-filters");
  fillSelect(eventFilters.elements.when, [["upcoming", "Upcoming"], ["past", "Past"], ["all", "All"]], { selected: "upcoming" });
  fillSelect(eventFilters.elements.kind, KINDS, { placeholder: "Seminars and competitions" });

  async function loadEvents() {
    const events = await api("/learning/events", { params: formData(eventFilters) });
    $("event-list").innerHTML = events.map((e) => {
      let button = "";
      if (e.status === "scheduled" && !e.is_past) {
        if (!user) button = '<span class="muted">Log in to register</span>';
        else if (e.registered) button = `<span class="text-sm text-emerald-800">You are registered.</span> <button class="btn-outline btn-sm" data-unregister="${e.id}">Cancel registration</button>`;
        else if (e.spots_left === 0) button = '<span class="muted">This event is full</span>';
        else button = `<button class="btn-primary btn-sm" data-register="${e.id}">Register</button>`;
      }
      const results = e.has_results ? `<button class="link text-sm" data-results="${e.id}">Show results</button><div id="results-${e.id}" class="mt-2"></div>` : "";
      return `<div class="card">
        <h3 class="font-semibold">${esc(e.title)}</h3>${eventSummary(e)}
        <p class="mt-2 text-sm">${esc(e.description)}</p>
        <div class="mt-3 flex flex-wrap items-center gap-2">${button}</div>${results}</div>`;
    }).join("") || '<p class="empty md:col-span-2">Nothing here yet.</p>';
  }
  $("event-list").addEventListener("click", async (e) => {
    const reg = e.target.closest("[data-register]");
    const unreg = e.target.closest("[data-unregister]");
    const res = e.target.closest("[data-results]");
    try {
      if (reg) {
        await api(`/learning/events/${reg.dataset.register}/register`, { method: "POST" });
        toast("You are registered");
      } else if (unreg) {
        await api(`/learning/events/${unreg.dataset.unregister}/register`, { method: "DELETE" });
        toast("Registration cancelled");
      } else if (res) {
        const detail = await api(`/learning/events/${res.dataset.results}`);
        $("results-" + res.dataset.results).innerHTML = `<ol class="list-decimal space-y-1 pl-5 text-sm">${detail.results.map((r) =>
          `<li>${esc(r.name)}${r.score !== null ? ` · ${r.score} points` : ""}</li>`).join("")}</ol>`;
        return;
      } else return;
      await loadEvents();
    } catch (error) {
      showError(error);
    }
  });
  onSubmit(eventFilters, loadEvents);

  // ---------- Quizzes ----------
  const generateForm = $("generate-form");
  fillSelect(generateForm.elements.subject, SUBJECTS, { placeholder: "Choose" });
  fillSelect(generateForm.elements.level, LEVELS.filter((l) => l[0] !== "general"), { selected: "secondary" });

  async function loadQuizzes() {
    if (!user) {
      $("quiz-login").innerHTML = loginLink("quizzes");
      $("quiz-login").classList.remove("hidden");
      return;
    }
    generateForm.classList.remove("hidden");
    const quizzes = await api("/learning/quizzes");
    $("quiz-list").innerHTML = quizzes.map((q) => `
      <div class="card flex flex-col">
        <div class="flex items-start justify-between gap-2">
          <h3 class="font-semibold">${esc(q.title)}</h3>${badge(q.source === "ai" ? "AI made" : "sample", q.source === "ai" ? "blue" : "gray")}
        </div>
        <p class="muted mt-1">${esc(q.subject)} · ${esc(q.topic)} · ${q.question_count} questions</p>
        <p class="mt-2 flex-1 text-sm">${q.attempts ? `Tried ${q.attempts} time(s). Best score: ${q.best_percent}%.` : "Not tried yet."}</p>
        <div class="mt-3 flex gap-2"><button class="btn-primary btn-sm" data-play="${q.id}">Start</button>
          ${q.source === "ai" ? `<button class="btn-outline btn-sm" data-delete-quiz="${q.id}">Delete</button>` : ""}</div>
      </div>`).join("") || '<p class="empty sm:col-span-2 lg:col-span-3">No quizzes yet.</p>';
  }
  onSubmit(generateForm, async (data) => {
    toast("Writing your quiz. This can take a few seconds...");
    const quiz = await api("/learning/quizzes/generate", { method: "POST", body: data });
    toast("Your quiz is ready");
    await loadQuizzes();
    play(quiz.id);
  });
  $("quiz-list").addEventListener("click", async (e) => {
    const start = e.target.closest("[data-play]");
    const del = e.target.closest("[data-delete-quiz]");
    try {
      if (start) await play(start.dataset.play);
      else if (del && confirm("Delete this quiz and your attempts at it?")) {
        await api(`/learning/quizzes/${del.dataset.deleteQuiz}`, { method: "DELETE" });
        await loadQuizzes();
      }
    } catch (error) {
      showError(error);
    }
  });

  function openQuizView(html) {
    $("quiz-view").innerHTML = html;
    $("quiz-view").classList.remove("hidden");
    $("main-view").classList.add("hidden");
    window.scrollTo(0, 0);
  }
  function closeQuizView() {
    $("quiz-view").classList.add("hidden");
    $("main-view").classList.remove("hidden");
    loadQuizzes().catch(showError);
  }

  async function play(quizId) {
    const quiz = await api(`/learning/quizzes/${quizId}`);
    openQuizView(`
      <button class="link" id="quiz-back" type="button">&larr; Back to quizzes</button>
      <form id="quiz-form" class="card space-y-5">
        <div><h2 class="text-xl font-bold">${esc(quiz.title)}</h2><p class="muted">${esc(quiz.subject)} · ${esc(quiz.topic)}</p></div>
        ${quiz.questions.map((q) => `
          <fieldset class="space-y-2">
            <legend class="font-medium">${q.position + 1}. ${esc(q.text)}</legend>
            ${q.options.map((o, i) => `<label class="flex items-center gap-2 rounded-lg border border-gray-200 p-2 hover:bg-emerald-50">
              <input type="radio" name="q${q.position}" value="${i}" /> <span>${esc(o)}</span></label>`).join("")}
          </fieldset>`).join("")}
        <button class="btn-primary" type="submit">Submit answers</button>
      </form>`);
    $("quiz-back").addEventListener("click", closeQuizView);
    $("quiz-form").addEventListener("submit", async (event) => {
      event.preventDefault();
      const form = event.target;
      const answers = quiz.questions.map((q) => {
        const chosen = form.querySelector(`input[name="q${q.position}"]:checked`);
        return chosen ? Number(chosen.value) : null;
      });
      if (answers.some((a) => a === null) && !confirm("Some questions have no answer. Submit anyway?")) return;
      try {
        showResult(await api(`/learning/quizzes/${quiz.id}/attempts`, { method: "POST", body: { answers } }));
      } catch (error) {
        showError(error);
      }
    });
  }

  function showResult(result) {
    openQuizView(`
      <button class="link" id="quiz-back" type="button">&larr; Back to quizzes</button>
      <div class="card"><h2 class="text-xl font-bold">${esc(result.quiz_title)}</h2>
        <p class="mt-2 text-3xl font-bold ${result.percent >= 70 ? "text-emerald-700" : "text-amber-700"}">${result.score} / ${result.total} (${result.percent}%)</p></div>
      ${result.review.map((r) => `
        <div class="card space-y-2" data-line="${r.position}">
          <p class="font-medium">${r.position + 1}. ${esc(r.text)} ${badge(r.is_correct ? "correct" : r.chosen === null ? "skipped" : "wrong", r.is_correct ? "green" : "red")}</p>
          <ul class="space-y-1 text-sm">${r.options.map((o, i) => `<li class="${i === r.correct_index ? "font-semibold text-emerald-800" : i === r.chosen ? "text-red-700" : ""}">
            ${i === r.correct_index ? "✔ " : i === r.chosen ? "✘ " : ""}${esc(o)}${i === r.chosen ? " (your answer)" : ""}</li>`).join("")}</ul>
          <button class="btn-outline btn-sm" data-explain="${r.position}" type="button">Explain this answer</button>
          <div class="explanation text-sm"></div>
        </div>`).join("")}`);
    $("quiz-back").addEventListener("click", closeQuizView);
    currentAttempt = result.id;
  }

  let currentAttempt = null;
  $("quiz-view").addEventListener("click", async (e) => {
    const button = e.target.closest("[data-explain]");
    if (!button || currentAttempt === null) return;
    button.disabled = true;
    try {
      const out = await api(`/learning/attempts/${currentAttempt}/explain`, { method: "POST", body: { position: Number(button.dataset.explain) } });
      button.nextElementSibling.innerHTML = `<div class="rounded-lg bg-emerald-50 p-3">${renderText(out.text)}
        <p class="muted mt-1">${out.ai_used ? "Explained by Google Gemini. AI can make mistakes." : "Explanation written with the quiz (AI is not available)."}</p></div>`;
      button.classList.add("hidden");
    } catch (error) {
      showError(error);
      button.disabled = false;
    }
  });

  // ---------- My progress ----------
  async function loadProgress() {
    if (!user) {
      $("progress-login").innerHTML = loginLink("progress");
      $("progress-login").classList.remove("hidden");
      return;
    }
    $("progress-body").classList.remove("hidden");
    const [perf, attempts] = await Promise.all([api("/learning/performance"), api("/learning/attempts")]);
    const best = perf.by_subject.length ? perf.by_subject[perf.by_subject.length - 1] : null;
    $("progress-summary").innerHTML = [
      ["Quizzes taken", perf.attempts],
      ["Average score", perf.average_percent === null ? "-" : perf.average_percent + "%"],
      ["Strongest subject", best ? best.subject : "-"],
    ].map(([k, v]) => `<div class="card"><p class="muted">${k}</p><p class="text-2xl font-bold text-emerald-800">${esc(v)}</p></div>`).join("");
    $("topic-list").innerHTML = perf.by_topic.map((t) => `
      <div><div class="flex justify-between text-sm"><span>${esc(t.subject)}: ${esc(t.topic)}</span><span>${t.correct}/${t.total} ${badge(t.percent + "%", percentColor(t.percent))}</span></div>
      <div class="mt-1 h-2 overflow-hidden rounded-full bg-gray-200"><div class="h-full bg-emerald-600" style="width:${t.percent}%"></div></div></div>`).join("")
      || '<p class="muted">Take a quiz to see your topics here.</p>';
    $("attempt-list").innerHTML = attempts.map((a) => `
      <div class="flex flex-wrap items-center justify-between gap-2 text-sm"><span>${esc(a.quiz_title)} · ${esc(a.subject)}</span>
        <span>${a.score}/${a.total} ${badge(a.percent + "%", percentColor(a.percent))} <button class="link" data-review="${a.id}">Review</button></span></div>`).join("")
      || '<p class="muted">No attempts yet.</p>';
  }
  $("attempt-list").addEventListener("click", async (e) => {
    const button = e.target.closest("[data-review]");
    if (button) try { showResult(await api(`/learning/attempts/${button.dataset.review}`)); } catch (error) { showError(error); }
  });
  $("recommend").addEventListener("click", async (event) => {
    event.target.disabled = true;
    try {
      const r = await api("/learning/recommendations", { method: "POST" });
      $("recommendation").innerHTML = `
        ${r.note ? `<p class="rounded-lg bg-amber-50 p-3 text-sm">${esc(r.note)}</p>` : ""}
        ${r.weak_topics.length ? `<p class="text-sm"><b>Practise:</b> ${r.weak_topics.map((t) => esc(t.topic) + " (" + t.percent + "%)").join(", ")}</p>` : ""}
        ${r.tips ? `<div class="mt-2 rounded-lg bg-emerald-50 p-3 text-sm">${renderText(r.tips)}<p class="muted mt-1">Tips by Google Gemini. AI can make mistakes.</p></div>` : ""}
        <div class="mt-3 grid gap-3 sm:grid-cols-2">${r.materials.map((m) => materialCard(m, false).replace("Log in to request a copy", m.kind === "physical" ? "Request it on the Materials tab" : "")).join("")}</div>`;
    } catch (error) {
      showError(error);
    } finally {
      event.target.disabled = false;
    }
  });

  initTabs((tab) => {
    const load = { materials: loadMaterials, events: loadEvents, quizzes: loadQuizzes, progress: loadProgress }[tab];
    load().catch(showError);
  });
})();
