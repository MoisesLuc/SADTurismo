const comparisonMode = document.getElementById("comparison-mode");
const annualFields = document.getElementById("annual-fields");
const monthlyFields = document.getElementById("monthly-fields");

function updateComparisonFields() {
  const mode = comparisonMode.value;
  annualFields.hidden = mode !== "annual";
  monthlyFields.hidden = mode !== "monthly";

  for (const field of annualFields.querySelectorAll("select")) {
    field.disabled = mode !== "annual";
  }
  for (const field of monthlyFields.querySelectorAll("select")) {
    field.disabled = mode !== "monthly";
  }
}

if (comparisonMode) {
  comparisonMode.addEventListener("change", updateComparisonFields);
  updateComparisonFields();
}
