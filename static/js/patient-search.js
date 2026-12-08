const patientSearch = document.getElementById("patient-search");

document.addEventListener("keydown", (event) => {
  if (event.key !== "/" || event.defaultPrevented || event.isComposing ||
      event.ctrlKey || event.metaKey || event.altKey) {
    return;
  }

  const target = event.target;
  if (target instanceof Element &&
      (target.closest("input, textarea, select") || target.isContentEditable)) {
    return;
  }

  event.preventDefault();
  patientSearch.focus();
});
