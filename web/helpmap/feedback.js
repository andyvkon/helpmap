/* Anonymous, per-resource accuracy feedback. Nothing is written to browser storage. */
(() => {
  "use strict";
  const sent = new Set(), pending = new Map();
  const reasons = [
    ["contact", "feedbackContact"], ["services", "feedbackServices"],
    ["cost_eligibility", "feedbackCost"], ["closed", "feedbackClosed"],
    ["hours", "feedbackHours"], ["other", "feedbackOther"]
  ];
  function mount(container, resource) {
    const id = Number(resource.id);
    if (!container || !Number.isSafeInteger(id) || id <= 0) return;
    const i18n = window.HelpMapI18n;
    const root = document.createElement("section");
    root.className = "hm-feedback";
    root.setAttribute("aria-labelledby", "feedbackHeading");
    root.innerHTML = `
      <h3 id="feedbackHeading" data-i18n="feedbackQuestion">Is this information accurate?</h3>
      <p data-i18n="feedbackIntro">Help us keep resource information up to date.</p>
      <div class="hm-feedback-choices">
        <button type="button" class="hm-feedback-yes"><span aria-hidden="true">✓</span> <span data-i18n="feedbackYes">Yes</span></button>
        <button type="button" class="hm-feedback-no" aria-expanded="false" aria-controls="feedbackCorrection"><span aria-hidden="true">×</span> <span data-i18n="feedbackNo">No</span></button>
      </div>
      <form id="feedbackCorrection" hidden>
        <fieldset>
          <legend data-i18n="feedbackWhy">What information is incorrect?</legend>
          ${reasons.map(([value,key]) => `<label><input type="checkbox" name="reason" value="${value}"><span data-i18n="${key}"></span></label>`).join("")}
        </fieldset>
        <label for="feedbackNote" data-i18n="feedbackDetail">Additional details (optional)</label>
        <textarea id="feedbackNote" maxlength="300" rows="2" data-i18n-placeholder="feedbackPlaceholder"></textarea>
        <p class="hm-feedback-privacy" data-i18n="feedbackPrivacy">Please don't include your name, contact details, or private medical or legal information.</p>
        <button type="submit" class="hm-feedback-submit" data-i18n="feedbackSend">Send correction</button>
      </form>
      <p class="hm-feedback-message" role="status" aria-live="polite"></p>
    `;
    container.replaceChildren(root);
    const yes = root.querySelector(".hm-feedback-yes"), no = root.querySelector(".hm-feedback-no");
    const form = root.querySelector("form"), status = root.querySelector(".hm-feedback-message");
    const note = root.querySelector("textarea"), choices = root.querySelector(".hm-feedback-choices");
    const controls = [...root.querySelectorAll("button,input,textarea")];
    let busy = false;
    function message(key) {
      status.dataset.i18n = key;
      status.textContent = i18n.t(key);
    }
    function complete() {
      const heading = root.querySelector("h3");
      heading.hidden = true;
      root.querySelector("p[data-i18n='feedbackIntro']").hidden = true;
      choices.hidden = true; form.hidden = true;
      root.removeAttribute("aria-labelledby");
      root.classList.add("hm-feedback-complete");
      message("feedbackThanks");
    }
    i18n.updateText(root);
    if (sent.has(id)) { complete(); return; }
    if (pending.has(id)) {
      const old = pending.get(id);
      if (!old.accurate) {
        form.hidden = false; no.setAttribute("aria-expanded", "true");
        for (const input of form.querySelectorAll("input")) input.checked = old.reasons.includes(input.value);
        note.value = old.note;
      }
    }
    no.addEventListener("click", () => {
      if (busy) return;
      form.hidden = !form.hidden;
      no.setAttribute("aria-expanded", String(!form.hidden));
      if (!form.hidden) form.querySelector("input").focus({preventScroll:true});
    });
    async function submit(accurate) {
      if (busy || sent.has(id)) return;
      const selected = accurate ? [] : [...form.querySelectorAll("input:checked")].map(input => input.value);
      if (!accurate && !selected.length) { message("feedbackChoose"); return; }
      const detail = accurate ? "" : note.value.trim();
      let payload = pending.get(id);
      if (!payload || payload.accurate !== accurate || payload.note !== detail || JSON.stringify(payload.reasons) !== JSON.stringify(selected)) {
        if (!globalThis.crypto?.randomUUID) { message("feedbackError"); return; }
        payload = {resource_id:id, submission_id:crypto.randomUUID(), accurate, reasons:selected, note:detail};
        pending.set(id,payload);
      }
      busy = true; controls.forEach(el => el.disabled = true); message("feedbackSending");
      try {
        const res = await fetch("/api/v2/resources/feedback", {
          method:"POST", headers:{"Content-Type":"application/json","Accept":"application/json"},
          credentials:"same-origin", cache:"no-store", body:JSON.stringify(payload),
          signal:AbortSignal.timeout(12000)
        });
        if (res.status === 429) { message("feedbackRate"); return; }
        if (res.status === 422) { pending.delete(id); message("feedbackInvalid"); return; }
        if (!res.ok || !(await res.json()).ok) throw new Error("Feedback unavailable");
        sent.add(id); pending.delete(id); complete();
      } catch (_) { message("feedbackError"); }
      finally { busy = false; controls.forEach(el => el.disabled = false); }
    }
    yes.addEventListener("click", () => submit(true));
    form.addEventListener("submit", event => { event.preventDefault(); submit(false); });
  }
  window.HelpMapFeedback = Object.freeze({mount});
})();
