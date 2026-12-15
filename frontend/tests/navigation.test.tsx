import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import App from "../src/App";

function renderAt(path: string) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <App />
    </MemoryRouter>,
  );
}

describe("five-page navigation", () => {
  it("sidebar contains exactly the five approved destinations in order", () => {
    renderAt("/command-center");
    const labels = screen.getAllByRole("link").map((a) => a.getAttribute("aria-label"));
    expect(labels).toEqual([
      "Command Center",
      "Live Operations Map",
      "Hospital Network",
      "Simulation & Results",
      "About",
    ]);
  });

  it.each([
    ["/command-center", "Command Center"],
    ["/live-map", "Live Operations Map"],
    ["/hospitals", "Hospital Network"],
    ["/simulation", "Simulation & Results"],
    ["/about", "About NAJDA"],
  ])("renders %s", (path, heading) => {
    renderAt(path);
    expect(screen.getByRole("heading", { level: 1, name: heading })).toBeTruthy();
    expect(screen.getByText(/Academic simulation using synthetic data/)).toBeTruthy();
    expect(screen.getAllByText(/DEMO/).length).toBeGreaterThan(0);
  });
});
