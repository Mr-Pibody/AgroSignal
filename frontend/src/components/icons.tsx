/** Jeu d'icônes SVG inline — aucune dépendance externe, fonctionne hors ligne. */

import type { SVGProps } from "react";

type Props = SVGProps<SVGSVGElement> & { size?: number };

function base({ size = 18, ...props }: Props) {
  return {
    width: size,
    height: size,
    viewBox: "0 0 24 24",
    fill: "none",
    stroke: "currentColor",
    strokeWidth: 1.7,
    strokeLinecap: "round" as const,
    strokeLinejoin: "round" as const,
    "aria-hidden": true,
    focusable: false,
    ...props,
  };
}

export const IconLeaf = (p: Props) => (
  <svg {...base(p)}>
    <path d="M12 21V11" />
    <path d="M12 11c0-4 3.2-7 7.5-7 0 4.2-3.3 7-7.5 7Z" />
    <path d="M12 15c-3.8 0-6.8-2.8-6.8-6.6C9 8.4 12 11.2 12 15Z" />
  </svg>
);
export const IconGrid = (p: Props) => (
  <svg {...base(p)}>
    <rect x="3" y="3" width="7.5" height="7.5" rx="1.4" />
    <rect x="13.5" y="3" width="7.5" height="7.5" rx="1.4" />
    <rect x="3" y="13.5" width="7.5" height="7.5" rx="1.4" />
    <rect x="13.5" y="13.5" width="7.5" height="7.5" rx="1.4" />
  </svg>
);
export const IconMap = (p: Props) => (
  <svg {...base(p)}>
    <path d="M9 4 3.5 6.2v13.4L9 17.4l6 2.2 5.5-2.2V4L15 6.2 9 4Z" />
    <path d="M9 4v13.4M15 6.2v13.4" />
  </svg>
);
export const IconBell = (p: Props) => (
  <svg {...base(p)}>
    <path d="M18 8a6 6 0 1 0-12 0c0 5.2-2 6.5-2 6.5h16S18 13.2 18 8Z" />
    <path d="M10.3 18.5a2 2 0 0 0 3.4 0" />
  </svg>
);
export const IconReport = (p: Props) => (
  <svg {...base(p)}>
    <path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8l-5-5Z" />
    <path d="M14 3v5h5M9 13h6M9 17h4" />
  </svg>
);
export const IconBarn = (p: Props) => (
  <svg {...base(p)}>
    <path d="M3 21h18M4.5 21V9.5L12 4l7.5 5.5V21" />
    <path d="M9 21v-6h6v6" />
  </svg>
);
export const IconCalendar = (p: Props) => (
  <svg {...base(p)}>
    <rect x="3" y="5" width="18" height="16" rx="2" />
    <path d="M3 10h18M8 3v4M16 3v4" />
  </svg>
);
export const IconPlus = (p: Props) => (
  <svg {...base(p)}>
    <path d="M12 5v14M5 12h14" />
  </svg>
);
export const IconRefresh = (p: Props) => (
  <svg {...base(p)}>
    <path d="M20 11a8 8 0 1 0-2.4 5.7" />
    <path d="M20 5v6h-6" />
  </svg>
);
export const IconDownload = (p: Props) => (
  <svg {...base(p)}>
    <path d="M12 3v11M7.5 10 12 14.5 16.5 10" />
    <path d="M4 18.5h16" />
  </svg>
);
export const IconAlert = (p: Props) => (
  <svg {...base(p)}>
    <path d="M12 3.5 2.5 20h19L12 3.5Z" />
    <path d="M12 9.5v4.2M12 17.1v.1" />
  </svg>
);
export const IconCheck = (p: Props) => (
  <svg {...base(p)}>
    <path d="m4 12.5 5 5L20 6.5" />
  </svg>
);
export const IconClose = (p: Props) => (
  <svg {...base(p)}>
    <path d="M6 6l12 12M18 6 6 18" />
  </svg>
);
export const IconInfo = (p: Props) => (
  <svg {...base(p)}>
    <circle cx="12" cy="12" r="9" />
    <path d="M12 11v5.5M12 7.8v.1" />
  </svg>
);
export const IconThermo = (p: Props) => (
  <svg {...base(p)}>
    <path d="M14 14.7V5a2 2 0 1 0-4 0v9.7a4 4 0 1 0 4 0Z" />
    <path d="M12 17.5v.1" />
  </svg>
);
export const IconDrop = (p: Props) => (
  <svg {...base(p)}>
    <path d="M12 3s6 6.2 6 10.2A6 6 0 0 1 6 13.2C6 9.2 12 3 12 3Z" />
  </svg>
);
export const IconEye = (p: Props) => (
  <svg {...base(p)}>
    <path d="M2 12s3.6-6.5 10-6.5S22 12 22 12s-3.6 6.5-10 6.5S2 12 2 12Z" />
    <circle cx="12" cy="12" r="2.6" />
  </svg>
);
export const IconLogout = (p: Props) => (
  <svg {...base(p)}>
    <path d="M15 4h3a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2h-3" />
    <path d="M10 8 6 12l4 4M6 12h9" />
  </svg>
);
export const IconSearch = (p: Props) => (
  <svg {...base(p)}>
    <circle cx="11" cy="11" r="7" />
    <path d="m16.5 16.5 4 4" />
  </svg>
);
export const IconUpload = (p: Props) => (
  <svg {...base(p)}>
    <path d="M12 16V5M7.5 9.5 12 5l4.5 4.5" />
    <path d="M4 18.5h16" />
  </svg>
);
export const IconChevron = (p: Props) => (
  <svg {...base(p)}>
    <path d="m9 6 6 6-6 6" />
  </svg>
);
export const IconShield = (p: Props) => (
  <svg {...base(p)}>
    <path d="M12 3 5 6v5.5c0 4.4 3 8.2 7 9.5 4-1.3 7-5.1 7-9.5V6l-7-3Z" />
    <path d="m9 12 2 2 4-4" />
  </svg>
);
