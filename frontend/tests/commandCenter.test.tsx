import { describe, expect, it } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import CommandCenter from "../src/screens/CommandCenter";
import { DEMO_FIXTURE } from "../src/data/fixtures";

describe("Command Center (demo fixture)", () => {
  it("renders KPIs, priority mix, stage waits and outcome from the fixture", () => {
    render(<CommandCenter run={DEMO_FIXTURE} />);
    expect(screen.getByText("Patients in Transit")).toBeTruthy();
    // fixture: generated 36, completed 18
    expect(screen.getAllByText("36").length).toBeGreaterThan(0);
    expect(screen.getByText("Patient Priority Mix")).toBeTruthy();
    expect(screen.getByText("Critical")).toBeTruthy();
    expect(screen.getByText("Mean Waiting Time by Stage")).toBeTruthy();
    expect(screen.getByText("Triage Wait")).toBeTruthy();
    expect(screen.getByText("Treatment Wait")).toBeTruthy();
    // mean ambulance waiting time must never appear
    expect(screen.queryByText(/ambulance wait/i)).toBeNull();
    expect(screen.getByText("Run Outcome")).toBeTruthy();
  });

  it("event drawer opens, supports Escape, and restores focus", () => {
    render(<CommandCenter run={DEMO_FIXTURE} />);
    const trigger = screen.getByRole("button", { name: /view all/i });
    fireEvent.click(trigger);
    const dialog = screen.getByRole("dialog", { name: /all simulation events/i });
    expect(dialog).toBeTruthy();
    expect(screen.getByLabelText("Close event feed")).toBeTruthy();
    fireEvent.keyDown(dialog, { key: "Escape" });
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(document.activeElement).toBe(trigger);
  });

  it("pre-run state shows dashes, not zeros", () => {
    render(<CommandCenter run={null} />);
    expect(screen.getAllByText("—").length).toBeGreaterThanOrEqual(4);
    expect(screen.getAllByText("No simulation run yet").length).toBeGreaterThan(0);
  });
});
