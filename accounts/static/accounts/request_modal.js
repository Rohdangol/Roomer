"use strict";
(() => {
    const trigger = document.querySelector("[data-request-modal-trigger]");
    const dialog = document.getElementById("rental-request-modal");
    if (!trigger || !dialog || typeof dialog.showModal !== "function") return;
    const content = dialog.querySelector(".request-modal-content");
    const status = dialog.querySelector(".request-modal-status");
    let loading = false;
    let submitting = false;
    function focusContent() {
        const error = content.querySelector(".errorlist");
        if (error) { error.tabIndex = -1; error.focus(); }
        else content.querySelector("input:not([type=hidden]), textarea")?.focus();
    }
    function close() { dialog.close(); }
    dialog.querySelector("[data-request-close]").addEventListener("click", close);
    dialog.addEventListener("close", () => {
        document.documentElement.classList.remove("request-modal-open");
        trigger.focus();
    });
    // Native dialog provides focus containment and Escape dismissal.
    trigger.addEventListener("click", async event => {
        if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
        event.preventDefault();
        if (!dialog.open) dialog.showModal();
        document.documentElement.classList.add("request-modal-open");
        if (content.querySelector("form")) { focusContent(); return; }
        if (loading) return;
        loading = true;
        status.textContent = "Loading form...";
        try {
            const response = await fetch(trigger.href, {headers: {"X-Requested-With": "XMLHttpRequest"}});
            if (!response.ok || response.redirected) throw new Error("unavailable");
            content.innerHTML = await response.text();
            syncOccupantFields(content.querySelector(".request-submission-form"));
            status.textContent = "";
            if (dialog.open) focusContent();
        } catch (error) {
            status.textContent = "The form could not load. Open the request page to continue.";
            const link = document.createElement("a");
            link.href = trigger.href;
            link.textContent = "Open request page";
            content.replaceChildren(link);
        } finally { loading = false; }
    });
    content.addEventListener("click", event => {
        if (event.target.closest("[data-request-cancel]")) { event.preventDefault(); close(); }
    });
    content.addEventListener("submit", async event => {
        const form = event.target;
        if (!form.matches(".request-submission-form, .request-identity-form")) return;
        event.preventDefault();
        if (submitting) return;
        submitting = true;
        const button = form.querySelector("button[type=submit]");
        button.disabled = true;
        form.setAttribute("aria-busy", "true");
        status.textContent = form.matches(".request-identity-form") ? "Submitting ID..." : "Sending request...";
        try {
            // FormData includes Django's CSRF token; the existing service owns all checks.
            const response = await fetch(form.action, {method: "POST", body: new FormData(form), headers: {"X-Requested-With": "XMLHttpRequest"}});
            if (response.redirected) { window.location.assign(response.url); return; }
            if (!response.ok) throw new Error("submission failed");
            content.innerHTML = await response.text();
            syncOccupantFields(content.querySelector(".request-submission-form"));
            status.textContent = "Please correct the errors below. Select both ID images again if needed.";
            if (dialog.open) focusContent();
        } catch (error) {
            status.textContent = "Submission could not be confirmed. Check your Profile or My Requests before retrying. Your entered values are retained.";
        } finally {
            submitting = false;
            button.disabled = false;
            form.removeAttribute("aria-busy");
        }
    });
})();

function syncOccupantFields(form) {
    if (!form) return;
    const group = form.querySelector("[name=occupant_group]:checked")?.value;
    const section = form.querySelector("[data-roommates]");
    const hasOthers = group === "family" || group === "roommates";
    section.hidden = section.disabled = !hasOthers;
    if (group === "family") {
        const people = section.querySelector("[data-people]");
        while (people.childElementCount > 1) people.lastElementChild.remove();
        section.querySelector("[name=mates-TOTAL_FORMS]").value = people.childElementCount;
    }
    section.querySelectorAll("[name$='-relationship']").forEach(select => {
        for (const option of select.options) {
            option.disabled = option.hidden = hasOthers && option.value !== "" && (group === "family" ? option.value !== "Spouse" : option.value === "Spouse");
        }
        if (group === "family") select.value = "Spouse";
        else if (select.value === "Spouse") select.value = "";
    });
    section.querySelector("[data-add]")?.toggleAttribute("hidden", group !== "roommates" || section.querySelector("[data-people]").childElementCount >= Number(section.dataset.limit));
    section.querySelector("[data-remove]")?.toggleAttribute("hidden", group !== "roommates" || section.querySelector("[data-people]").childElementCount <= 1);
    form.querySelector("[data-occupancy-count]").textContent = hasOthers
        ? 1 + section.querySelector("[data-people]").childElementCount : 1;
}
syncOccupantFields(document.querySelector(".request-submission-form"));
// Delegation also handles modal content replaced after server validation.
document.addEventListener("change", event => {
    if (!event.target.matches(".request-submission-form [name=occupant_group]")) return;
    syncOccupantFields(event.target.form);
});
document.addEventListener("click", event => {
    const button = event.target.closest("[data-add], [data-remove]");
    const section = button?.closest("[data-roommates]");
    if (!section) return;
    if (button.closest("form").querySelector("[name=occupant_group]:checked")?.value !== "roommates") return;
    const people = section.querySelector("[data-people]");
    const total = section.querySelector("[name=mates-TOTAL_FORMS]");
    const max = Number(section.dataset.limit);
    const count = people.childElementCount;
    if (button.hasAttribute("data-add") && count < max) {
        const html = section.querySelector("template").innerHTML.replaceAll("__prefix__", count);
        people.insertAdjacentHTML("beforeend", html);
        const spouse = people.lastElementChild.querySelector("[name$='-relationship'] option[value='Spouse']");
        spouse.disabled = spouse.hidden = true;
        people.lastElementChild.querySelector("input").focus();
    } else if (button.hasAttribute("data-remove") && count > 1) {
        people.lastElementChild.remove();
    }
    total.value = people.childElementCount;
    button.closest("form").querySelector("[data-occupancy-count]").textContent = 1 + people.childElementCount;
    section.querySelector("[data-add]").hidden = people.childElementCount >= max;
    section.querySelector("[data-remove]").hidden = people.childElementCount <= 1;
});
