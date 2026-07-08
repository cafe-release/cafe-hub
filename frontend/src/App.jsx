import React, { useEffect, useMemo, useState } from "react";
import { createRoot } from "react-dom/client";
import { fetchDatasets, launchDataset } from "./api";
import { HeaderActions } from "./components/HeaderActions";
import { SearchBar } from "./components/SearchBar";
import { DatasetList } from "./components/DatasetList";

function App() {
  const [datasets, setDatasets] = useState([]);
  const [query, setQuery] = useState("");
  const [launchingId, setLaunchingId] = useState("");

  useEffect(() => {
    fetchDatasets().then(setDatasets).catch((error) => alert(error.message));
  }, []);

  const filteredDatasets = useMemo(() => {
    const needle = query.trim().toLowerCase();
    if (!needle) return datasets;
    return datasets.filter((dataset) =>
      [dataset.name, dataset.category, dataset.description].join(" ").toLowerCase().includes(needle)
    );
  }, [datasets, query]);

  async function handleLaunch(id) {
    setLaunchingId(id);
    try {
      const payload = await launchDataset(id);
      window.location.href = payload.viewUrl;
    } catch (error) {
      alert(error.message);
    } finally {
      setLaunchingId("");
    }
  }

  return (
    <>
      <header className="topbar">
        <div>
          <h1>cafe-hub</h1>
          <p>Local single-cell dataset hub</p>
        </div>
        <HeaderActions />
      </header>
      <main>
        <SearchBar count={filteredDatasets.length} query={query} onQueryChange={setQuery} />
        <DatasetList datasets={filteredDatasets} launchingId={launchingId} onLaunch={handleLaunch} />
      </main>
    </>
  );
}

createRoot(document.getElementById("root")).render(<App />);
