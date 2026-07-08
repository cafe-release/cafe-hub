export async function fetchDatasets() {
  const response = await fetch("/api/datasets");
  if (!response.ok) throw new Error("Failed to load datasets");
  const payload = await response.json();
  return payload.datasets || [];
}

export async function launchDataset(id) {
  const response = await fetch(`/api/datasets/${encodeURIComponent(id)}/launch`, { method: "POST" });
  const payload = await response.json();
  if (!response.ok) {
    // Surface backend launch diagnostics such as missing cellxgene or readiness timeouts.
    throw new Error(payload.message || payload.error || "Viewer launch failed");
  }
  return payload;
}
