import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { App } from "./App";
import "./beui.css";
import "./demo.css";
import type { DemoData } from "./types";

// Data is embedded by Python as JSON text; nothing is fetched.
const source = document.getElementById("demo-data");
const root = document.getElementById("app");
if (source && root) {
  const data = JSON.parse(source.textContent ?? "{}") as DemoData;
  createRoot(root).render(
    <StrictMode>
      <App data={data} />
    </StrictMode>,
  );
}
