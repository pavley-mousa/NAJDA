import type { ScenarioFormState, FormErrors } from "../../lib/validation";
import { parseNumberInput } from "../../lib/validation";
import type { SimulationConfig } from "../../types/api";

const HORIZON_PRESETS = [60, 120, 240, 480];

interface Props {
  form: ScenarioFormState;
  errors: FormErrors;
  onChange: (patch: Partial<ScenarioFormState>) => void;
  /** Engine distributions shown read-only in Advanced Inputs (from fixture config). */
  engineConfig?: SimulationConfig;
}

function describeSpec(label: string, spec?: { kind: string; params: Record<string, number> }) {
  if (!spec) return null;
  const params = Object.entries(spec.params).map(([k, v]) => `${k} = ${v}`).join(", ");
  return `${label}: ${spec.kind} (${params})`;
}

export default function ScenarioForm({ form, errors, onChange, engineConfig }: Props) {
  const numField = (
    key: "seed" | "patientCount" | "fleetSize",
    label: string,
    hint: string,
    step: boolean,
  ) => {
    const value = form[key];
    const err = errors[key];
    return (
      <div className="field">
        <label className="field-label" htmlFor={`field-${key}`}>{label}</label>
        <div className={step ? "stepper-row" : undefined}>
          {step && (
            <button type="button" className="stepper-btn" aria-label={`Decrease ${label}`}
              onClick={() => onChange({ [key]: (value ?? 0) - 1 } as Partial<ScenarioFormState>)}>−</button>
          )}
          <input
            id={`field-${key}`}
            className="field-input"
            type="number"
            inputMode="numeric"
            value={value ?? ""}
            aria-invalid={Boolean(err)}
            aria-describedby={`${key}-hint ${key}-error`}
            onChange={(e) => onChange({ [key]: parseNumberInput(e.target.value) } as Partial<ScenarioFormState>)}
          />
          {step && (
            <button type="button" className="stepper-btn" aria-label={`Increase ${label}`}
              onClick={() => onChange({ [key]: (value ?? 0) + 1 } as Partial<ScenarioFormState>)}>+</button>
          )}
        </div>
        <p className="field-hint" id={`${key}-hint`}>{hint}</p>
        {err ? <p className="field-error" id={`${key}-error`} role="alert">{err}</p> : null}
      </div>
    );
  };

  const advanced = engineConfig
    ? [
        describeSpec("Arrival", engineConfig.arrival_distribution),
        describeSpec("Triage time", engineConfig.triage_time),
        describeSpec("Treatment time", engineConfig.treatment_time),
        describeSpec("Travel noise", engineConfig.travel_noise),
        `Priority mix: ${Object.entries(engineConfig.priority_pmf).map(([k, v]) => `${k} ${v}`).join(", ")}`,
        `Service mix: ${Object.entries(engineConfig.service_pmf).map(([k, v]) => `${k} ${v}`).join(", ")}`,
      ].filter(Boolean)
    : [];

  return (
    <div>
      {numField("seed", "Random Seed", "Integer ≥ 0. Same seed + inputs reproduce the same run.", false)}
      {numField("patientCount", "Patient Count", "Integer ≥ 1 synthetic patients generated at the incident.", true)}
      {numField("fleetSize", "Ambulance Fleet Size", "Integer ≥ 1 ambulances in the fleet.", true)}

      <div className="field">
        <label className="field-label" htmlFor="field-horizon">Simulation Horizon</label>
        <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
          <select
            className="field-select"
            style={{ flex: 1 }}
            aria-label="Horizon preset in minutes"
            value={HORIZON_PRESETS.includes(form.horizonMinutes ?? -1) ? String(form.horizonMinutes) : "custom"}
            onChange={(e) => {
              if (e.target.value !== "custom") onChange({ horizonMinutes: Number(e.target.value) });
            }}
          >
            {HORIZON_PRESETS.map((m) => (
              <option key={m} value={m}>{m} minutes</option>
            ))}
            <option value="custom">Custom…</option>
          </select>
        </div>
        <input
          id="field-horizon"
          className="field-input"
          style={{ marginTop: 8 }}
          type="number"
          inputMode="numeric"
          min={1}
          value={form.horizonMinutes ?? ""}
          aria-invalid={Boolean(errors.horizonMinutes)}
          aria-describedby="horizon-hint horizonMinutes-error"
          onChange={(e) => onChange({ horizonMinutes: parseNumberInput(e.target.value) })}
        />
        <div className="preset-row" role="group" aria-label="Horizon presets in minutes">
          {HORIZON_PRESETS.map((m) => (
            <button key={m} type="button" className="preset-chip" aria-pressed={form.horizonMinutes === m}
              onClick={() => onChange({ horizonMinutes: m })}>
              {m} min
            </button>
          ))}
        </div>
        <p className="field-hint" id="horizon-hint">Stored as minutes. Presets are convenience options only.</p>
        {errors.horizonMinutes ? (
          <p className="field-error" id="horizonMinutes-error" role="alert">{errors.horizonMinutes}</p>
        ) : null}
      </div>

      {advanced.length > 0 && (
        <details>
          <summary style={{ fontSize: 12.5, fontWeight: 600, color: "var(--blue-primary)", cursor: "pointer" }}>
            Advanced Inputs (engine distributions, read-only)
          </summary>
          <ul style={{ margin: "8px 0 0", paddingLeft: 18, fontSize: 12, color: "var(--text-secondary)" }}>
            {advanced.map((line) => <li key={line}>{line}</li>)}
          </ul>
        </details>
      )}
    </div>
  );
}
