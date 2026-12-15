import { describe, expect, it } from "vitest";
import { render } from "@testing-library/react";
import About from "../src/screens/About";
import { presentationStatus, inventoryStatus } from "../src/lib/hospitalStatus";
import { validateScenario, DEFAULT_FORM } from "../src/lib/validation";
import type { HospitalConfig, HospitalStats, RunKpis } from "../src/types/api";
import { DEMO_FIXTURE } from "../src/data/fixtures";

describe("About page", () => {
  it("supervisor section is first, explanation follows, team last; missing assets marked pending", () => {
    const { container } = render(<About />);
    const text = container.textContent ?? "";
    const order = [text.indexOf("Project Supervisor"), text.indexOf("What is NAJDA?"), text.indexOf("Meet Our Team")];
    expect(order[0]).toBeGreaterThan(-1);
    expect(order[0]).toBeLessThan(order[1]);
    expect(order[1]).toBeLessThan(order[2]);
    expect(text).toMatch(/Photo pending/);
    expect(text).toMatch(/Name pending/);
    expect(text).toMatch(/simulation platform that models emergency response systems/);
    expect(text).toMatch(/نجدة مشروع بيحاكي نظام الطوارئ/);
  });
});

describe("presentation status rules (display-only)", () => {
  const cfg: HospitalConfig = {
    hospital_id: "H1", name: "X", location_id: "L", x: 0, y: 0,
    supported_services: ["general"], triage_staff: 2, doctors: 2,
    treatment_spaces: 2, max_waiting: 10,
  };
  const stats = (over: Partial<HospitalStats>): HospitalStats => ({
    name: "X", supported_services: ["general"], completed: 0,
    triage_queue: 0, treatment_queue: 0, busy_doctors: 0, available_doctors: 2,
    available_spaces: 2, utilization: { triage: 0, doctors: 0, spaces: 0 },
    inventory: [{ item_id: "S", on_hand: 5, on_order: 0, target_level: 5, stockout_units: 0, orders_placed: 0, zero_on_hand_duration: 0 }],
    x: 0, y: 0, doctors: 2, treatment_spaces: 2, triage_staff: 2, ...over,
  });
  const kpis = (atCapacity: string[] = []): RunKpis => ({
    ...(DEMO_FIXTURE.kpis), hospitals_at_capacity: atCapacity,
  });

  it("Full wins when in hospitals_at_capacity", () => {
    expect(presentationStatus("H1", stats({ utilization: { triage: 0, doctors: 0.99, spaces: 0 } }), cfg, kpis(["H1"]))).toBe("Full");
  });
  it("Busy at doctor utilization >= 0.85", () => {
    expect(presentationStatus("H1", stats({ utilization: { triage: 0, doctors: 0.85, spaces: 0 } }), cfg, kpis())).toBe("Busy");
  });
  it("Busy at physical queue >= 75% of max_waiting", () => {
    expect(presentationStatus("H1", stats({ triage_queue: 4, treatment_queue: 4 }), cfg, kpis())).toBe("Busy");
  });
  it("Normal otherwise; null max_waiting skips the queue rule", () => {
    expect(presentationStatus("H1", stats({ triage_queue: 99, treatment_queue: 99 }), { ...cfg, max_waiting: null }, kpis())).toBe("Normal");
  });
  it("inventory: Shortage Recorded iff any stockout_units > 0", () => {
    expect(inventoryStatus(stats({}))).toBe("In Stock");
    const s = stats({});
    s.inventory[0].stockout_units = 2;
    expect(inventoryStatus(s)).toBe("Shortage Recorded");
  });
});

describe("scenario validation mirrors backend bounds", () => {
  it("defaults are valid", () => {
    expect(validateScenario(DEFAULT_FORM)).toEqual({});
  });
  it("rejects patient_count 0, horizon 0, negative seed, fractional fleet", () => {
    expect(validateScenario({ ...DEFAULT_FORM, patientCount: 0 }).patientCount).toBeTruthy();
    expect(validateScenario({ ...DEFAULT_FORM, horizonMinutes: 0 }).horizonMinutes).toBeTruthy();
    expect(validateScenario({ ...DEFAULT_FORM, seed: -1 }).seed).toBeTruthy();
    expect(validateScenario({ ...DEFAULT_FORM, fleetSize: 1.5 }).fleetSize).toBeTruthy();
  });
});
