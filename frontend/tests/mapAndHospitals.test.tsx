import { describe, expect, it } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import LiveOperationsMap from "../src/screens/LiveOperationsMap";
import HospitalNetwork from "../src/screens/HospitalNetwork";
import { DEMO_FIXTURE } from "../src/data/fixtures";

describe("Live Operations Map", () => {
  it("renders schematic map, legend, zoom controls and details", () => {
    render(<MemoryRouter><LiveOperationsMap run={DEMO_FIXTURE} /></MemoryRouter>);
    expect(screen.getByLabelText(/zoom in/i)).toBeTruthy();
    expect(screen.getByLabelText(/zoom out/i)).toBeTruthy();
    expect(screen.getByLabelText(/reset view/i)).toBeTruthy();
    expect(screen.getByText(/Hospital — Normal/)).toBeTruthy();
    expect(screen.getAllByText(/end-of-run position/i).length).toBeGreaterThan(0);
    expect(screen.getByText(/Synthetic coordinates — not a geographic map/)).toBeTruthy();
    // details default to first hospital
    expect(screen.getAllByText(/Nile Emergency Center/).length).toBeGreaterThan(0);
  });

  it("selecting a hospital marker updates the details panel", () => {
    render(<MemoryRouter><LiveOperationsMap run={DEMO_FIXTURE} /></MemoryRouter>);
    const marker = screen.getByRole("button", { name: /Oasis Trauma Hospital/ });
    fireEvent.click(marker);
    expect(screen.getAllByText(/Oasis Trauma Hospital/).length).toBeGreaterThan(0);
    expect(screen.getByText(/Treatment queue/)).toBeTruthy();
  });
});

describe("Hospital Network", () => {
  it("renders one card per configured hospital and the tabs", () => {
    render(
      <MemoryRouter initialEntries={["/hospitals"]}>
        <HospitalNetwork run={DEMO_FIXTURE} />
      </MemoryRouter>,
    );
    expect(screen.getAllByText(/Delta Community Hospital/).length).toBeGreaterThan(0);
    expect(screen.getByRole("tab", { name: "Queue Length" })).toBeTruthy();
    const utilTab = screen.getByRole("tab", { name: "Hospital Utilization" });
    fireEvent.click(utilTab);
    expect(utilTab.getAttribute("aria-selected")).toBe("true");
  });

  it("never uses beds or invented OK/Low inventory rules", () => {
    const { container } = render(
      <MemoryRouter initialEntries={["/hospitals"]}>
        <HospitalNetwork run={DEMO_FIXTURE} />
      </MemoryRouter>,
    );
    expect(container.textContent).not.toMatch(/\bbeds?\b/i);
    expect(container.textContent).not.toMatch(/Inventory status\s*OK/);
    expect(container.textContent).toMatch(/In Stock|Shortage Recorded/);
  });
});
