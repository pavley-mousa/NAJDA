import { describe, expect, it } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import SimulationResults from "../src/screens/SimulationResults";
import { DEMO_FIXTURE } from "../src/data/fixtures";

describe("Simulation & Results form (Task 12B local only)", () => {
  it("exposes only approved fields and the three strategies", () => {
    render(<SimulationResults run={DEMO_FIXTURE} />);
    expect(screen.getByLabelText(/random seed/i)).toBeTruthy();
    expect(screen.getByLabelText("Patient Count")).toBeTruthy();
    expect(screen.getByLabelText("Ambulance Fleet Size")).toBeTruthy();
    expect(screen.getByLabelText(/simulation horizon/i)).toBeTruthy();
    const radios = screen.getAllByRole("radio") as HTMLInputElement[];
    expect(radios.map((r) => r.value)).toEqual(["nearest_eligible", "least_loaded", "nearest_capable"]);
    expect(radios[0].checked).toBe(true);
    expect(screen.queryByText(/incident volume/i)).toBeNull();
    expect(screen.queryByText(/hospital capacity/i)).toBeNull();
  });

  it("valid run click shows pending-integration notice and never claims success", () => {
    const { container } = render(<SimulationResults run={DEMO_FIXTURE} />);
    fireEvent.click(screen.getByRole("button", { name: /run simulation/i }));
    expect(screen.getByText(/Backend integration pending/)).toBeTruthy();
    expect(container.textContent).not.toMatch(/completed successfully/i);
    expect(container.textContent).not.toMatch(/simulation running/i);
  });

  it("invalid input disables Run and shows field + summary errors", () => {
    render(<SimulationResults run={DEMO_FIXTURE} />);
    const patients = screen.getByLabelText("Patient Count") as HTMLInputElement;
    fireEvent.change(patients, { target: { value: "0" } });
    const runBtn = screen.getByRole("button", { name: /run simulation/i }) as HTMLButtonElement;
    expect(runBtn.disabled).toBe(true);
    expect(screen.getAllByText(/Patient count must be at least 1/).length).toBeGreaterThan(0);
  });

  it("horizon preset sets minutes", () => {
    render(<SimulationResults run={DEMO_FIXTURE} />);
    fireEvent.click(screen.getByRole("button", { name: "240 min" }));
    const horizon = screen.getByLabelText(/simulation horizon/i) as HTMLInputElement;
    // the custom-minutes input is the second horizon-labelled control
    const inputs = screen.getAllByLabelText(/simulation horizon/i) as HTMLInputElement[];
    expect(Number(horizon.value || inputs[inputs.length - 1].value)).toBe(240);
  });
});
