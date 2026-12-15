import { IconShield } from "./icons";

export default function AcademicNotice() {
  return (
    <p className="academic-notice" role="note">
      <IconShield width={17} height={17} aria-hidden />
      <span>Academic simulation using synthetic data. Not for operational or clinical use.</span>
    </p>
  );
}
