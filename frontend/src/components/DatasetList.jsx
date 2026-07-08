import React from "react";
import { DatasetCard } from "./DatasetCard";

export function DatasetList({ datasets, launchingId, onLaunch }) {
  return (
    <section className="dataset-list" aria-live="polite">
      {datasets.map((dataset) => (
        <DatasetCard
          key={dataset.id}
          dataset={dataset}
          isLaunching={launchingId === dataset.id}
          onLaunch={() => onLaunch(dataset.id)}
        />
      ))}
    </section>
  );
}
