const jsonHeaders = {
  "Content-Type": "application/json",
};

async function callApi(path, options = {}) {
  const response = await fetch(`/api/v1${path}`, {
    credentials: "same-origin",
    ...options,
  });
  const payload = await response.json();

  if (!response.ok) {
    throw new Error(payload.error || "request_failed");
  }

  return payload;
}

function createCell(value) {
  const cell = document.createElement("td");
  cell.textContent = value;
  return cell;
}

function createCaseRow(record) {
  const row = document.createElement("tr");
  const identifierCell = document.createElement("td");
  const identifier = document.createElement("strong");
  const channel = document.createElement("small");

  identifier.textContent = record.case_ref;
  channel.textContent = record.channel;
  identifierCell.append(identifier, channel);

  const statusCell = document.createElement("td");
  const status = document.createElement("span");
  status.className = "case-status";
  status.textContent = record.state;
  statusCell.append(status);

  row.append(
    identifierCell,
    createCell(record.counterparty),
    createCell(record.net_position),
    statusCell,
  );

  return row;
}

function createExportItem(item) {
  const container = document.createElement("div");
  const description = document.createElement("div");
  const name = document.createElement("strong");
  const details = document.createElement("small");
  const link = document.createElement("a");

  container.className = "export-item";
  name.textContent = item.name;
  details.textContent = `${item.path} · ${item.format}`;
  description.append(name, details);

  link.href = `/api/v1/exports/download?path=${encodeURIComponent(item.path)}`;
  link.textContent = "Получить ↓";
  container.append(description, link);

  return container;
}

async function openSession() {
  await callApi("/auth/guest", { method: "POST" });

  const [reconciliations, exports] = await Promise.all([
    callApi("/reconciliations"),
    callApi("/exports"),
  ]);

  const casesBody = document.querySelector("#cases-body");
  const exportsList = document.querySelector("#exports-list");

  casesBody.replaceChildren(
    ...reconciliations.cases.map(createCaseRow),
  );
  exportsList.replaceChildren(
    ...exports.items.map(createExportItem),
  );

  const currentCase = reconciliations.cases[0];
  document.querySelector("#case-ref").value = currentCase.case_ref;
  document.querySelector("#receipt-ref").value = currentCase.receipt_ref;
}

async function submitAttestation(event) {
  event.preventDefault();

  const result = document.querySelector("#attest-response");
  const button = document.querySelector("#attest-button");
  const caseRef = document.querySelector("#case-ref").value;
  const receiptRef = document.querySelector("#receipt-ref").value;

  button.disabled = true;
  result.textContent = "Выполняется проверка записи…";

  try {
    const draft = await callApi("/attestations/draft", {
      method: "POST",
      headers: jsonHeaders,
      body: JSON.stringify({
        case_ref: caseRef,
        receipt_ref: receiptRef,
      }),
    });

    const dispatched = await callApi("/attestations/dispatch", {
      method: "POST",
      headers: jsonHeaders,
      body: JSON.stringify({
        attestation: draft.attestation,
        signature: draft.signature,
      }),
    });

    result.textContent = (
      `Аттестация принята. ${dispatched.case_ref}`
      + ` · ${dispatched.dispatch_state}`
    );
  } catch (error) {
    result.textContent = `Не удалось завершить проверку: ${error.message}`;
  } finally {
    button.disabled = false;
  }
}

document.querySelector("#attest-form").addEventListener(
  "submit",
  submitAttestation,
);

openSession().catch((error) => {
  const casesBody = document.querySelector("#cases-body");
  const row = document.createElement("tr");
  const cell = createCell(`Ошибка подключения: ${error.message}`);
  cell.colSpan = 4;
  row.append(cell);
  casesBody.replaceChildren(row);
});
