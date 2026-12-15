/** Reusable pulse/ECG brand mark matching the approved reference identity. */
export default function BrandMark({ size = 34 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 48 48" role="img" aria-label="NAJDA pulse logo" focusable="false">
      <rect x="2" y="2" width="44" height="44" rx="11" fill="rgba(255,255,255,0.12)" />
      <polyline
        points="6,26 15,26 19,15 25,37 29,26 42,26"
        fill="none" stroke="#4cc3ff" strokeWidth="3.4" strokeLinecap="round" strokeLinejoin="round"
      />
      <polyline
        points="6,26 15,26 19,15 25,37 29,26 42,26"
        fill="none" stroke="#ffffff" strokeWidth="1.2" strokeLinecap="round" strokeLinejoin="round" opacity="0.7"
      />
    </svg>
  );
}
