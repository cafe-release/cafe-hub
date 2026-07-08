import React from "react";

export function DatasetCard({ dataset, isLaunching, onLaunch }) {
  const actionText = isLaunching ? "Launching" : dataset.status === "running" ? "Open" : "Launch";
  return (
    <article className="dataset-row">
      {dataset.preview_url ? (
        <img className="preview" src={dataset.preview_url} alt={`${dataset.name} preview`} />
      ) : (
        <div className="preview placeholder">No preview</div>
      )}
      <div className="dataset-details">
        <h2>{dataset.name}</h2>
        <p>{dataset.description || dataset.file_path}</p>
        <div className="meta">
          <span>{dataset.category}</span>
          <span>cells: {dataset.cell_num ?? "unknown"}</span>
          <span>genes: {dataset.gene_num ?? "unknown"}</span>
          <span className={`status ${dataset.status}`}>{dataset.status}</span>
        </div>
      </div>
      <button type="button" disabled={isLaunching} onClick={onLaunch}>
        {actionText}
      </button>
    </article>
  );
}
