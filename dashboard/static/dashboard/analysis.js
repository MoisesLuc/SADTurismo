const yearSelect = document.getElementById("analysis-year");

if (yearSelect) {
  yearSelect.addEventListener("change", () => {
    yearSelect.form.requestSubmit();
  });
}
