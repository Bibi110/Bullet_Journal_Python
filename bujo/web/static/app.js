// Comportements de l'interface. Tout fonctionne sans ce script ; il
// ajoute seulement du confort : menus d'actions repliables, raccourci
// clavier, fermeture des messages.

// Ouvre ou ferme le panneau d'actions d'une entrée. Un seul panneau est
// ouvert à la fois.
function setPanel(button, open) {
  const panel = document.getElementById(button.getAttribute("aria-controls"));
  button.setAttribute("aria-expanded", String(open));
  button.closest(".entry").classList.toggle("is-open", open);
  panel.hidden = !open;
}

function closePanels(except) {
  document.querySelectorAll("[data-toggle][aria-expanded='true']").forEach((button) => {
    if (button !== except) setPanel(button, false);
  });
}

document.addEventListener("click", (event) => {
  // Cliquer sur le texte d'une entrée ouvre son menu, comme le bouton ···
  // (les liens, boutons et champs de la ligne gardent leur propre rôle).
  const body = event.target.closest(".entry-body");
  if (body && !event.target.closest("a, button, input, select, label, summary")) {
    const rowToggle = body.closest(".entry").querySelector("[data-toggle]");
    if (rowToggle) {
      const open = rowToggle.getAttribute("aria-expanded") !== "true";
      closePanels(rowToggle);
      setPanel(rowToggle, open);
      return;
    }
  }
  const toggle = event.target.closest("[data-toggle]");
  if (toggle) {
    const open = toggle.getAttribute("aria-expanded") !== "true";
    closePanels(toggle);
    setPanel(toggle, open);
    return;
  }
  // Suppression : une confirmation évite de perdre une entrée sur un
  // clic de trop.
  const confirmButton = event.target.closest("[data-confirm]");
  if (confirmButton && !window.confirm(confirmButton.dataset.confirm)) {
    event.preventDefault();
    return;
  }
  const close = event.target.closest(".toast-close");
  if (close) close.closest(".toast").remove();
});

document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") {
    closePanels(null);
    document.querySelectorAll(".composer.is-open").forEach(closeComposer);
    return;
  }
  // « n » ou « / » place le curseur dans la ligne d'ajout, sauf pendant
  // une saisie.
  const typing = event.target.closest("input, textarea, select, [contenteditable]");
  if (typing || event.ctrlKey || event.metaKey || event.altKey) return;
  if (event.key === "n" || event.key === "/") {
    const input = document.querySelector("[data-composer]");
    if (input) {
      event.preventDefault();
      input.focus();
    }
  }
});

// Ligne d'ajout : ses réglages s'ouvrent quand on y entre et restent
// ouverts tant qu'on travaille dedans. Elle se replie seulement quand on
// clique ailleurs (ou qu'on quitte au clavier) alors que le texte est vide.
function closeComposer(composer) {
  const input = composer.querySelector("[data-composer]");
  if (input && input.value.trim()) return;
  composer.classList.remove("is-open");
}

document.addEventListener("focusin", (event) => {
  const composer = event.target.closest(".composer");
  if (composer) composer.classList.add("is-open");
});

document.addEventListener("pointerdown", (event) => {
  document.querySelectorAll(".composer.is-open").forEach((composer) => {
    if (!composer.contains(event.target)) closeComposer(composer);
  });
});

document.addEventListener("focusout", (event) => {
  const composer = event.target.closest(".composer");
  // Sans destination (clic dans une zone non focusable du formulaire),
  // c'est le clic qui décide : voir « pointerdown » ci-dessus.
  if (!composer || !event.relatedTarget) return;
  if (!composer.contains(event.relatedTarget)) closeComposer(composer);
});

// Saisie rapide : mêmes règles que bujo/quick.py, appliquées pendant la
// frappe pour montrer ce qui sera compris avant l'envoi. Le serveur reste
// seul juge : ce script ne fait qu'annoncer et cocher le bon type.
const KIND_PREFIXES = { "•": "task", ".": "task", "-": "note", "–": "note", o: "event", O: "event", "○": "event" };
const SIGNIFIER_PREFIXES = { "*": "priorité", "!": "idée" };
const KIND_LABELS = { task: "Tâche", event: "Événement", note: "Note" };

function readQuickEntry(text) {
  let rest = text.trimStart();
  let signifier = null;
  let kind = null;
  let time = null;
  if (rest.length > 1 && SIGNIFIER_PREFIXES[rest[0]] && rest[1] === " ") {
    signifier = SIGNIFIER_PREFIXES[rest[0]];
    rest = rest.slice(2).trimStart();
  }
  if (rest.length > 1 && KIND_PREFIXES[rest[0]] && rest[1] === " ") {
    kind = KIND_PREFIXES[rest[0]];
    rest = rest.slice(2).trimStart();
  }
  const match = kind === "event" ? rest.match(/^(\d{1,2})[:hH](\d{2})(?:\s|$)/) : null;
  if (match && Number(match[1]) < 24 && Number(match[2]) < 60) {
    time = `${match[1].padStart(2, "0")}:${match[2]}`;
  }
  return { kind, signifier, time };
}

document.addEventListener("input", (event) => {
  const input = event.target.closest("[data-composer]");
  const form = input && input.closest(".composer");
  // Taper rouvre toujours les réglages, même après un Échap sans clic.
  if (form) form.classList.add("is-open");
  const detect = form && form.querySelector("[data-detect]");
  if (!detect) return;
  const quick = readQuickEntry(input.value);
  const parts = [];
  if (quick.kind) parts.push(KIND_LABELS[quick.kind] + (quick.time ? ` à ${quick.time}` : ""));
  if (quick.signifier) parts.push(quick.signifier);
  detect.hidden = parts.length === 0;
  detect.textContent = parts.length ? `Reconnu : ${parts.join(", ")}` : "";
  if (quick.kind) {
    const radio = form.querySelector(`input[name="type"][value="${quick.kind}"]`);
    if (radio) radio.checked = true;
  }
  if (quick.signifier) {
    const value = quick.signifier === "priorité" ? "PRIORITY" : "INSPIRATION";
    const chip = form.querySelector(`input[name="signifier"][value="${value}"]`);
    if (chip) chip.checked = true;
  }
  const timeField = form.querySelector('input[name="time"]');
  if (quick.time && timeField) timeField.value = quick.time;
});

// Sur petit écran, la liste des tâches restées ouvertes démarre repliée :
// le bouton « Tout reporter » suffit le plus souvent, et la journée reste
// visible.
if (window.matchMedia("(max-width: 61.99rem)").matches) {
  document.querySelectorAll(".review-more[open]").forEach((details) => {
    details.open = false;
  });
}

// Les messages de confirmation disparaissent d'eux-mêmes ; les erreurs
// restent jusqu'à ce qu'on les ferme.
window.setTimeout(() => {
  document.querySelectorAll(".toast:not(.toast-error)").forEach((toast) => {
    toast.classList.add("is-leaving");
    toast.addEventListener("animationend", () => toast.remove());
  });
}, 3500);
