import type { AllocationStrategy } from "../../types/api";

export const STRATEGY_OPTIONS: { value: AllocationStrategy; label: string; description: string }[] = [
  {
    value: "nearest_eligible",
    label: "Nearest Eligible",
    description: "Shortest travel time among eligible hospitals (supports the required service and within its waiting limit).",
  },
  {
    value: "least_loaded",
    label: "Least Loaded",
    description: "Smallest current bottleneck load among eligible hospitals; ties broken by travel time.",
  },
  {
    value: "nearest_capable",
    label: "Nearest Capable",
    description: "Nearest eligible hospital that also has a free doctor and a free treatment space right now.",
  },
];

interface Props {
  value: AllocationStrategy;
  onChange: (value: AllocationStrategy) => void;
}

export default function StrategyRadioGroup({ value, onChange }: Props) {
  return (
    <div role="radiogroup" aria-label="Allocation strategy">
      {STRATEGY_OPTIONS.map((opt) => (
        <label key={opt.value} className="strategy-option" title={opt.description}>
          <input
            type="radio"
            name="allocation-strategy"
            value={opt.value}
            checked={value === opt.value}
            onChange={() => onChange(opt.value)}
          />
          <span>
            <span className="strategy-name">{opt.label}</span>
            <span className="strategy-desc" style={{ display: "block" }}>{opt.description}</span>
          </span>
        </label>
      ))}
    </div>
  );
}
