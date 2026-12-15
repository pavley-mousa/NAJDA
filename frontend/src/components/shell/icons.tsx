import type { SVGProps } from "react";

type P = SVGProps<SVGSVGElement>;
const base = (props: P): P => ({
  width: 20, height: 20, viewBox: "0 0 24 24", fill: "none",
  stroke: "currentColor", strokeWidth: 1.9, strokeLinecap: "round", strokeLinejoin: "round",
  "aria-hidden": true, focusable: false, ...props,
});

export const IconHome = (p: P) => (<svg {...base(p)}><path d="M3 10.5 12 3l9 7.5" /><path d="M5 9.5V21h14V9.5" /><path d="M9.5 21v-6h5v6" /></svg>);
export const IconPin = (p: P) => (<svg {...base(p)}><path d="M12 21s7-5.6 7-11a7 7 0 1 0-14 0c0 5.4 7 11 7 11z" /><circle cx="12" cy="10" r="2.8" /></svg>);
export const IconHospital = (p: P) => (<svg {...base(p)}><path d="M4 21V5a1 1 0 0 1 1-1h9a1 1 0 0 1 1 1v16" /><path d="M15 9h4a1 1 0 0 1 1 1v11" /><path d="M2 21h20" /><path d="M9.5 8v6M6.5 11h6" /></svg>);
export const IconPlay = (p: P) => (<svg {...base(p)}><path d="M6 4.5v15l13-7.5z" /></svg>);
export const IconInfo = (p: P) => (<svg {...base(p)}><circle cx="12" cy="12" r="9" /><path d="M12 11v5" /><path d="M12 8h.01" /></svg>);
export const IconMenu = (p: P) => (<svg {...base(p)}><path d="M4 7h16M4 12h16M4 17h16" /></svg>);
export const IconClock = (p: P) => (<svg {...base(p)}><circle cx="12" cy="12" r="9" /><path d="M12 7v5l3.5 2" /></svg>);
export const IconBell = (p: P) => (<svg {...base(p)}><path d="M6 16v-5a6 6 0 1 1 12 0v5l1.5 3h-15z" /><path d="M10 21a2.2 2.2 0 0 0 4 0" /></svg>);
export const IconAmbulance = (p: P) => (<svg {...base(p)}><path d="M2 17V7h11v10" /><path d="M13 10h4l3 3v4h-2" /><path d="M6 10v4M4 12h4" /><circle cx="7" cy="17.5" r="1.8" /><circle cx="17" cy="17.5" r="1.8" /><path d="M2 17h3.2M8.8 17H15" /></svg>);
export const IconBed = (p: P) => (<svg {...base(p)}><path d="M3 18v-7" /><path d="M3 13h18v3" /><path d="M3 16h18" /><path d="M6 13v-1.5A1.5 1.5 0 0 1 7.5 10h3A1.5 1.5 0 0 1 12 11.5V13" /><circle cx="5.5" cy="9" r="1.6" /></svg>);
export const IconBuilding = (p: P) => (<svg {...base(p)}><path d="M4 21V4h10v17" /><path d="M14 9h6v12" /><path d="M2 21h20" /><path d="M7 8h2M7 12h2M7 16h2M17 13h1M17 17h1" /></svg>);
export const IconUsers = (p: P) => (<svg {...base(p)}><circle cx="9" cy="8" r="3.2" /><path d="M3 20c.8-3.2 3.2-5 6-5s5.2 1.8 6 5" /><path d="M16 5.2a3.2 3.2 0 0 1 0 5.9M17.5 15.3c1.9.7 3.1 2.2 3.5 4.7" /></svg>);
export const IconCheck = (p: P) => (<svg {...base(p)}><path d="M4 12.5 10 18 20 6.5" /></svg>);
export const IconAlert = (p: P) => (<svg {...base(p)}><path d="M12 3 2.5 20h19z" /><path d="M12 10v4.5" /><path d="M12 17.3h.01" /></svg>);
export const IconShield = (p: P) => (<svg {...base(p)}><path d="M12 3l7 3v5c0 5-3.2 8.4-7 10-3.8-1.6-7-5-7-10V6z" /><path d="M9 12l2.2 2.2L15.5 10" /></svg>);
export const IconUser = (p: P) => (<svg {...base(p)}><circle cx="12" cy="8" r="3.6" /><path d="M4.5 20.5c1-3.8 4-5.7 7.5-5.7s6.5 1.9 7.5 5.7" /></svg>);
export const IconTrophy = (p: P) => (<svg {...base(p)}><path d="M7 4h10v5a5 5 0 0 1-10 0z" /><path d="M7 5H4a2 2 0 0 0 2 4h1M17 5h3a2 2 0 0 1-2 4h-1M12 14v4M8.5 21h7M12 18v3" /></svg>);
export const IconGauge = (p: P) => (<svg {...base(p)}><path d="M4 15a8 8 0 1 1 16 0" /><path d="M12 15l4.5-5M5 19h14" /></svg>);
