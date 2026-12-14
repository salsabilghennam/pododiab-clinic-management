// Petits comportements d'interface. Tout fonctionne aussi sans JavaScript :
// ce fichier ne fait qu'améliorer la saisie.
(function () {
  "use strict";

  // Touche « / » : place le curseur dans la recherche (celle de la page si
  // elle existe, sinon celle de la barre du haut).
  document.addEventListener("keydown", function (e) {
    if (e.key !== "/" || e.ctrlKey || e.metaKey || e.altKey) return;
    var tag = (document.activeElement && document.activeElement.tagName) || "";
    if (/INPUT|TEXTAREA|SELECT/.test(tag) || document.activeElement.isContentEditable) return;
    var fields = document.querySelectorAll("[data-shortcut='/']");
    var target = fields[fields.length - 1];
    if (!target || target.offsetParent === null) target = fields[0];
    if (target) {
      e.preventDefault();
      target.focus();
      target.select();
    }
  });

  // Lignes du tableau cliquables.
  document.querySelectorAll("tr[data-href]").forEach(function (row) {
    row.addEventListener("click", function (e) {
      if (e.target.closest("a")) return;
      window.location = row.dataset.href;
    });
  });

  // Notifications : fermeture manuelle, sinon disparition après 6 s.
  document.querySelectorAll(".toast").forEach(function (toast) {
    function close() {
      toast.classList.add("hide");
      setTimeout(function () { toast.remove(); }, 250);
    }
    toast.querySelector("[data-dismiss]").addEventListener("click", close);
    if (toast.hasAttribute("data-autohide")) setTimeout(close, 6000);
  });

  // Bouton « Imprimer » du dossier.
  document.querySelectorAll("[data-print]").forEach(function (btn) {
    btn.addEventListener("click", function () { window.print(); });
  });

  // Résumé médical : lecture seule jusqu'au clic, puis édition sur place.
  var summaryForm = document.querySelector("[data-summary]");
  if (summaryForm) {
    var area = summaryForm.querySelector("textarea");
    var editBtn = summaryForm.querySelector("[data-summary-edit]");
    var dirty = summaryForm.querySelector("[data-summary-dirty]");
    var idle = summaryForm.querySelector("[data-summary-idle]");
    var editing = summaryForm.querySelector("[data-summary-editing]");
    var saved = area.value;
    var startEdit = function () {
      if (!editBtn || !area.readOnly) return;
      area.readOnly = false;
      editBtn.hidden = true;
      idle.hidden = true;
      editing.hidden = false;
      area.focus();
      area.setSelectionRange(area.value.length, area.value.length);
    };
    var stopEdit = function () {
      area.value = saved;
      area.readOnly = true;
      editBtn.hidden = false;
      dirty.hidden = true;
      idle.hidden = false;
      editing.hidden = true;
    };
    if (editBtn) {
      editBtn.addEventListener("click", startEdit);
      area.addEventListener("click", startEdit);
      summaryForm.querySelector("[data-summary-cancel]").addEventListener("click", stopEdit);
      area.addEventListener("input", function () {
        dirty.hidden = area.value === saved;
      });
      area.addEventListener("keydown", function (e) {
        if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) {
          e.preventDefault();
          summaryForm.requestSubmit();
        } else if (e.key === "Escape") {
          stopEdit();
        }
      });
    }
  }

  var form = document.querySelector("[data-patient-form]");
  if (!form) return;

  var summary = form.querySelector("[data-error-summary]");
  if (summary) summary.focus();

  // Âge calculé sous la date de naissance.
  var dob = form.querySelector("input[name='date_of_birth']");
  var ageHelp = form.querySelector("[data-role='age']");
  function updateAge() {
    if (!dob || !ageHelp) return;
    var m = /^(\d{2})[\/.-](\d{2})[\/.-](\d{4})$/.exec(dob.value.trim());
    if (!m) { ageHelp.textContent = "Format JJ/MM/AAAA."; return; }
    var born = new Date(+m[3], +m[2] - 1, +m[1]);
    var now = new Date();
    if (born.getDate() !== +m[1] || born > now) { ageHelp.textContent = "Format JJ/MM/AAAA."; return; }
    var age = now.getFullYear() - born.getFullYear();
    if (now.getMonth() < born.getMonth() ||
        (now.getMonth() === born.getMonth() && now.getDate() < born.getDate())) age--;
    ageHelp.textContent = "Âge calculé : " + age + " an" + (age > 1 ? "s" : "");
  }
  if (dob) {
    // Ajoute les « / » au fil de la frappe : 12041992 -> 12/04/1992.
    dob.addEventListener("input", function (e) {
      if (e.inputType && e.inputType.indexOf("delete") === 0) { updateAge(); return; }
      var d = dob.value.replace(/\D/g, "").slice(0, 8);
      var out = d.slice(0, 2);
      if (d.length > 2) out += "/" + d.slice(2, 4);
      if (d.length > 4) out += "/" + d.slice(4);
      dob.value = out;
      updateAge();
    });
  }

  // Doublon de téléphone : avertissement non bloquant pendant la saisie.
  var phone = form.querySelector("input[name='phone']");
  var dup = form.querySelector("[data-dup]");
  var timer = null;
  var lastChecked = null;
  function checkPhone() {
    var digits = phone.value.replace(/\D/g, "");
    if (digits.length !== 10) { dup.hidden = true; lastChecked = null; return; }
    if (digits === lastChecked) return;
    lastChecked = digits;
    var url = new URL(form.dataset.phoneCheckUrl, window.location.origin);
    url.searchParams.set("phone", digits);
    if (form.dataset.exclude) url.searchParams.set("exclude", form.dataset.exclude);
    fetch(url, { headers: { Accept: "application/json" }, credentials: "same-origin" })
      .then(function (r) { return r.ok ? r.json() : { duplicate: null }; })
      .then(function (data) {
        if (digits !== phone.value.replace(/\D/g, "")) return;
        var d = data.duplicate;
        if (!d) { dup.hidden = true; return; }
        dup.querySelector("[data-dup-name]").textContent = d.name;
        dup.querySelector("[data-dup-ref]").textContent = d.reference;
        dup.querySelector("[data-dup-link]").href = d.url;
        dup.hidden = false;
      })
      .catch(function () { /* l'avertissement est un confort, pas un blocage */ });
  }
  if (phone && dup) {
    phone.addEventListener("input", function () {
      clearTimeout(timer);
      timer = setTimeout(checkPhone, 300);
    });
    phone.addEventListener("blur", function () {
      // 0550123456 -> 0550 12 34 56, comme à l'enregistrement.
      var d = phone.value.replace(/\D/g, "");
      if (d.length === 10 && d.charAt(0) === "0") {
        phone.value = d.slice(0, 4) + " " + d.slice(4, 6) + " " + d.slice(6, 8) + " " + d.slice(8);
      }
      checkPhone();
    });
  }

  // Retour arrière après un envoi : le navigateur peut restaurer la page figée.
  window.addEventListener("pageshow", function (e) {
    if (!e.persisted) return;
    var btn = form.querySelector("[data-submit]");
    btn.removeAttribute("aria-busy");
    if (btn.dataset.idleHtml) btn.innerHTML = btn.dataset.idleHtml;
    form.querySelectorAll("input.input, textarea.input").forEach(function (el) {
      el.readOnly = false;
    });
  });

  // État « Enregistrement… » : champs figés, bouton occupé, pas de double envoi.
  form.addEventListener("submit", function (e) {
    var btn = form.querySelector("[data-submit]");
    if (btn.getAttribute("aria-busy") === "true") { e.preventDefault(); return; }
    btn.dataset.idleHtml = btn.innerHTML;
    btn.setAttribute("aria-busy", "true");
    btn.querySelector("span").textContent = btn.dataset.busyLabel;
    var svg = btn.querySelector("svg");
    if (svg) svg.innerHTML = '<path d="M21 12a9 9 0 1 1-6.2-8.6"/>';
    form.querySelectorAll("input.input, textarea.input").forEach(function (el) {
      el.readOnly = true;
    });
  });
})();
