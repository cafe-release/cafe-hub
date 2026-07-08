import React from "react";

const links = [
  {
    href: "https://github.com/HuangDDU/cafe-release",
    label: "Cafe GitHub repository",
    icon: "github",
  },
  {
    href: "https://cafe-release.readthedocs.io",
    label: "Cafe documentation",
    icon: "docs",
  },
];

export function HeaderActions() {
  return (
    <nav className="header-actions" aria-label="Project links">
      {links.map((link) => (
        <a key={link.href} className="icon-link" href={link.href} target="_blank" rel="noreferrer" title={link.label}>
          <Icon name={link.icon} />
          <span className="sr-only">{link.label}</span>
        </a>
      ))}
    </nav>
  );
}

function Icon({ name }) {
  if (name === "github") {
    return (
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <path d="M12 2C6.48 2 2 6.58 2 12.24c0 4.52 2.87 8.35 6.84 9.71.5.09.68-.22.68-.49v-1.72c-2.78.62-3.37-1.37-3.37-1.37-.45-1.18-1.11-1.49-1.11-1.49-.91-.64.07-.63.07-.63 1 .07 1.53 1.06 1.53 1.06.9 1.56 2.35 1.11 2.92.85.09-.66.35-1.11.63-1.36-2.22-.26-4.56-1.14-4.56-5.07 0-1.12.39-2.03 1.03-2.75-.1-.26-.45-1.3.1-2.71 0 0 .84-.27 2.75 1.05A9.3 9.3 0 0 1 12 6.98c.85 0 1.7.12 2.5.35 1.9-1.32 2.74-1.05 2.74-1.05.55 1.41.2 2.45.1 2.71.64.72 1.03 1.63 1.03 2.75 0 3.94-2.34 4.8-4.57 5.06.36.32.68.95.68 1.92v2.84c0 .27.18.59.69.49A10.14 10.14 0 0 0 22 12.24C22 6.58 17.52 2 12 2Z" />
      </svg>
    );
  }
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <path d="M6 3h10l4 4v14H6a2 2 0 0 1-2-2V5c0-1.1.9-2 2-2Zm9 1.5V8h3.5L15 4.5ZM7 12h10v-1.5H7V12Zm0 3.5h10V14H7v1.5Zm0 3.5h7v-1.5H7V19Z" />
    </svg>
  );
}
