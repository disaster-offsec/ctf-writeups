const state = {
  entries: [],
  previewReceipt: null,
  batchRef: null,
  caseRef: null,
};

const $ = (selector) => document.querySelector(selector);

function displayResponse(value) {
  $("#response-log").textContent = JSON.stringify(value, null, 2);
}

function createCell(row, text) {
  const cell = document.createElement("td");
  cell.textContent = text;
  row.appendChild(cell);
  return cell;
}

function createStateCell(row, value) {
  const cell = document.createElement("td");
  const status = document.createElement("span");
  const labels = {
    ready: "Готов",
    review: "На сверке",
    sealed: "Закрыт",
  };
  status.className = `state ${value}`;
  status.textContent = labels[value] || value;
  cell.appendChild(status);
  row.appendChild(cell);
}

function renderRegistry(entries) {
  const rows = $("#registry-rows");
  const selector = $("#batch-select");
  rows.replaceChildren();
  selector.replaceChildren();

  for (const entry of entries) {
    const row = document.createElement("tr");
    createCell(row, entry.batch_ref);
    createCell(row, entry.label);
    createCell(
      row,
      entry.channel === "partner" ? "Партнёрский" : "Внутренний",
    );
    createCell(row, entry.window_ref);
    createCell(row, String(entry.records));
    createStateCell(row, entry.state);
    rows.appendChild(row);

    if (entry.channel === "partner" && entry.state === "ready") {
      const option = document.createElement("option");
      option.value = entry.batch_ref;
      option.textContent = `${entry.batch_ref} · ${entry.label}`;
      selector.appendChild(option);
    }
  }

  const available = entries.filter(
    (item) => item.channel === "partner" && item.state === "ready",
  ).length;
  const restricted = entries.filter((item) => item.channel !== "partner").length;
  $("#metric-total").textContent = String(entries.length);
  $("#metric-public").textContent = String(available);
  $("#metric-restricted").textContent = String(restricted);
  $("#registry-count").textContent = `${entries.length} записи`;
}

async function requestJson(url, payload) {
  const response = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await response.json();
  displayResponse(data);
  if (!response.ok) {
    throw new Error(data.error?.message || `HTTP ${response.status}`);
  }
  return data;
}

async function loadRegistry() {
  try {
    const response = await fetch("/api/v3/registry");
    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`);
    }
    const data = await response.json();
    state.entries = data.entries;
    renderRegistry(data.entries);
  } catch (error) {
    displayResponse({ error: error.message });
    $("#registry-rows").textContent = "Реестр временно недоступен";
  }
}

$("#preview-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const button = $("#preview-button");
  const batchRef = $("#batch-select").value;
  const caseRef = $("#case-ref").value.trim();
  button.disabled = true;
  $("#receipt-area").hidden = true;
  $("#export-button").disabled = true;
  $("#export-status").textContent = "Ожидание квитанции…";

  try {
    const response = await requestJson("/api/v3/workbench/previews", {
      case_ref: caseRef,
      context: {
        channel: "partner_portal",
        operation: "preview",
      },
      selection: {
        batch: { ref: batchRef },
        layout: "digest",
      },
    });
    state.previewReceipt = response.attestation.receipt;
    state.batchRef = batchRef;
    state.caseRef = caseRef;
    $("#receipt-batch").textContent = batchRef;
    $("#receipt-token").textContent = state.previewReceipt;
    $("#receipt-area").hidden = false;
    $("#export-button").disabled = false;
    $("#export-status").textContent = "Квитанция получена. Контроль готов к запуску.";
  } catch (error) {
    $("#export-status").textContent = error.message;
  } finally {
    button.disabled = false;
  }
});

$("#export-button").addEventListener("click", async () => {
  const button = $("#export-button");
  button.disabled = true;
  try {
    const batch = state.entries.find((row) => row.batch_ref === state.batchRef);
    if (!batch) {
      throw new Error("Не найдена запись реестра");
    }
    $("#export-status").textContent = "Проверка контрольного профиля…";
    const control = await requestJson("/api/v3/controls/endorsements", {
      batch_ref: state.batchRef,
      case_ref: state.caseRef,
      context: {
        source: "partner_registry",
        profile: batch.control_profile,
      },
    });
    const proofs = {
      preview: state.previewReceipt,
      endorsement: control.attestation.receipt,
    };
    $("#export-status").textContent = "Согласование доказательств…";
    const release = await requestJson("/api/v3/dispatch/releases", {
      case_ref: state.caseRef,
      route: "settlement-handover",
      proofs,
    });
    $("#export-status").textContent = "Подготовка экземпляра…";
    const response = await requestJson("/api/v3/dispatch/exports", {
      batch_ref: state.batchRef,
      case_ref: state.caseRef,
      format: "handover-json",
      receipt: release.attestation.receipt,
      proofs,
    });
    $("#export-status").textContent = `${response.export_id} · Экземпляр подготовлен`;
  } catch (error) {
    $("#export-status").textContent = error.message;
  } finally {
    button.disabled = false;
  }
});

$("#copy-receipt").addEventListener("click", async () => {
  if (state.previewReceipt) {
    try {
      await navigator.clipboard.writeText(state.previewReceipt);
      $("#copy-receipt").textContent = "Скопировано";
    } catch (error) {
      $("#copy-receipt").textContent = "Копирование недоступно";
    }
  }
});

$("#clear-log").addEventListener("click", () => {
  $("#response-log").textContent = "Ожидание запроса…";
});

loadRegistry();
