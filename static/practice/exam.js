/* Full IELTS examination runner.
 *
 * The server owns content, answer keys, timing, grading and submission. This
 * script only renders the public snapshot, autosaves answers, drives listening
 * audio through the browser speech engine, records speaking responses, and
 * keeps the learner informed about save and connection state.
 */
(function () {
  "use strict";

  const app = document.getElementById("exam-app");
  if (!app) return;

  const urls = {
    state: app.dataset.stateUrl,
    timer: app.dataset.timerUrl,
    answer: app.dataset.answerUrl,
    mark: app.dataset.markUrl,
    writing: app.dataset.writingUrl,
    submit: app.dataset.submitUrl,
    report: app.dataset.reportUrl,
    startSection: app.dataset.startSectionUrl,
    submitSection: app.dataset.submitSectionUrl,
    audio: app.dataset.audioUrl,
    audioEvent: app.dataset.audioEventUrl,
    recording: app.dataset.recordingUrl,
    examiner: app.dataset.examinerUrl,
  };
  const csrf = app.dataset.csrf || document.querySelector('meta[name="csrf-token"]')?.content || "";
  const attemptId = app.dataset.attemptId;
  const stateNode = document.getElementById("exam-initial-state");
  let state = stateNode ? JSON.parse(stateNode.textContent) : null;
  if (!state) return;

  const $ = (selector, root = document) => root.querySelector(selector);
  const $$ = (selector, root = document) => Array.from(root.querySelectorAll(selector));
  const el = (id) => document.getElementById(id);

  const ui = {
    sectionKey: "",
    index: 0,
    taskIndex: 0,
    passageIndex: 0,
    pending: new Map(),
    pendingWriting: new Map(),
    debounces: new Map(),
    writingDebounces: new Map(),
    flushing: false,
    serverOffset: 0,
    lastTick: 0,
    autoSubmitting: false,
    completedRedirected: false,
    audio: null,
    recording: null,
    liveHistory: [],
    liveTurn: null,
    activeListeners: false,
    audioDeviceId: "",
  };

  const TEXT_TYPES = new Set([
    "form_completion",
    "note_completion",
    "table_completion",
    "flow_chart_completion",
    "sentence_completion",
    "summary_completion",
    "short_answer",
  ]);
  const RADIO_TYPES = new Set(["multiple_choice", "true_false_not_given", "yes_no_not_given"]);
  const CHOICE_TYPES = new Set([
    "multiple_choice",
    "matching",
    "matching_headings",
    "matching_information",
    "matching_features",
    "matching_sentence_endings",
    "true_false_not_given",
    "yes_no_not_given",
    "diagram_labelling",
    "plan_map_diagram_labelling",
  ]);
  const SKILL_LABELS = { listening: "Listening", reading: "Reading", writing: "Writing", speaking: "Speaking" };

  // ---------------------------------------------------------------------------
  // Utilities
  // ---------------------------------------------------------------------------

  function escapeHtml(value) {
    return String(value ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#039;");
  }

  function sectionUrl(template, sectionKey, partKey) {
    return template
      .replace("__section__", encodeURIComponent(sectionKey))
      .replace("__part__", encodeURIComponent(partKey || ""));
  }

  function currentSection() {
    return (state.sections || []).find((section) => section.key === ui.sectionKey) || null;
  }

  function sectionByKey(key) {
    return (state.sections || []).find((section) => section.key === key) || null;
  }

  function answerValue(questionId) {
    const value = state.responses ? state.responses[String(questionId)] : null;
    if (value == null) return "";
    if (typeof value === "object") {
      return String(value.text ?? value.value ?? value.selected ?? "");
    }
    return String(value);
  }

  function isAnswered(questionId) {
    return answerValue(questionId).trim().length > 0;
  }

  function isMarked(questionId) {
    return (state.marked_for_review || []).includes(String(questionId));
  }

  function flattenQuestions(section) {
    const rows = [];
    (section.groups || []).forEach((group) => {
      (group.questions || []).forEach((question) => rows.push({ question, group, passage: null }));
    });
    (section.passages || []).forEach((passage) => {
      (passage.groups || []).forEach((group) => {
        (group.questions || []).forEach((question) => rows.push({ question, group, passage }));
      });
    });
    return rows;
  }

  function questionById(section, questionId) {
    return flattenQuestions(section).find((row) => String(row.question.id) === String(questionId)) || null;
  }

  function wordCount(text) {
    const matches = String(text || "").match(/[A-Za-z][A-Za-z'’\-]*/g);
    return matches ? matches.length : 0;
  }

  function formatClock(totalSeconds) {
    if (totalSeconds == null || Number.isNaN(totalSeconds)) return "—";
    const seconds = Math.max(0, Math.floor(totalSeconds));
    const hours = Math.floor(seconds / 3600);
    const minutes = Math.floor((seconds % 3600) / 60);
    const rest = seconds % 60;
    if (hours > 0) {
      return `${hours}:${String(minutes).padStart(2, "0")}:${String(rest).padStart(2, "0")}`;
    }
    return `${String(minutes).padStart(2, "0")}:${String(rest).padStart(2, "0")}`;
  }

  function nowLabel() {
    return new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
  }

  function setConnection(text, kind) {
    const node = el("exam-connection");
    if (!node) return;
    node.textContent = text;
    node.className = `exam-connection ${kind || ""}`;
  }

  function setSaveStatus(text, isError) {
    const node = el("exam-save-status");
    if (!node) return;
    node.textContent = text;
    node.className = `exam-save-status ${isError ? "is-error" : ""}`;
  }

  function notify(message, kind = "info", timeout = 5200) {
    let toast = $(".exam-toast");
    if (!toast) {
      toast = document.createElement("div");
      toast.className = "exam-toast";
      toast.setAttribute("role", "status");
      toast.setAttribute("aria-live", "polite");
      document.body.appendChild(toast);
    }
    toast.textContent = message;
    toast.className = `exam-toast is-${kind}`;
    toast.hidden = false;
    window.clearTimeout(notify.timer);
    notify.timer = window.setTimeout(() => {
      toast.hidden = true;
    }, timeout);
  }

  function confirmDialog(message, { title = "Please confirm", confirmLabel = "Confirm" } = {}) {
    const dialog = el("exam-dialog");
    const titleNode = el("exam-dialog-title");
    const textNode = el("exam-dialog-text");
    const confirm = el("exam-dialog-confirm");
    const cancel = el("exam-dialog-cancel");
    if (!dialog) return Promise.resolve(window.confirm(message));
    titleNode.textContent = title;
    textNode.textContent = message;
    confirm.textContent = confirmLabel;
    dialog.hidden = false;
    cancel.focus();
    return new Promise((resolve) => {
      const close = (value) => {
        dialog.hidden = true;
        confirm.removeEventListener("click", onConfirm);
        cancel.removeEventListener("click", onCancel);
        dialog.removeEventListener("keydown", onKey);
        resolve(value);
      };
      const onConfirm = () => close(true);
      const onCancel = () => close(false);
      const onKey = (event) => {
        if (event.key === "Escape") close(false);
        if (event.key === "Enter") close(true);
      };
      confirm.addEventListener("click", onConfirm);
      cancel.addEventListener("click", onCancel);
      dialog.addEventListener("keydown", onKey);
    });
  }

  // ---------------------------------------------------------------------------
  // API and autosave
  // ---------------------------------------------------------------------------

  async function api(url, { method = "GET", body = null, formData = null } = {}) {
    const headers = { Accept: "application/json", "X-CSRFToken": csrf };
    if (body !== null && !formData) headers["Content-Type"] = "application/json";
    let response;
    try {
      response = await fetch(url, {
        method,
        headers,
        credentials: "same-origin",
        body: formData || (body !== null ? JSON.stringify(body) : undefined),
      });
    } catch (error) {
      setConnection("Offline — answers are queued and will retry", "is-offline");
      throw error;
    }
    let data = null;
    try {
      data = await response.json();
    } catch (error) {
      data = { ok: false, error: `Server returned ${response.status}.` };
    }
    setConnection("Online · answers save automatically", "is-online");
    if (!response.ok || data.ok === false) {
      const failure = new Error(data.error || `Request failed (${response.status}).`);
      failure.status = response.status;
      failure.payload = data;
      throw failure;
    }
    return data;
  }

  window.addEventListener("offline", () => setConnection("Offline — answers are queued and will retry", "is-offline"));
  window.addEventListener("online", () => {
    setConnection("Online · reconnecting", "is-online");
    flushPending();
    flushPendingWriting();
  });

  function queueAnswer(questionId, value) {
    const section = currentSection();
    if (!section) return;
    state.responses = state.responses || {};
    state.responses[String(questionId)] = value ? { text: value } : {};
    renderPalette(section);
    updateFooter(section);
    ui.pending.set(String(questionId), {
      section_key: section.key,
      question_id: String(questionId),
      value: { text: value },
    });
    setSaveStatus("Saving…", false);
    window.clearTimeout(ui.debounces.get(questionId));
    const timer = window.setTimeout(() => flushPending(), 550);
    ui.debounces.set(questionId, timer);
  }

  async function flushPending() {
    if (ui.flushing || !navigator.onLine || ui.pending.size === 0) return;
    ui.flushing = true;
    for (const [questionId, payload] of Array.from(ui.pending.entries())) {
      try {
        await api(urls.answer, { method: "POST", body: payload });
        ui.pending.delete(questionId);
        setSaveStatus(`Saved at ${nowLabel()}`, false);
      } catch (error) {
        if (error.status === 400) {
          ui.pending.delete(questionId);
          setSaveStatus(`Not saved: ${error.message}`, true);
          notify(error.message, "error");
        } else if (error.status === 409) {
          notify("This section is closed. Reloading the examination.", "warning");
          await refreshState(true);
        } else {
          setSaveStatus("Connection problem — retrying", true);
          break;
        }
      }
    }
    ui.flushing = false;
    if (ui.pending.size > 0) window.setTimeout(flushPending, 4500);
  }

  function queueWriting(taskId, text) {
    const section = currentSection();
    if (!section) return;
    state.writing = state.writing || {};
    state.writing[taskId] = { ...(state.writing[taskId] || {}), text, word_count: wordCount(text) };
    ui.pendingWriting.set(String(taskId), { section_key: section.key, task_id: String(taskId), text });
    setSaveStatus("Saving…", false);
    window.clearTimeout(ui.writingDebounces.get(taskId));
    const timer = window.setTimeout(() => flushPendingWriting(), 850);
    ui.writingDebounces.set(taskId, timer);
  }

  async function flushPendingWriting() {
    if (!navigator.onLine || ui.pendingWriting.size === 0) return;
    for (const [taskId, payload] of Array.from(ui.pendingWriting.entries())) {
      try {
        const data = await api(urls.writing, { method: "POST", body: payload });
        ui.pendingWriting.delete(taskId);
        const task = state.writing[taskId] || {};
        task.word_count = data.word_count;
        state.writing[taskId] = task;
        updateWordCounter(taskId);
        setSaveStatus(`Saved at ${nowLabel()}`, false);
      } catch (error) {
        if (error.status === 409) {
          notify("The writing section is closed. Reloading.", "warning");
          await refreshState(true);
        } else {
          setSaveStatus("Writing not saved — retrying", true);
        }
        break;
      }
    }
    if (ui.pendingWriting.size > 0) window.setTimeout(flushPendingWriting, 4500);
  }

  // ---------------------------------------------------------------------------
  // State loading and rendering
  // ---------------------------------------------------------------------------

  async function refreshState(render = true) {
    try {
      const data = await api(urls.state);
      state = data.state;
      if (state.status === "completed") {
        window.location.href = urls.report;
        return false;
      }
      applyServerTime(state.server_time);
      if (render) {
        if (!currentSection() || !sectionByKey(ui.sectionKey)) {
          ui.sectionKey = chooseSectionKey();
        }
        renderAll();
      }
      return true;
    } catch (error) {
      setConnection("Could not refresh — retrying", "is-offline");
      return false;
    }
  }

  function applyServerTime(serverTime) {
    if (!serverTime) return;
    const server = Date.parse(serverTime);
    if (!Number.isNaN(server)) ui.serverOffset = server - Date.now();
  }

  function chooseSectionKey() {
    const sections = state.sections || [];
    const preferred = state.current_section_key;
    if (preferred && sections.some((section) => section.key === preferred && ["in_progress", "available"].includes(section.status))) {
      return preferred;
    }
    const inProgress = sections.find((section) => section.status === "in_progress");
    if (inProgress) return inProgress.key;
    const available = sections.find((section) => section.status === "available");
    if (available) return available.key;
    const submitted = sections.find((section) => ["submitted", "expired"].includes(section.status));
    return submitted ? submitted.key : (sections[0] ? sections[0].key : "");
  }

  function renderAll() {
    const section = currentSection();
    renderSectionNav();
    renderContent();
    if (section) {
      renderPalette(section);
      updateFooter(section);
    }
    updateHeader();
    updateTimerDisplay();
  }

  function nextAvailableSection(fromSection) {
    const sections = state.sections || [];
    const index = sections.findIndex((item) => item.key === (fromSection && fromSection.key));
    const later = sections
      .slice(index + 1)
      .filter((item) => item.status === "available");
    return later[0] || sections.find((item) => item.status === "available") || null;
  }

  function renderSectionNav() {
    const nav = el("exam-section-nav");
    if (!nav) return;
    nav.innerHTML = (state.sections || [])
      .map((section) => {
        const active = section.key === ui.sectionKey ? "is-active" : "";
        const locked = section.status === "locked" ? "is-locked" : "";
        const submitted = ["submitted", "expired"].includes(section.status) ? "is-submitted" : "";
        return `<button type="button" class="exam-section-link ${active} ${locked} ${submitted}" data-action="select-section" data-section="${escapeHtml(section.key)}" ${section.status === "locked" ? "disabled" : ""}>
          <span class="exam-section-link-skill">${escapeHtml(SKILL_LABELS[section.skill] || section.skill)}</span>
          <span class="exam-section-link-title">${escapeHtml(section.title)}</span>
          <span class="exam-section-link-status">${escapeHtml(statusLabel(section.status))}</span>
        </button>`;
      })
      .join("");
  }

  function statusLabel(status) {
    return {
      locked: "Locked",
      available: "Ready",
      in_progress: "In progress",
      submitted: "Submitted",
      expired: "Time expired",
    }[status] || status;
  }

  function updateHeader() {
    const section = currentSection();
    const heading = el("exam-section-heading");
    if (heading && section) {
      heading.innerHTML = `${escapeHtml(SKILL_LABELS[section.skill] || section.skill)} · ${escapeHtml(section.title)} <span class="exam-status exam-status-${escapeHtml(section.status)}">${escapeHtml(statusLabel(section.status))}</span>`;
    }
  }

  function renderContent() {
    const container = el("exam-content");
    const section = currentSection();
    if (!container) return;
    container.setAttribute("aria-busy", "false");
    if (!section) {
      container.innerHTML = `<div class="exam-panel"><h2>No section available</h2><p>Refresh the page or return to the examination centre.</p></div>`;
      return;
    }
    if (section.status === "available") {
      container.innerHTML = renderStartCard(section);
      return;
    }
    if (section.status === "locked") {
      container.innerHTML = `<div class="exam-panel"><h2>Section locked</h2><p>Complete the earlier section before opening this one. In strict simulation, sections cannot be reopened once you move forward.</p></div>`;
      return;
    }
    if (["submitted", "expired"].includes(section.status)) {
      container.innerHTML = renderClosedCard(section);
      return;
    }
    if (section.skill === "listening") container.innerHTML = renderListening(section);
    else if (section.skill === "reading") container.innerHTML = renderReading(section);
    else if (section.skill === "writing") container.innerHTML = renderWriting(section);
    else if (section.skill === "speaking") container.innerHTML = renderSpeaking(section);
    else container.innerHTML = `<div class="exam-panel"><h2>Unsupported section</h2></div>`;
    bindContentListeners();
    restoreAnnotations();
    populateMicrophones();
  }

  function renderStartCard(section) {
    const minutes = section.duration_minutes;
    const count = section.question_count;
    return `<div class="exam-start-card">
      <p class="exam-eyebrow">${escapeHtml(SKILL_LABELS[section.skill] || section.skill)} section</p>
      <h2>${escapeHtml(section.title)}</h2>
      <div class="exam-prose">${escapeHtml(section.instructions || "")}</div>
      <dl class="exam-meta-list exam-meta-list-inline">
        <div><dt>Time</dt><dd>${minutes} minutes</dd></div>
        <div><dt>Items</dt><dd>${count}</dd></div>
        <div><dt>Status</dt><dd>Not started</dd></div>
      </dl>
      <p>The timer starts when you open this section and continues on the server. Make sure you are ready before you begin.</p>
      <button type="button" class="exam-button exam-button-primary exam-button-wide" data-action="start-section">Start ${escapeHtml(SKILL_LABELS[section.skill] || section.skill)} section</button>
    </div>`;
  }

  function renderClosedCard(section) {
    const expired = section.status === "expired";
    const review = section.review || null;
    let reviewHtml = "";
    if (review && Array.isArray(review.questions) && review.questions.length) {
      reviewHtml += `<details class="exam-inline-review" open><summary>Answer review (${review.questions.length} questions)</summary>
        <div class="exam-review-list">${review.questions
          .map(
            (question) => `<article class="exam-review-question ${question.is_correct ? "is-correct" : "is-wrong"}">
              <div class="exam-review-question-head">
                <span class="exam-question-number">${escapeHtml(question.number)}</span>
                <div><p class="exam-review-prompt">${escapeHtml(question.prompt)}</p></div>
                <span class="exam-review-verdict">${question.is_correct ? "Correct" : "Incorrect"}</span>
              </div>
              <dl class="exam-answer-pair">
                <div><dt>Your answer</dt><dd>${escapeHtml(question.learner_answer)}</dd></div>
                <div><dt>Correct answer</dt><dd>${escapeHtml(question.correct_answer)}</dd></div>
              </dl>
              ${question.explanation ? `<p class="exam-explanation">${escapeHtml(question.explanation)}</p>` : ""}
            </article>`
          )
          .join("")}</div></details>`;
    }
    if (review && Array.isArray(review.transcripts) && review.transcripts.length) {
      reviewHtml += `<details class="exam-inline-review"><summary>Listening transcripts</summary>${review.transcripts
        .map((item) => `<div><h4>${escapeHtml(item.title || "")}</h4><p>${escapeHtml(item.transcript || "")}</p></div>`)
        .join("")}</details>`;
    }
    if (review && Array.isArray(review.tasks) && review.tasks.length) {
      reviewHtml += `<details class="exam-inline-review"><summary>Writing feedback</summary>${review.tasks
        .map(
          (task) => `<div class="exam-writing-review-item"><h4>Task ${escapeHtml(task.task_number)} · ${escapeHtml(task.title || "")}</h4>
            <p class="exam-muted">${escapeHtml(task.word_count || 0)} words · ${escapeHtml(task.status || "")}</p>
            <div class="exam-criteria-grid">${(task.criteria || [])
              .map((criterion) => `<div class="exam-criterion"><p class="exam-label">${escapeHtml(criterion.label)}</p><p class="exam-criterion-band">${criterion.band == null ? "Pending" : Number(criterion.band).toFixed(1)}</p><p>${escapeHtml(criterion.comment || "")}</p></div>`)
              .join("")}</div></div>`
        )
        .join("")}</details>`;
    }
    if (review && Array.isArray(review.criteria) && section.skill === "speaking") {
      reviewHtml += `<details class="exam-inline-review"><summary>Speaking feedback</summary><div class="exam-criteria-grid">${review.criteria
        .map((criterion) => `<div class="exam-criterion"><p class="exam-label">${escapeHtml(criterion.label)}</p><p class="exam-criterion-band">${criterion.band == null ? "Not assessed" : Number(criterion.band).toFixed(1)}</p><p>${escapeHtml(criterion.comment || "")}</p></div>`)
        .join("")}</div></details>`;
    }
    return `<div class="exam-panel exam-closed-panel">
      <p class="exam-eyebrow">${escapeHtml(SKILL_LABELS[section.skill] || section.skill)} section</p>
      <h2>${expired ? "Time expired — section submitted" : "Section submitted"}</h2>
      <p>${expired ? "The server reached the section deadline and submitted your saved answers automatically." : "Your answers are locked and saved on the server."}</p>
      ${section.band != null ? `<p class="exam-band-inline">Estimated section band <strong>${Number(section.band).toFixed(1)}</strong></p>` : ""}
      <p>${state.status === "completed" ? "Open the full report for the consolidated report." : "Answers, transcripts and explanations below are released according to the examination mode. Continue to the next available section when you are ready."}</p>
      ${reviewHtml}
      <div class="exam-hero-actions">
        ${nextAvailableSection(section) ? `<button type="button" class="exam-button exam-button-primary" data-action="open-next-section">Go to next section</button>` : ""}
      </div>
    </div>`;
  }

  // ---------------------------------------------------------------------------
  // Question rendering
  // ---------------------------------------------------------------------------

  function questionOptions(question, group) {
    if ((question.options || []).length) return question.options;
    const contentOptions = group && group.content ? group.content.options : null;
    return Array.isArray(contentOptions) ? contentOptions : [];
  }

  function renderQuestion(question, group) {
    const qid = String(question.id);
    const value = answerValue(qid);
    const type = question.type || group.question_type;
    let control = "";
    if (TEXT_TYPES.has(type) || (!CHOICE_TYPES.has(type) && !(question.options || []).length)) {
      const limit = question.word_limit;
      control = `<input class="exam-answer-input" type="text" data-question="${qid}" autocomplete="off" spellcheck="false" value="${escapeHtml(value)}" aria-label="Answer for question ${escapeHtml(question.number)}" ${limit ? `aria-describedby="limit-${qid}"` : ""}>
        ${limit ? `<p class="exam-word-limit" id="limit-${qid}">Write ${limit === 1 ? "ONE WORD" : `NO MORE THAN ${numberWord(limit).toUpperCase()} WORDS`}${type === "short_answer" ? " AND/OR A NUMBER" : ""}.</p>` : ""}`;
    } else {
      const options = questionOptions(question, group);
      if (RADIO_TYPES.has(type) && options.length > 0 && options.length <= 5) {
        control = `<div class="exam-options" role="radiogroup" aria-label="Question ${escapeHtml(question.number)}">${options
          .map(
            (option) => `<label class="exam-option ${option.label === value ? "is-selected" : ""}">
              <input type="radio" name="q-${qid}" value="${escapeHtml(option.label)}" data-question="${qid}" ${option.label === value ? "checked" : ""}>
              <span class="exam-option-label">${escapeHtml(option.label)}</span>
              <span class="exam-option-text">${escapeHtml(option.text)}</span>
            </label>`
          )
          .join("")}</div>`;
      } else {
        control = `<select class="exam-answer-select" data-question="${qid}" aria-label="Answer for question ${escapeHtml(question.number)}">
          <option value="">Choose an answer…</option>
          ${options
            .map(
              (option) => `<option value="${escapeHtml(option.label)}" ${option.label === value ? "selected" : ""}>${escapeHtml(option.label)}${option.text && option.text !== option.label ? ` — ${escapeHtml(option.text)}` : ""}</option>`
            )
            .join("")}
        </select>`;
      }
    }
    return `<div class="exam-question ${isMarked(qid) ? "is-marked" : ""}" id="question-${escapeHtml(question.number)}" data-question-id="${qid}">
      <div class="exam-question-head">
        <span class="exam-question-number">${escapeHtml(question.number)}</span>
        <div class="exam-question-prompt">${escapeHtml(question.prompt)}</div>
        <button type="button" class="exam-mark-button ${isMarked(qid) ? "is-marked" : ""}" data-action="toggle-mark" data-question="${qid}" aria-pressed="${isMarked(qid)}" title="Mark this question for review">⚑</button>
      </div>
      <div class="exam-question-control">${control}</div>
    </div>`;
  }

  function numberWord(value) {
    return { 1: "one", 2: "two", 3: "three", 4: "four", 5: "five" }[value] || String(value);
  }

  function renderGroupContext(group) {
    const content = group.content || {};
    const layout = content.layout || {};
    let extra = "";
    if (layout.kind === "form") {
      extra = `<div class="exam-layout exam-layout-form"><h4>${escapeHtml(layout.title || "")}</h4><table><tbody>${(layout.fields || [])
        .map((field) => `<tr><th>${escapeHtml(field.label)}</th><td>Question ${escapeHtml(field.question)}</td></tr>`)
        .join("")}</tbody></table></div>`;
    } else if (layout.kind === "notes") {
      extra = `<div class="exam-layout exam-layout-notes"><h4>${escapeHtml(layout.title || "")}</h4>${(layout.sections || [])
        .map((item) => `<section><h5>${escapeHtml(item.heading)}</h5><ul>${(item.lines || []).map((line) => `<li>${escapeHtml(line)}</li>`).join("")}</ul></section>`)
        .join("")}</div>`;
    } else if (layout.kind === "flow_chart") {
      extra = `<div class="exam-layout exam-layout-flow"><h4>${escapeHtml(layout.title || "")}</h4><ol>${(layout.steps || [])
        .map((step) => `<li>${escapeHtml(step)}</li>`)
        .join("")}</ol></div>`;
    } else if (layout.kind === "summary") {
      extra = `<div class="exam-layout exam-layout-summary"><h4>${escapeHtml(layout.title || "")}</h4><p>${escapeHtml(layout.text || "")}</p></div>`;
    } else if (layout.kind === "diagram") {
      extra = `<div class="exam-layout exam-layout-diagram"><h4>${escapeHtml(layout.title || "")}</h4><div class="exam-diagram-rows">${(layout.rows || [])
        .map((row) => `<div><span>${escapeHtml(row.marker)}</span><p>${escapeHtml(row.description)}</p></div>`)
        .join("")}</div></div>`;
    }
    if (Array.isArray(content.options) && content.options.length > 3 && group.question_type && group.question_type.startsWith("matching")) {
      extra += `<div class="exam-layout exam-layout-options"><h4>Options</h4><ol class="exam-option-list">${content.options
        .map((option) => `<li><strong>${escapeHtml(option.label)}</strong> ${escapeHtml(option.text)}</li>`)
        .join("")}</ol></div>`;
    }
    return extra;
  }

  function renderGroup(group) {
    return `<section class="exam-group" data-group-id="${escapeHtml(group.id)}">
      <header class="exam-group-head">
        <h3>${escapeHtml(group.title || "")}</h3>
        ${group.instructions ? `<p>${escapeHtml(group.instructions)}</p>` : ""}
      </header>
      ${renderGroupContext(group)}
      <div class="exam-questions">${(group.questions || []).map((question) => renderQuestion(question, group)).join("")}</div>
    </section>`;
  }

  // ---------------------------------------------------------------------------
  // Listening
  // ---------------------------------------------------------------------------

  function renderListening(section) {
    const parts = (section.groups || []).map((group) => {
      const partKey = String(group.part_key || (group.content && group.content.part) || group.order);
      const audio = group.audio || {};
      const remaining = audio.remaining;
      const disabled = audio.can_play === false ? "disabled" : "";
      const statusText = audio.policy === "free_replay"
        ? "Unlimited replay in this mode"
        : remaining == null
          ? "Playback available"
          : remaining > 0
            ? `${remaining} play${remaining === 1 ? "" : "s"} remaining`
            : "No plays remaining";
      return `<section class="exam-listening-part" data-audio-part="${escapeHtml(partKey)}">
        <div class="exam-audio-bar">
          <div>
            <p class="exam-label">${escapeHtml(group.title || "Part")}</p>
            <p class="exam-audio-status" data-audio-status>${escapeHtml(statusText)}</p>
          </div>
          <div class="exam-audio-actions">
            <button type="button" class="exam-button exam-button-small" data-action="play-audio" data-section="${escapeHtml(section.key)}" data-part="${escapeHtml(partKey)}" ${disabled}>▶ Play recording</button>
            <button type="button" class="exam-button exam-button-small exam-button-quiet" data-action="stop-audio" hidden>■ Stop</button>
          </div>
        </div>
        ${renderGroup(group)}
      </section>`;
    });
    return `<div class="exam-listening">
      <p class="exam-instruction-banner">The recording plays according to the examination audio policy. Transcripts are hidden until the section is submitted. You may navigate questions while the audio plays.</p>
      ${parts.join("")}
    </div>`;
  }

  // ---------------------------------------------------------------------------
  // Reading
  // ---------------------------------------------------------------------------

  function renderReading(section) {
    const passages = section.passages || [];
    const active = Math.min(ui.passageIndex, Math.max(0, passages.length - 1));
    const passage = passages[active];
    const passageNav = passages
      .map(
        (item, index) => `<button type="button" class="exam-passage-tab ${index === active ? "is-active" : ""}" data-action="select-passage" data-index="${index}">Passage ${index + 1}</button>`
      )
      .join("");
    const passageBody = passage
      ? `<article class="exam-passage" id="passage-${escapeHtml(passage.id)}">
          <h2>${escapeHtml(passage.title || `Passage ${active + 1}`)}</h2>
          <div class="exam-passage-tools">
            <button type="button" class="exam-button exam-button-small exam-button-quiet" data-action="highlight-selection">Highlight selection</button>
          </div>
          <div class="exam-passage-body" data-passage-body>${String(passage.body || "")
            .split(/\n\s*\n/)
            .map((paragraph) => `<p>${escapeHtml(paragraph)}</p>`)
            .join("")}</div>
          <label class="exam-annotation">
            <span>Your notes for this passage (saved on this device)</span>
            <textarea data-annotation="reading-${escapeHtml(passage.id)}" rows="3" placeholder="Write a short note…"></textarea>
          </label>
        </article>`
      : "<p>No passage available.</p>";

    const groups = [];
    (section.groups || []).forEach((group) => groups.push(renderGroup(group)));
    passages.forEach((item) => {
      (item.groups || []).forEach((group) => groups.push(renderGroup(group)));
    });

    return `<div class="exam-reading">
      <div class="exam-reading-passage-panel">
        <nav class="exam-passage-tabs" aria-label="Reading passages">${passageNav}</nav>
        ${passageBody}
      </div>
      <div class="exam-reading-question-panel">
        <p class="exam-instruction-banner">${escapeHtml(section.instructions || "")}</p>
        ${groups.join("")}
      </div>
    </div>`;
  }

  // ---------------------------------------------------------------------------
  // Writing
  // ---------------------------------------------------------------------------

  function renderWriting(section) {
    const tasks = section.content && Array.isArray(section.content.tasks) ? section.content.tasks : [];
    if (!tasks.length) return `<div class="exam-panel"><h2>No writing tasks</h2></div>`;
    const index = Math.min(ui.taskIndex, tasks.length - 1);
    const task = tasks[index];
    const stored = (state.writing || {})[task.id] || {};
    const text = stored.text || "";
    const words = wordCount(text);
    const minimum = Number(task.min_words || 150);
    const tabs = tasks
      .map(
        (item, taskIndex) => `<button type="button" class="exam-writing-tab ${taskIndex === index ? "is-active" : ""}" data-action="select-task" data-index="${taskIndex}">Task ${item.task_number} · ${escapeHtml(item.title)}</button>`
      )
      .join("");
    return `<div class="exam-writing">
      <nav class="exam-writing-tabs" aria-label="Writing tasks">${tabs}</nav>
      <div class="exam-writing-layout">
        <article class="exam-writing-prompt">
          <p class="exam-eyebrow">Task ${task.task_number} · ${task.suggested_minutes || 20} minutes recommended</p>
          <h2>${escapeHtml(task.title || "")}</h2>
          <div class="exam-prose">${String(task.prompt || "").split("\n").map((line) => `<p>${escapeHtml(line)}</p>`).join("")}</div>
          ${renderVisual(task.visual)}
          ${Array.isArray(task.guidance) && task.guidance.length ? `<div class="exam-guidance"><h3>Guidance</h3><ul>${task.guidance.map((item) => `<li>${escapeHtml(item)}</li>`).join("")}</ul></div>` : ""}
          <p class="exam-word-minimum">Minimum length: <strong>${minimum} words</strong>. You may edit until you submit the section.</p>
        </article>
        <div class="exam-writing-editor">
          <label class="exam-sr-only" for="writing-${escapeHtml(task.id)}">Your response to Task ${escapeHtml(task.task_number)}</label>
          <textarea id="writing-${escapeHtml(task.id)}" class="exam-writing-textarea" data-task="${escapeHtml(task.id)}" rows="18" spellcheck="true" placeholder="Write your answer here…">${escapeHtml(text)}</textarea>
          <div class="exam-writing-footer">
            <p class="exam-word-counter" data-word-counter="${escapeHtml(task.id)}">${words} / ${minimum} words ${words >= minimum ? "✓" : ""}</p>
            <p class="exam-muted">Autosaves as you type</p>
          </div>
        </div>
      </div>
    </div>`;
  }

  function renderVisual(visual) {
    if (!visual) return "";
    const labels = visual.labels || [];
    const series = visual.series || [];
    if (!labels.length || !series.length) return "";
    const width = 680;
    const height = 340;
    const margin = { top: 28, right: 20, bottom: 54, left: 46 };
    const plotWidth = width - margin.left - margin.right;
    const plotHeight = height - margin.top - margin.bottom;
    const values = series.flatMap((item) => item.values || []).map(Number);
    const maxValue = Math.max(10, ...values);
    const groupWidth = plotWidth / labels.length;
    const barWidth = Math.max(8, (groupWidth * 0.7) / series.length);
    const colours = ["exam-chart-a", "exam-chart-b", "exam-chart-c", "exam-chart-d"];
    const bars = [];
    labels.forEach((label, labelIndex) => {
      series.forEach((item, seriesIndex) => {
        const value = Number((item.values || [])[labelIndex] || 0);
        const barHeight = (value / maxValue) * plotHeight;
        const x = margin.left + labelIndex * groupWidth + groupWidth * 0.15 + seriesIndex * barWidth;
        const y = margin.top + plotHeight - barHeight;
        bars.push(`<rect class="${colours[seriesIndex % colours.length]}" x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${barWidth.toFixed(1)}" height="${barHeight.toFixed(1)}" rx="2"><title>${escapeHtml(label)} · ${escapeHtml(item.name)}: ${value}${escapeHtml(visual.unit || "")}</title></rect>`);
      });
      const centre = margin.left + labelIndex * groupWidth + groupWidth / 2;
      bars.push(`<text x="${centre.toFixed(1)}" y="${height - 28}" text-anchor="middle" class="chart-label">${escapeHtml(label)}</text>`);
    });
    const axis = [0, 0.25, 0.5, 0.75, 1]
      .map((fraction) => {
        const value = Math.round(maxValue * fraction);
        const y = margin.top + plotHeight - fraction * plotHeight;
        return `<line x1="${margin.left}" x2="${width - margin.right}" y1="${y}" y2="${y}" class="chart-grid"></line><text x="${margin.left - 8}" y="${y + 4}" text-anchor="end" class="chart-label">${value}${escapeHtml(visual.unit || "")}</text>`;
      })
      .join("");
    const legend = series
      .map((item, index) => `<span><i class="${colours[index % colours.length]}"></i>${escapeHtml(item.name)}</span>`)
      .join("");
    const table = `<table class="exam-visual-table"><caption>${escapeHtml(visual.title || "Chart data")}</caption><thead><tr><th>Category</th>${series
      .map((item) => `<th>${escapeHtml(item.name)}</th>`)
      .join("")}</tr></thead><tbody>${labels
      .map(
        (label, index) => `<tr><th>${escapeHtml(label)}</th>${series
          .map((item) => `<td>${escapeHtml((item.values || [])[index] ?? "")}${escapeHtml(visual.unit || "")}</td>`)
          .join("")}</tr>`
      )
      .join("")}</tbody></table>`;
    return `<figure class="exam-visual">
      <figcaption>${escapeHtml(visual.title || "")}</figcaption>
      <svg viewBox="0 0 ${width} ${height}" role="img" aria-label="${escapeHtml(visual.title || "Data chart")}">
        ${axis}
        <line x1="${margin.left}" x2="${width - margin.right}" y1="${margin.top + plotHeight}" y2="${margin.top + plotHeight}" class="chart-axis"></line>
        ${bars.join("")}
      </svg>
      <div class="exam-chart-legend">${legend}</div>
      <details><summary>View chart data as a table</summary>${table}</details>
    </figure>`;
  }

  // ---------------------------------------------------------------------------
  // Speaking
  // ---------------------------------------------------------------------------

  function renderSpeaking(section) {
    const content = section.content || {};
    const parts = content.parts || [];
    const mode = content.mode || "recorded";
    const recordings = section.recordings || [];
    if (mode === "live") {
      return renderLiveSpeaking(section, parts, content, recordings);
    }
    return `<div class="exam-speaking">
      <p class="exam-instruction-banner">${escapeHtml(section.instructions || "")}</p>
      ${renderDevicePicker()}
      <p class="exam-pronunciation-note">Pronunciation is reported as unassessed in this deployment because no acoustic analysis model is configured. Recordings are kept for replay and self-review.</p>
      ${parts.map((part) => renderSpeakingPart(section, part, recordings)).join("")}
    </div>`;
  }

  function renderDevicePicker() {
    if (!(navigator.mediaDevices && navigator.mediaDevices.enumerateDevices)) return "";
    return `<div class="exam-device-picker">
      <label class="exam-field">
        <span>Microphone</span>
        <select data-device-select>
          <option value="">Default microphone</option>
        </select>
      </label>
      <p class="exam-muted">Allow microphone access first if your device names are not listed.</p>
    </div>`;
  }

  async function populateMicrophones() {
    if (!(navigator.mediaDevices && navigator.mediaDevices.enumerateDevices)) return;
    const select = document.querySelector("[data-device-select]");
    if (!select) return;
    try {
      const devices = await navigator.mediaDevices.enumerateDevices();
      const microphones = devices.filter((device) => device.kind === "audioinput");
      const current = select.value || ui.audioDeviceId;
      select.innerHTML = `<option value="">Default microphone</option>${microphones
        .map(
          (device, index) =>
            `<option value="${escapeHtml(device.deviceId)}">${escapeHtml(device.label || `Microphone ${index + 1}`)}</option>`
        )
        .join("")}`;
      if (current && microphones.some((device) => device.deviceId === current)) {
        select.value = current;
      }
    } catch (error) {
      /* device enumeration can fail before permission */
    }
  }

  function renderSpeakingPart(section, part, recordings) {
    const partNumber = part.part;
    const partRecordings = recordings.filter((recording) => recording.part === partNumber);
    if (partNumber === 2) {
      const cue = part.cue_card || {};
      return `<section class="exam-speaking-part" data-part="${partNumber}">
        <header><p class="exam-eyebrow">Part 2 · Individual long turn</p><h2>${escapeHtml(part.title || "Long turn")}</h2><p>${escapeHtml(part.instructions || "")}</p></header>
        <div class="exam-cue-card">
          <h3>${escapeHtml(cue.topic || "Cue card")}</h3>
          <p>You should say:</p>
          <ul>${(cue.bullets || []).map((bullet) => `<li>${escapeHtml(bullet)}</li>`).join("")}</ul>
          <p class="exam-muted">${escapeHtml(cue.notes_hint || "You have one minute to prepare.")}</p>
          ${cue.follow_up ? `<p class="exam-cue-followup"><strong>Follow-up:</strong> ${escapeHtml(cue.follow_up)}</p>` : ""}
        </div>
        <div class="exam-prep-timer" data-part="${partNumber}">
          <button type="button" class="exam-button exam-button-small" data-action="start-prep" data-seconds="${part.preparation_seconds || 60}">Start ${Math.round((part.preparation_seconds || 60) / 60)}-minute preparation</button>
          <p class="exam-prep-display" data-prep-display>Preparation not started</p>
        </div>
        ${renderSpeakingRecorder(section, partNumber, `p2_cue`, "Your long turn")}
        ${renderRecordings(partRecordings, section)}
      </section>`;
    }
    const questions = part.questions || [];
    return `<section class="exam-speaking-part" data-part="${partNumber}">
      <header><p class="exam-eyebrow">Part ${partNumber}</p><h2>${escapeHtml(part.title || `Part ${partNumber}`)}</h2><p>${escapeHtml(part.instructions || "")}</p></header>
      ${questions
        .map(
          (question, index) => `<article class="exam-speaking-question">
            <h3><span>${index + 1}</span> ${escapeHtml(question.text)}</h3>
            ${Array.isArray(question.follow_ups) && question.follow_ups.length ? `<p class="exam-muted">Possible follow-ups: ${question.follow_ups.map((item) => escapeHtml(item)).join(" · ")}</p>` : ""}
            ${renderSpeakingRecorder(section, partNumber, question.id, question.text)}
            ${renderRecordings(partRecordings.filter((recording) => recording.question_id === question.id), section)}
          </article>`
        )
        .join("")}
    </section>`;
  }

  function renderSpeakingRecorder(section, part, questionId, label) {
    const supported = !!(navigator.mediaDevices && navigator.mediaDevices.getUserMedia && window.MediaRecorder);
    return `<div class="exam-recorder" data-recorder data-section="${escapeHtml(section.key)}" data-part="${part}" data-question-id="${escapeHtml(questionId)}">
      <div class="exam-recorder-actions">
        ${supported
          ? `<button type="button" class="exam-button exam-button-small exam-button-record" data-action="record-start">● Record</button>
             <button type="button" class="exam-button exam-button-small exam-button-danger" data-action="record-stop" hidden>■ Stop and save</button>`
          : `<p class="exam-muted">Recording is not supported by this browser. Type or dictate a transcript instead.</p>`}
        <span class="exam-recording-time" data-record-time>00:00</span>
        <span class="exam-recording-status" data-record-status role="status"></span>
      </div>
      <label class="exam-field">
        <span>Transcript (used for assessment)</span>
        <textarea data-transcript rows="5" placeholder="Your spoken answer, transcribed automatically if your browser supports it, or typed here…"></textarea>
      </label>
      <button type="button" class="exam-button exam-button-small exam-button-quiet" data-action="save-transcript" data-section="${escapeHtml(section.key)}" data-part="${part}" data-question-id="${escapeHtml(questionId)}">Save transcript without audio</button>
      <p class="exam-sr-only">${escapeHtml(label)}</p>
    </div>`;
  }

  function renderRecordings(recordings, section) {
    if (!recordings.length) return `<div class="exam-recordings" data-recordings hidden></div>`;
    return `<div class="exam-recordings" data-recordings>
      ${recordings
        .map(
          (recording) => `<div class="exam-recording-item">
            <p class="exam-label">Recorded response · ${Math.round(recording.duration_seconds)}s</p>
            <audio controls preload="none" src="${escapeHtml(recording.playback_url)}"></audio>
            ${recording.transcript ? `<details><summary>Transcript</summary><p>${escapeHtml(recording.transcript)}</p></details>` : ""}
          </div>`
        )
        .join("")}
    </div>`;
  }

  function renderLiveSpeaking(section, parts, content, recordings) {
    return `<div class="exam-speaking-live">
      <p class="exam-instruction-banner">${escapeHtml(section.instructions || "")}</p>
      ${renderDevicePicker()}
      <div class="exam-examiner-panel">
        <div class="exam-examiner-intro">
          <p class="exam-eyebrow">Live AI examiner · ${escapeHtml(content.examiner_style || "standard")}</p>
          <p id="exam-examiner-intro">${escapeHtml(content.examiner_intro || "Good morning. My name is Alex and I will be your examiner today.")}</p>
          <button type="button" class="exam-button exam-button-primary" data-action="live-begin">Begin speaking examination</button>
        </div>
        <div id="exam-examiner-log" class="exam-examiner-log" aria-live="polite"></div>
        <div id="exam-live-turn" class="exam-live-turn"></div>
        <p class="exam-pronunciation-note">The examiner asks questions and does not give hints or corrections. Pronunciation remains unassessed; the transcript is assessed for fluency, lexis and grammar.</p>
        <details class="exam-live-fallback">
          <summary>Use the recorded-question fallback instead</summary>
          ${parts.map((part) => renderSpeakingPart(section, part, recordings)).join("")}
        </details>
      </div>
    </div>`;
  }

  // ---------------------------------------------------------------------------
  // Content listeners
  // ---------------------------------------------------------------------------

  function bindContentListeners() {
    const container = el("exam-content");
    if (!container || ui.activeListeners) return;
    ui.activeListeners = true;

    container.addEventListener("input", (event) => {
      const target = event.target;
      if (target.matches("[data-question]") && target.tagName === "INPUT" && target.type === "text") {
        queueAnswer(target.dataset.question, target.value);
      } else if (target.matches("[data-task]") && target.tagName === "TEXTAREA") {
        const taskId = target.dataset.task;
        queueWriting(taskId, target.value);
        updateWordCounter(taskId);
      } else if (target.matches("[data-device-select]")) {
        ui.audioDeviceId = target.value;
      } else if (target.matches("[data-annotation]")) {
        try {
          localStorage.setItem(`exam:${attemptId}:${target.dataset.annotation}`, target.value);
        } catch (error) {
          /* local storage can be unavailable */
        }
      }
    });

    container.addEventListener("change", (event) => {
      const target = event.target;
      if (target.matches("[data-device-select]")) {
        ui.audioDeviceId = target.value;
        return;
      }
      if (target.matches('input[type="radio"][data-question]')) {
        queueAnswer(target.dataset.question, target.value);
        $$(".exam-option", target.closest(".exam-options")).forEach((label) => {
          label.classList.toggle("is-selected", label.contains(target) && target.checked);
        });
      } else if (target.matches("select[data-question]")) {
        queueAnswer(target.dataset.question, target.value);
      }
    });

    container.addEventListener("click", async (event) => {
      if (event.target.closest("#exam-live-turn")) return; // handled by the live examiner panel
      const action = event.target.closest("[data-action]");
      if (!action) return;
      const name = action.dataset.action;
      if (name === "start-section") {
        await startSection(ui.sectionKey, action);
      } else if (name === "play-audio") {
        await playAudio(action);
      } else if (name === "stop-audio") {
        stopAudio();
      } else if (name === "toggle-mark") {
        await toggleMark(action.dataset.question);
      } else if (name === "select-passage") {
        ui.passageIndex = Number(action.dataset.index || 0);
        renderContent();
      } else if (name === "select-task") {
        ui.taskIndex = Number(action.dataset.index || 0);
        renderContent();
      } else if (name === "highlight-selection") {
        highlightSelection(action);
      } else if (name === "start-prep") {
        startPreparation(action);
      } else if (name === "record-start") {
        await startRecording(action);
      } else if (name === "record-stop") {
        stopRecording(true);
      } else if (name === "save-transcript") {
        await saveTranscript(action);
      } else if (name === "open-next-section") {
        const next = nextAvailableSection(section);
        if (next) {
          ui.sectionKey = next.key;
          ui.index = 0;
          renderAll();
        }
      } else if (name === "live-begin") {
        await beginLiveExaminer();
      } else if (name === "live-next") {
        await requestExaminerTurn();
      }
    });

    restoreAnnotations();
    $$("textarea[data-transcript]").forEach((textarea) => {
      textarea.addEventListener("input", () => {
        const recorder = textarea.closest("[data-recorder]");
        if (recorder) {
          recorder.dataset.draftTranscript = textarea.value;
        }
      });
    });
  }

  function restoreAnnotations() {
    $$("[data-annotation]").forEach((textarea) => {
      try {
        const stored = localStorage.getItem(`exam:${attemptId}:${textarea.dataset.annotation}`);
        if (stored) textarea.value = stored;
      } catch (error) {
        /* ignore */
      }
    });
  }

  function updateWordCounter(taskId) {
    const counter = document.querySelector(`[data-word-counter="${CSS.escape(taskId)}"]`);
    const section = currentSection();
    const task = section && section.content ? (section.content.tasks || []).find((item) => item.id === taskId) : null;
    if (!counter || !task) return;
    const text = (state.writing && state.writing[taskId] && state.writing[taskId].text) || "";
    const words = wordCount(text);
    const minimum = Number(task.min_words || 150);
    counter.textContent = `${words} / ${minimum} words ${words >= minimum ? "✓" : ""}`;
    counter.classList.toggle("is-short", words < minimum);
  }

  // ---------------------------------------------------------------------------
  // Navigation
  // ---------------------------------------------------------------------------

  function renderPalette(section) {
    const palette = el("exam-question-palette");
    if (!palette) return;
    if (!section) {
      palette.innerHTML = "";
      return;
    }
    if (["submitted", "expired", "locked"].includes(section.status)) {
      palette.innerHTML = "";
      return;
    }
    if (section.skill === "writing") {
      const tasks = (section.content && section.content.tasks) || [];
      palette.innerHTML = tasks
        .map(
          (task, index) => `<button type="button" class="exam-palette-button ${index === ui.taskIndex ? "is-current" : ""} ${(state.writing && state.writing[task.id] && state.writing[task.id].text) ? "is-answered" : ""}" data-action="palette-task" data-index="${index}">T${task.task_number}</button>`
        )
        .join("");
      palette.onclick = (event) => {
        const target = event.target.closest("[data-action='palette-task']");
        if (!target) return;
        ui.taskIndex = Number(target.dataset.index || 0);
        renderContent();
        renderPalette(section);
      };
      return;
    }
    if (section.skill === "speaking") {
      const parts = (section.content && section.content.parts) || [];
      palette.innerHTML = parts
        .map(
          (part, index) => `<button type="button" class="exam-palette-button ${index === 0 ? "is-current" : ""}" data-action="palette-part" data-index="${index}">P${part.part}</button>`
        )
        .join("");
      palette.onclick = (event) => {
        const target = event.target.closest("[data-action='palette-part']");
        if (!target) return;
        const partsList = $$(".exam-speaking-part");
        const index = Number(target.dataset.index || 0);
        if (partsList[index]) partsList[index].scrollIntoView({ behavior: "smooth", block: "start" });
        $$(".exam-palette-button", palette).forEach((button) => button.classList.remove("is-current"));
        target.classList.add("is-current");
      };
      return;
    }
    const rows = flattenQuestions(section);
    palette.innerHTML = rows
      .map(
        (row, index) => {
          const questionId = String(row.question.id);
          const classes = [
            "exam-palette-button",
            isAnswered(questionId) ? "is-answered" : "",
            isMarked(questionId) ? "is-marked" : "",
            index === ui.index ? "is-current" : "",
          ]
            .filter(Boolean)
            .join(" ");
          return `<button type="button" class="${classes}" data-action="palette-question" data-index="${index}" title="Question ${row.question.number}">${escapeHtml(row.question.number)}</button>`;
        }
      )
      .join("");
    palette.onclick = (event) => {
      const target = event.target.closest("[data-action='palette-question']");
      if (!target) return;
      goToQuestion(Number(target.dataset.index || 0));
    };
  }

  function goToQuestion(index) {
    const section = currentSection();
    if (!section) return;
    const rows = flattenQuestions(section);
    if (!rows.length) return;
    ui.index = Math.max(0, Math.min(index, rows.length - 1));
    const row = rows[ui.index];
    if (row.passage) {
      const passageIndex = (section.passages || []).findIndex((passage) => passage.id === row.passage.id);
      if (passageIndex >= 0 && passageIndex !== ui.passageIndex) {
        ui.passageIndex = passageIndex;
        renderContent();
      }
    }
    window.requestAnimationFrame(() => {
      const node = document.getElementById(`question-${row.question.number}`);
      if (node) {
        node.scrollIntoView({ behavior: "smooth", block: "center" });
        node.classList.add("is-focused");
        window.setTimeout(() => node.classList.remove("is-focused"), 1400);
        const input = node.querySelector("input, select, textarea");
        if (input) input.focus({ preventScroll: true });
      }
    });
    renderPalette(section);
    updateFooter(section);
  }

  function updateFooter(section) {
    const prev = el("exam-prev");
    const next = el("exam-next");
    const mark = el("exam-mark");
    const progress = el("exam-progress-text");
    if (!section) return;
    if (section.skill === "writing") {
      const tasks = (section.content && section.content.tasks) || [];
      prev.disabled = ui.taskIndex <= 0;
      next.disabled = ui.taskIndex >= tasks.length - 1;
      mark.disabled = true;
      const answered = tasks.filter((task) => (state.writing && state.writing[task.id] && state.writing[task.id].text || "").trim()).length;
      progress.textContent = `${answered} of ${tasks.length} tasks answered`;
      return;
    }
    if (section.skill === "speaking") {
      prev.disabled = true;
      next.disabled = true;
      mark.disabled = true;
      progress.textContent = "Record an answer for each question. Pronunciation is not assessed.";
      return;
    }
    const rows = flattenQuestions(section);
    prev.disabled = ui.index <= 0;
    next.disabled = ui.index >= rows.length - 1;
    mark.disabled = !rows.length;
    if (rows.length) {
      const row = rows[ui.index];
      const qid = String(row.question.id);
      mark.textContent = isMarked(qid) ? "Unmark review" : "Mark for review";
      mark.classList.toggle("is-marked", isMarked(qid));
      const answered = rows.filter((item) => isAnswered(String(item.question.id))).length;
      progress.textContent = `${answered} of ${rows.length} answered · question ${ui.index + 1}`;
    }
  }

  async function toggleMark(questionId) {
    const section = currentSection();
    if (!section) return;
    const marked = !isMarked(questionId);
    state.marked_for_review = new Set(state.marked_for_review || []);
    if (marked) state.marked_for_review.add(String(questionId));
    else state.marked_for_review.delete(String(questionId));
    state.marked_for_review = Array.from(state.marked_for_review);
    renderPalette(section);
    updateFooter(section);
    $$(`[data-action="toggle-mark"][data-question="${CSS.escape(String(questionId))}"]`).forEach((button) => {
      button.classList.toggle("is-marked", marked);
      button.setAttribute("aria-pressed", String(marked));
      const wrapper = button.closest(".exam-question");
      if (wrapper) wrapper.classList.toggle("is-marked", marked);
    });
    try {
      await api(urls.mark, {
        method: "POST",
        body: { section_key: section.key, question_id: String(questionId), marked },
      });
    } catch (error) {
      notify("The review mark could not be saved. It will stay on this device view only.", "warning");
    }
  }

  // ---------------------------------------------------------------------------
  // Section lifecycle
  // ---------------------------------------------------------------------------

  async function startSection(sectionKey, button) {
    if (button) button.disabled = true;
    try {
      const data = await api(sectionUrl(urls.startSection, sectionKey), { method: "POST", body: {} });
      state = data.state || state;
      ui.sectionKey = sectionKey;
      ui.index = 0;
      renderAll();
      notify("Section started. The server timer is now running.", "info");
    } catch (error) {
      notify(error.message, "error");
      if (error.status === 403 || error.status === 409) await refreshState(true);
    } finally {
      if (button) button.disabled = false;
    }
  }

  async function submitSection(auto = false) {
    const section = currentSection();
    if (!section || ui.autoSubmitting) return;
    if (!auto) {
      const confirmed = await confirmDialog(
        "Finish this section? Your answers will be locked and cannot be changed. You will move on according to the examination rules.",
        { title: "Finish section", confirmLabel: "Finish section" }
      );
      if (!confirmed) return;
    }
    ui.autoSubmitting = true;
    stopAudio();
    if (ui.recording) stopRecording(false);
    try {
      await flushPending();
      await flushPendingWriting();
      const data = await api(sectionUrl(urls.submitSection, section.key), { method: "POST", body: {} });
      if (data.report_url) {
        window.location.href = data.report_url;
        return;
      }
      state = data.state || state;
      const next = nextAvailableSection(section);
      if (next) {
        ui.sectionKey = next.key;
        ui.index = 0;
        ui.taskIndex = 0;
        ui.passageIndex = 0;
      }
      renderAll();
      notify(auto ? "Time expired. The section was submitted automatically." : "Section submitted.", auto ? "warning" : "success");
    } catch (error) {
      notify(error.message, "error");
      await refreshState(true);
    } finally {
      ui.autoSubmitting = false;
    }
  }

  async function submitExam() {
    const confirmed = await confirmDialog(
      "Submit the entire examination? Every open section will be finalised. Unanswered questions receive no marks and this cannot be undone.",
      { title: "Submit examination", confirmLabel: "Submit examination" }
    );
    if (!confirmed) return;
    try {
      await flushPending();
      await flushPendingWriting();
      const data = await api(urls.submit, { method: "POST", body: {} });
      window.location.href = data.report_url || urls.report;
    } catch (error) {
      notify(error.message, "error");
    }
  }

  // ---------------------------------------------------------------------------
  // Timer
  // ---------------------------------------------------------------------------

  function updateTimerDisplay() {
    const section = currentSection();
    const timerNode = el("exam-timer");
    const noteNode = el("exam-timer-note");
    if (!timerNode) return;
    if (!section || !section.deadline_at) {
      timerNode.textContent = section && section.status === "submitted" ? "—" : "Untimed";
      timerNode.className = "exam-timer";
      if (noteNode) noteNode.textContent = section && section.status === "submitted" ? "Section submitted" : "Practice mode: no hard deadline";
      return;
    }
    const deadline = Date.parse(section.deadline_at);
    const remaining = Math.max(0, Math.round((deadline - (Date.now() + ui.serverOffset)) / 1000));
    timerNode.textContent = formatClock(remaining);
    timerNode.className = `exam-timer ${remaining <= 60 ? "is-critical" : remaining <= 300 ? "is-warning" : ""}`;
    if (noteNode) {
      noteNode.textContent = remaining <= 0 ? "Time expired — submitting" : "Server-authoritative countdown";
    }
    if (remaining <= 0 && !ui.autoSubmitting && section.status === "in_progress") {
      submitSection(true);
    }
  }

  function tickTimer() {
    const now = Date.now();
    if (now - ui.lastTick < 500) return;
    ui.lastTick = now;
    updateTimerDisplay();
  }

  async function syncTimer() {
    try {
      const data = await api(urls.timer);
      if (data.report_url) {
        window.location.href = data.report_url;
        return;
      }
      if (data.timer) {
        applyServerTime(data.timer.server_time);
        const section = sectionByKey(data.timer.current_section_key);
        if (section && data.timer.current_section_key === ui.sectionKey) {
          section.deadline_at = data.timer.section_deadline_at;
          section.remaining_seconds = data.timer.section_remaining_seconds;
          section.status = data.timer.current_section_status;
        }
      }
      updateTimerDisplay();
    } catch (error) {
      setConnection("Timer sync failed — using last server time", "is-offline");
    }
  }

  // ---------------------------------------------------------------------------
  // Audio playback (speech synthesis; transcript never rendered)
  // ---------------------------------------------------------------------------

  function speechSupported() {
    return "speechSynthesis" in window && "SpeechSynthesisUtterance" in window;
  }

  function voiceForLanguage(language) {
    const voices = window.speechSynthesis.getVoices ? window.speechSynthesis.getVoices() : [];
    return voices.find((voice) => (voice.lang || "").toLowerCase().startsWith((language || "en").toLowerCase())) || null;
  }

  async function playAudio(button) {
    const sectionKey = button.dataset.section;
    const partKey = button.dataset.part;
    if (!speechSupported()) {
      notify("This browser cannot play the listening recording. Use a browser with speech synthesis or review the transcript after submission.", "error", 8000);
      return;
    }
    if (ui.audio && ui.audio.speaking) {
      notify("A recording is already playing. Stop it before starting another part.", "warning");
      return;
    }
    button.disabled = true;
    try {
      const data = await api(sectionUrl(urls.audio, sectionKey, partKey), { method: "POST", body: {} });
      const section = currentSection();
      if (section) {
        const group = (section.groups || []).find((item) => String(item.part_key || (item.content && item.content.part) || item.order) === String(partKey));
        if (group) {
          group.audio = { policy: data.policy, plays: data.plays, remaining: data.remaining, can_play: data.policy === "free_replay" || data.remaining == null || data.remaining > 0 };
        }
      }
      updateAudioControls(sectionKey, partKey, data);
      speakPart(data, sectionKey, partKey);
    } catch (error) {
      notify(error.message, "error");
      if (error.status === 403 || error.status === 409 || error.status === 429) {
        const groupBar = button.closest(".exam-listening-part");
        const status = groupBar && groupBar.querySelector("[data-audio-status]");
        if (status) status.textContent = "No further plays are allowed by the examination policy";
      }
      button.disabled = false;
    }
  }

  function updateAudioControls(sectionKey, partKey, data) {
    const part = document.querySelector(`.exam-listening-part[data-audio-part="${CSS.escape(String(partKey))}"]`);
    if (!part) return;
    const status = part.querySelector("[data-audio-status]");
    if (status) {
      status.textContent = data.policy === "free_replay"
        ? "Unlimited replay in this mode"
        : data.remaining == null
          ? "Playback available"
          : data.remaining > 0
            ? `${data.remaining} play${data.remaining === 1 ? "" : "s"} remaining`
            : "No plays remaining";
    }
    const button = part.querySelector("[data-action='play-audio']");
    if (button) {
      button.disabled = !(data.policy === "free_replay" || data.remaining == null || data.remaining > 0);
      button.textContent = data.plays > 0 && data.policy !== "free_replay" ? "▶ Play again" : "▶ Play recording";
    }
  }

  function speakPart(data, sectionKey, partKey) {
    window.speechSynthesis.cancel();
    const player = {
      speaking: true,
      sectionKey,
      partKey,
      cancelled: false,
      segments: data.segments || [],
      index: 0,
      startedAt: Date.now(),
      partElement: document.querySelector(`.exam-listening-part[data-audio-part="${CSS.escape(String(partKey))}"]`),
    };
    ui.audio = player;
    const part = player.partElement;
    if (part) {
      const play = part.querySelector("[data-action='play-audio']");
      const stop = part.querySelector("[data-action='stop-audio']");
      const status = part.querySelector("[data-audio-status]");
      if (play) play.hidden = true;
      if (stop) stop.hidden = false;
      if (status) status.textContent = `Playing ${player.segments.length} segment(s)…`;
    }
    const voices = window.speechSynthesis.getVoices ? window.speechSynthesis.getVoices() : [];
    if (!voices.length) {
      window.speechSynthesis.onvoiceschanged = () => {
        /* voices become available asynchronously; utterances already queued still use the default */
      };
    }
    const language = data.voice || "en-GB";
    const rate = Number(data.rate || 0.95);
    const speakerPitch = new Map();

    const speakNext = () => {
      if (!ui.audio || ui.audio !== player || player.cancelled) return;
      if (player.index >= player.segments.length) {
        finishAudio(player);
        return;
      }
      const segment = player.segments[player.index];
      const utterance = new SpeechSynthesisUtterance(segment.text);
      utterance.lang = language;
      utterance.rate = rate;
      const voice = voiceForLanguage(language);
      if (voice) utterance.voice = voice;
      if (!speakerPitch.has(segment.speaker)) {
        speakerPitch.set(segment.speaker, 0.88 + speakerPitch.size * 0.12);
      }
      utterance.pitch = Math.min(1.3, speakerPitch.get(segment.speaker));
      utterance.onend = () => {
        if (!ui.audio || ui.audio !== player || player.cancelled) return;
        player.index += 1;
        if (player.partElement) {
          const status = player.partElement.querySelector("[data-audio-status]");
          if (status) status.textContent = `Playing… segment ${Math.min(player.index + 1, player.segments.length)} of ${player.segments.length}`;
        }
        speakNext();
      };
      utterance.onerror = (event) => {
        if (event.error === "canceled" || event.error === "interrupted") return;
        notify("The browser could not finish audio playback. You can continue answering.", "warning");
        finishAudio(player);
      };
      try {
        window.speechSynthesis.speak(utterance);
      } catch (error) {
        notify("The browser blocked speech playback. Press play again to retry.", "error");
        finishAudio(player);
      }
    };
    window.speechSynthesis.resume();
    speakNext();
    void player.startedAt;
  }

  function finishAudio(player) {
    if (!player || player.cancelled) return;
    player.speaking = false;
    const part = player.partElement;
    if (part) {
      const play = part.querySelector("[data-action='play-audio']");
      const stop = part.querySelector("[data-action='stop-audio']");
      const status = part.querySelector("[data-audio-status]");
      if (play) play.hidden = false;
      if (stop) stop.hidden = true;
      if (status && !status.textContent.startsWith("No further")) status.textContent = "Recording finished";
    }
    if (ui.audio === player) ui.audio = null;
    api(sectionUrl(urls.audioEvent, player.sectionKey), {
      method: "POST",
      body: { part_key: player.partKey, event: "ended", position_seconds: 0 },
    }).catch(() => {});
  }

  function stopAudio() {
    const player = ui.audio;
    if (!player) return;
    player.cancelled = true;
    player.speaking = false;
    try {
      window.speechSynthesis.cancel();
    } catch (error) {
      /* ignore */
    }
    const part = player.partElement;
    if (part) {
      const play = part.querySelector("[data-action='play-audio']");
      const stop = part.querySelector("[data-action='stop-audio']");
      const status = part.querySelector("[data-audio-status]");
      if (play) play.hidden = false;
      if (stop) stop.hidden = true;
      if (status) status.textContent = "Playback stopped";
    }
    if (ui.audio === player) ui.audio = null;
    api(sectionUrl(urls.audioEvent, player.sectionKey), {
      method: "POST",
      body: { part_key: player.partKey, event: "pause", position_seconds: 0 },
    }).catch(() => {});
  }

  // ---------------------------------------------------------------------------
  // Speaking preparation, recording, transcript saving, live examiner
  // ---------------------------------------------------------------------------

  function startPreparation(button) {
    const block = button.closest(".exam-prep-timer");
    const display = block && block.querySelector("[data-prep-display]");
    const seconds = Number(button.dataset.seconds || 60);
    let remaining = seconds;
    button.disabled = true;
    const update = () => {
      if (!display) return;
      display.textContent = remaining > 0 ? `Preparation time: ${formatClock(remaining)}` : "Preparation finished — begin speaking now.";
    };
    update();
    const timer = window.setInterval(() => {
      remaining -= 1;
      update();
      if (remaining <= 0) {
        window.clearInterval(timer);
        button.disabled = false;
        notify("Preparation time is over. Start your long turn.", "info");
      }
    }, 1000);
  }

  async function startRecording(button) {
    if (ui.recording) {
      notify("Stop the current recording before starting another.", "warning");
      return;
    }
    const recorder = button.closest("[data-recorder]");
    if (!recorder) return;
    try {
      const audioConstraints = ui.audioDeviceId
        ? { deviceId: { exact: ui.audioDeviceId } }
        : true;
      const stream = await navigator.mediaDevices.getUserMedia({ audio: audioConstraints });
      populateMicrophones();
      const mimeCandidates = ["audio/webm;codecs=opus", "audio/webm", "audio/ogg;codecs=opus", "audio/mp4"];
      const mimeType = mimeCandidates.find((type) => window.MediaRecorder.isTypeSupported && window.MediaRecorder.isTypeSupported(type)) || "";
      const mediaRecorder = new MediaRecorder(stream, mimeType ? { mimeType } : undefined);
      const chunks = [];
      const element = {
        recorder: mediaRecorder,
        stream,
        chunks,
        startedAt: Date.now(),
        sectionKey: recorder.dataset.section,
        part: Number(recorder.dataset.part || 1),
        questionId: recorder.dataset.questionId,
        block: recorder,
        recognition: null,
        transcript: "",
        live: recorder.dataset.live === "1",
      };
      ui.recording = element;
      mediaRecorder.ondataavailable = (event) => {
        if (event.data && event.data.size) chunks.push(event.data);
      };
      mediaRecorder.onstop = () => finishRecording(element);
      mediaRecorder.start(1000);
      button.hidden = true;
      const stopButton = recorder.querySelector("[data-action='record-stop']");
      if (stopButton) stopButton.hidden = false;
      const status = recorder.querySelector("[data-record-status]");
      if (status) status.textContent = "Recording… speak clearly";
      startDurationTicker(element);
      startSpeechRecognition(element);
    } catch (error) {
      notify("Microphone access was refused or is unavailable. You can still type a transcript.", "error", 7000);
    }
  }

  function startDurationTicker(element) {
    const display = element.block.querySelector("[data-record-time]");
    const section = currentSection();
    const max = Number(
      (section && section.content && section.content.recording_max_seconds) || 180
    );
    const timer = window.setInterval(() => {
      if (!ui.recording || ui.recording !== element) {
        window.clearInterval(timer);
        return;
      }
      const elapsed = Math.floor((Date.now() - element.startedAt) / 1000);
      if (display) display.textContent = formatClock(elapsed);
      if (elapsed >= max) {
        stopRecording(true);
      }
    }, 500);
    element.timer = timer;
  }

  function startSpeechRecognition(element) {
    const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!Recognition) return;
    try {
      const recognition = new Recognition();
      recognition.continuous = true;
      recognition.interimResults = true;
      recognition.lang = "en-GB";
      let finalText = "";
      recognition.onresult = (event) => {
        let interim = "";
        for (let index = event.resultIndex; index < event.results.length; index += 1) {
          const result = event.results[index];
          if (result.isFinal) finalText += result[0].transcript + " ";
          else interim += result[0].transcript;
        }
        element.transcript = (finalText + interim).trim();
        const textarea = element.block.querySelector("[data-transcript]");
        if (textarea) textarea.value = element.transcript;
      };
      recognition.onerror = () => {
        recognition.stop();
      };
      recognition.start();
      element.recognition = recognition;
    } catch (error) {
      /* speech recognition is an optional convenience */
    }
  }

  function stopRecording(upload) {
    const element = ui.recording;
    if (!element) return;
    ui.recording = null;
    window.clearInterval(element.timer);
    const status = element.block.querySelector("[data-record-status]");
    if (status) status.textContent = "Preparing recording…";
    if (element.recognition) {
      try {
        element.recognition.stop();
      } catch (error) {
        /* ignore */
      }
    }
    try {
      if (element.recorder.state !== "inactive") element.recorder.stop();
      else finishRecording(element, upload);
    } catch (error) {
      element.stream.getTracks().forEach((track) => track.stop());
    }
    if (!element.recorder.onstop) {
      element.stream.getTracks().forEach((track) => track.stop());
    }
    element.shouldUpload = upload;
  }

  async function finishRecording(element, uploadOverride) {
    element.stream.getTracks().forEach((track) => track.stop());
    const duration = Math.max(1, Math.round((Date.now() - element.startedAt) / 1000));
    const start = element.block.querySelector("[data-action='record-start']");
    const stopButton = element.block.querySelector("[data-action='record-stop']");
    const status = element.block.querySelector("[data-record-status]");
    if (start) start.hidden = false;
    if (stopButton) stopButton.hidden = true;
    const textarea = element.block.querySelector("[data-transcript]");
    const transcript = (element.transcript || (textarea ? textarea.value : "") || "").trim();
    const shouldUpload = uploadOverride !== false && element.shouldUpload !== false;
    const blob = new Blob(element.chunks, { type: element.chunks.length ? element.chunks[0].type : "audio/webm" });

    if (!shouldUpload) {
      if (status) status.textContent = "Recording discarded";
      return;
    }
    if (!blob.size && !transcript) {
      if (status) status.textContent = "No audio captured. Type a transcript instead.";
      return;
    }
    if (status) status.textContent = "Uploading response…";
    const formData = new FormData();
    if (blob.size) formData.append("audio", blob, `response-${element.questionId || "part"}.webm`);
    formData.append("part", String(element.part));
    formData.append("question_id", element.questionId || "");
    formData.append("transcript", transcript);
    formData.append("duration_seconds", String(duration));
    try {
      await api(sectionUrl(urls.recording, element.sectionKey), { method: "POST", formData });
      if (status) status.textContent = "Response saved.";
      notify("Speaking response saved.", "success");
      if (element.live) {
        ui.liveHistory.push({
          role: "candidate",
          item_id: element.questionId || "",
          text: transcript,
        });
        const log = el("exam-examiner-log");
        if (log) {
          log.innerHTML += `<div class="exam-candidate-message"><span class="exam-message-role">You</span><p>${escapeHtml(transcript || "Recorded response saved.")}</p></div>`;
          log.scrollTop = log.scrollHeight;
        }
        await requestExaminerTurn();
      } else {
        await refreshState(true);
      }
    } catch (error) {
      if (status) status.textContent = `Not saved: ${error.message}`;
      notify(error.message, "error");
    }
  }

  async function saveTranscript(button) {
    const recorder = button.closest("[data-recorder]");
    const textarea = recorder && recorder.querySelector("[data-transcript]");
    const transcript = textarea ? textarea.value.trim() : "";
    if (!transcript) {
      notify("Type a transcript before saving.", "warning");
      return;
    }
    button.disabled = true;
    const formData = new FormData();
    formData.append("part", button.dataset.part || "1");
    formData.append("question_id", button.dataset.questionId || "");
    formData.append("transcript", transcript);
    formData.append("duration_seconds", String(Math.max(10, wordCount(transcript) / 2)));
    try {
      await api(sectionUrl(urls.recording, button.dataset.section), { method: "POST", formData });
      notify("Transcript saved.", "success");
      if (button.dataset.live === "1") {
        ui.liveHistory.push({
          role: "candidate",
          item_id: button.dataset.questionId || "",
          text: transcript,
        });
        const log = el("exam-examiner-log");
        if (log) {
          log.innerHTML += `<div class="exam-candidate-message"><span class="exam-message-role">You</span><p>${escapeHtml(transcript)}</p></div>`;
          log.scrollTop = log.scrollHeight;
        }
        await requestExaminerTurn();
      } else {
        await refreshState(true);
      }
    } catch (error) {
      notify(error.message, "error");
    } finally {
      button.disabled = false;
    }
  }

  async function beginLiveExaminer() {
    const begin = document.querySelector("[data-action='live-begin']");
    if (begin) begin.disabled = true;
    await requestExaminerTurn();
  }

  async function requestExaminerTurn() {
    const section = currentSection();
    if (!section) return;
    const log = el("exam-examiner-log");
    const turnHost = el("exam-live-turn");
    try {
      const data = await api(sectionUrl(urls.examiner, section.key), {
        method: "POST",
        body: { history: ui.liveHistory },
      });
      const turn = data.turn;
      ui.liveTurn = turn;
      ui.liveHistory.push({ role: "examiner", item_id: turn.item_id || "", text: turn.text || "" });
      if (log) {
        log.innerHTML += `<div class="exam-examiner-message"><span class="exam-message-role">Examiner</span><p>${escapeHtml(turn.text || "")}</p></div>`;
        log.scrollTop = log.scrollHeight;
      }
      speakExaminer(turn.text);
      if (turn.done) {
        if (turnHost) turnHost.innerHTML = `<div class="exam-live-done"><p>${escapeHtml(turn.text || "The examination has ended.")}</p><button type="button" class="exam-button exam-button-primary" data-action="submit-live-section">Finish speaking section</button></div>`;
        return;
      }
      if (turn.kind === "cue_card") {
        const cue = turn.cue_card || {};
        if (turnHost) {
          turnHost.innerHTML = `<div class="exam-cue-card"><h3>${escapeHtml(turn.text)}</h3><ul>${(cue.bullets || []).map((bullet) => `<li>${escapeHtml(bullet)}</li>`).join("")}</ul><p class="exam-muted">Preparation: ${turn.preparation_seconds || 60} seconds · Speaking: ${turn.speaking_seconds || 120} seconds</p></div>
          <div class="exam-prep-timer"><button type="button" class="exam-button exam-button-small" data-action="start-prep" data-seconds="${turn.preparation_seconds || 60}">Start preparation</button><p class="exam-prep-display" data-prep-display>Preparation not started</p></div>
          ${renderSpeakingRecorder(section, turn.part, turn.item_id, "Live examiner response")}
          <button type="button" class="exam-button exam-button-quiet" data-action="live-next">Next examiner question</button>`;
          const cueRecorder = turnHost.querySelector("[data-recorder]");
          if (cueRecorder) cueRecorder.dataset.live = "1";
        }
      } else if (turnHost) {
        turnHost.innerHTML = `${renderSpeakingRecorder(section, turn.part, turn.item_id, "Live examiner response")}
          <button type="button" class="exam-button exam-button-quiet" data-action="live-next">Next examiner question</button>`;
        const recorder = turnHost.querySelector("[data-recorder]");
        if (recorder) recorder.dataset.live = "1";
      }
      bindLiveTurn(turnHost);
    } catch (error) {
      const begin = document.querySelector("[data-action='live-begin']");
      if (begin) begin.disabled = false;
      notify(error.message, "error");
    }
  }

  function bindLiveTurn(host) {
    if (!host) return;
    host.onclick = async (event) => {
      const action = event.target.closest("[data-action]");
      if (!action) return;
      if (action.dataset.action === "start-prep") startPreparation(action);
      else if (action.dataset.action === "record-start") await startRecording(action);
      else if (action.dataset.action === "record-stop") stopRecording(true);
      else if (action.dataset.action === "save-transcript") {
        action.dataset.live = "1";
        await saveTranscript(action);
      } else if (action.dataset.action === "live-next") await requestExaminerTurn();
      else if (action.dataset.action === "submit-live-section") await submitSection();
    };
  }

  function speakExaminer(text) {
    if (!text || !speechSupported()) return;
    try {
      window.speechSynthesis.cancel();
      const utterance = new SpeechSynthesisUtterance(text);
      utterance.lang = "en-GB";
      utterance.rate = 0.98;
      const voice = voiceForLanguage("en-GB");
      if (voice) utterance.voice = voice;
      window.speechSynthesis.speak(utterance);
    } catch (error) {
      /* audio is optional */
    }
  }

  // ---------------------------------------------------------------------------
  // Reading highlight
  // ---------------------------------------------------------------------------

  function highlightSelection(button) {
    const panel = button.closest(".exam-reading-passage-panel");
    const body = panel && panel.querySelector("[data-passage-body]");
    const selection = window.getSelection();
    if (!body || !selection || selection.isCollapsed || !selection.rangeCount) {
      notify("Select some passage text first, then choose Highlight.", "info");
      return;
    }
    const range = selection.getRangeAt(0);
    if (!body.contains(range.commonAncestorContainer)) {
      notify("Highlighting only works inside the passage.", "info");
      return;
    }
    try {
      const mark = document.createElement("mark");
      range.surroundContents(mark);
      selection.removeAllRanges();
    } catch (error) {
      notify("Select a shorter, single paragraph to highlight.", "warning");
    }
  }

  async function reviewAnswers() {
    const section = currentSection();
    if (!section) return;
    if (section.skill === "writing") {
      const tasks = (section.content && section.content.tasks) || [];
      const answered = tasks.filter((task) => ((state.writing && state.writing[task.id] && state.writing[task.id].text) || "").trim()).length;
      await confirmDialog(
        `${answered} of ${tasks.length} writing task(s) have text. Unsubmitted work is not graded after you finish the section.`,
        { title: "Review writing", confirmLabel: "Keep working" }
      );
      return;
    }
    if (section.skill === "speaking") {
      const recordings = section.recordings || [];
      await confirmDialog(
        `${recordings.length} recorded or transcribed response(s) saved. Pronunciation is reported as unassessed.`,
        { title: "Review speaking", confirmLabel: "Keep working" }
      );
      return;
    }
    const rows = flattenQuestions(section);
    const unanswered = rows
      .map((row, index) => ({ row, index }))
      .filter((item) => !isAnswered(String(item.row.question.id)));
    const marked = rows
      .filter((row) => isMarked(String(row.question.id)))
      .map((row) => row.question.number);
    const message = `${rows.length - unanswered.length} of ${rows.length} questions answered.`
      + (unanswered.length ? ` Unanswered: ${unanswered.slice(0, 24).map((item) => item.row.question.number).join(", ")}${unanswered.length > 24 ? "…" : ""}.` : " Every question has an answer.")
      + (marked.length ? ` Marked for review: ${marked.join(", ")}.` : "");
    const goToFirst = await confirmDialog(message, {
      title: "Review answers",
      confirmLabel: unanswered.length ? "Go to first unanswered" : "Close",
    });
    if (goToFirst && unanswered.length) goToQuestion(unanswered[0].index);
  }

  // ---------------------------------------------------------------------------
  // Global bindings
  // ---------------------------------------------------------------------------

  function bindGlobal() {
    el("exam-submit-all")?.addEventListener("click", submitExam);
    el("exam-submit-section")?.addEventListener("click", () => submitSection(false));
    el("exam-prev")?.addEventListener("click", () => {
      const section = currentSection();
      if (!section) return;
      if (section.skill === "writing") {
        ui.taskIndex = Math.max(0, ui.taskIndex - 1);
        renderContent();
      } else {
        goToQuestion(ui.index - 1);
      }
    });
    el("exam-next")?.addEventListener("click", () => {
      const section = currentSection();
      if (!section) return;
      if (section.skill === "writing") {
        const tasks = (section.content && section.content.tasks) || [];
        ui.taskIndex = Math.min(tasks.length - 1, ui.taskIndex + 1);
        renderContent();
      } else {
        goToQuestion(ui.index + 1);
      }
    });
    el("exam-review")?.addEventListener("click", reviewAnswers);
    el("exam-mark")?.addEventListener("click", () => {
      const section = currentSection();
      if (!section || !["listening", "reading"].includes(section.skill)) return;
      const rows = flattenQuestions(section);
      if (rows[ui.index]) toggleMark(rows[ui.index].question.id);
    });
    el("exam-nav-toggle")?.addEventListener("click", () => {
      const open = app.classList.toggle("is-sidebar-open");
      el("exam-nav-toggle")?.setAttribute("aria-expanded", String(open));
    });
    el("exam-fullscreen")?.addEventListener("click", async () => {
      try {
        if (document.fullscreenElement) await document.exitFullscreen();
        else await document.documentElement.requestFullscreen();
      } catch (error) {
        notify("Full-screen mode is unavailable in this browser.", "info");
      }
    });

    el("exam-section-nav")?.addEventListener("click", async (event) => {
      const button = event.target.closest("[data-action='select-section']");
      if (!button) return;
      const key = button.dataset.section;
      const section = sectionByKey(key);
      if (!section || section.status === "locked") return;
      if (["listening", "reading", "writing"].includes(section.skill) && !["submitted", "expired"].includes(section.status)) {
        await flushPending();
        await flushPendingWriting();
      }
      ui.sectionKey = key;
      ui.index = 0;
      ui.taskIndex = 0;
      if (section.current_question_id) {
        const rows = flattenQuestions(section);
        const index = rows.findIndex(
          (row) => String(row.question.id) === String(section.current_question_id)
        );
        if (index >= 0) ui.index = index;
      }
      renderAll();
    });

    document.addEventListener("keydown", (event) => {
      if (!event.altKey) return;
      const key = event.key.toLowerCase();
      if (key === "n") {
        event.preventDefault();
        el("exam-next")?.click();
      } else if (key === "p") {
        event.preventDefault();
        el("exam-prev")?.click();
      } else if (key === "m") {
        event.preventDefault();
        el("exam-mark")?.click();
      } else if (key === "f") {
        event.preventDefault();
        el("exam-fullscreen")?.click();
      }
    });

    window.addEventListener("beforeunload", (event) => {
      if (ui.pending.size > 0 || ui.pendingWriting.size > 0) {
        event.preventDefault();
        event.returnValue = "";
      }
      // Cancel speech when leaving to avoid background audio.
      try {
        window.speechSynthesis.cancel();
      } catch (error) {
        /* ignore */
      }
    });

    window.setInterval(tickTimer, 1000);
    window.setInterval(syncTimer, 30000);
  }

  // ---------------------------------------------------------------------------
  // Boot
  // ---------------------------------------------------------------------------

  async function init() {
    bindGlobal();
    setConnection("Online · answers save automatically", "is-online");
    applyServerTime(state.server_time);
    if (state.status === "completed") {
      window.location.href = urls.report;
      return;
    }
    ui.sectionKey = chooseSectionKey();
    // Restore the last active question for this section when the server has one.
    const section = currentSection();
    if (section && section.current_question_id) {
      const rows = flattenQuestions(section);
      const index = rows.findIndex((row) => String(row.question.id) === String(section.current_question_id));
      if (index >= 0) ui.index = index;
    }
    renderAll();
    await syncTimer();
    if (state.status === "completed") {
      window.location.href = urls.report;
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();