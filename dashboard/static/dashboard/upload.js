(() => {
  const dialog = document.getElementById("upload-dialog");
  const openButton = document.getElementById("open-upload");
  const closeButton = document.getElementById("close-upload");
  const cancelButton = document.getElementById("cancel-upload");
  const cancelReplaceButton = document.getElementById("cancel-replace");
  const chooseFileButton = document.getElementById("choose-file");
  const fileInput = document.getElementById("csv-file");
  const selectedFileLabel = document.getElementById("selected-file");
  const uploadForm = document.getElementById("upload-form");
  const submitButton = document.getElementById("submit-upload");
  const confirmReplaceButton = document.getElementById("confirm-replace");
  const finishButton = document.getElementById("finish-upload");
  const selectStage = document.getElementById("select-stage");
  const replaceStage = document.getElementById("replace-stage");
  const successStage = document.getElementById("success-stage");
  const replaceMessage = document.getElementById("replace-message");
  const successMessage = document.getElementById("success-message");
  const statusMessage = document.getElementById("upload-status");
  let selectedFile = null;

  function showStage(activeStage) {
    [selectStage, replaceStage, successStage].forEach((stage) => {
      stage.hidden = stage !== activeStage;
    });
  }

  function setStatus(message, isError) {
    statusMessage.textContent = message;
    statusMessage.classList.toggle("is-error", isError);
  }

  function resetDialog() {
    uploadForm.reset();
    selectedFile = null;
    selectedFileLabel.textContent = "Nenhum arquivo selecionado";
    submitButton.disabled = true;
    confirmReplaceButton.disabled = false;
    setStatus("", false);
    showStage(selectStage);
  }

  async function sendUpload(replaceExisting) {
    const activeButton = replaceExisting ? confirmReplaceButton : submitButton;
    activeButton.disabled = true;
    setStatus("", false);

    const formData = new FormData(uploadForm);
    formData.set("file", selectedFile);
    formData.set("replace", replaceExisting ? "true" : "false");

    try {
      const response = await fetch(uploadForm.action, {
        method: "POST",
        headers: {
          "X-CSRFToken": formData.get("csrfmiddlewaretoken"),
        },
        body: formData,
      });
      const responseBody = await response.text();
      let result;
      try {
        result = JSON.parse(responseBody);
      } catch {
        throw new Error(
          `Resposta inesperada do servidor (HTTP ${response.status}).`,
        );
      }

      if (result.duplicate) {
        replaceMessage.textContent =
          `Já existe um relatório cadastrado para ${result.year}. ` +
          "Deseja substituí-lo pelo arquivo selecionado?";
        showStage(replaceStage);
        return;
      }

      if (!response.ok) {
        throw new Error(result.error || "Não foi possível enviar o arquivo.");
      }

      successMessage.textContent = result.replaced
        ? `O relatório de ${result.year} foi substituído.`
        : `O relatório de ${result.year} foi enviado.`;
      showStage(successStage);
    } catch (error) {
      setStatus(error.message, true);
    } finally {
      submitButton.disabled = !selectedFile;
      confirmReplaceButton.disabled = false;
    }
  }

  openButton.addEventListener("click", () => dialog.showModal());
  closeButton.addEventListener("click", () => dialog.close());
  cancelButton.addEventListener("click", () => dialog.close());
  finishButton.addEventListener("click", () => dialog.close());
  chooseFileButton.addEventListener("click", () => fileInput.click());
  cancelReplaceButton.addEventListener("click", () => {
    setStatus("", false);
    showStage(selectStage);
  });
  confirmReplaceButton.addEventListener("click", () => sendUpload(true));
  fileInput.addEventListener("change", () => {
    selectedFile = fileInput.files[0] || null;
    selectedFileLabel.textContent = selectedFile
      ? selectedFile.name
      : "Nenhum arquivo selecionado";
    submitButton.disabled = !selectedFile;
    setStatus("", false);
    showStage(selectStage);
  });
  uploadForm.addEventListener("submit", (event) => {
    event.preventDefault();
    if (selectedFile) {
      sendUpload(false);
    }
  });
  dialog.addEventListener("close", resetDialog);
})();
