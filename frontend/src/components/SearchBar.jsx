import React from "react";

export function SearchBar({ count, query, onQueryChange }) {
  return (
    <section className="toolbar">
      <input
        type="search"
        placeholder="Search datasets"
        value={query}
        onChange={(event) => onQueryChange(event.target.value)}
      />
      <span>{count} datasets</span>
    </section>
  );
}
