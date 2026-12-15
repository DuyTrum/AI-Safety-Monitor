import React from "react";

/**
 * AI Safety Monitor — Precision Industrial HSE Icon System
 * Built on a unified 24x24 geometric grid with 1.75px structural strokes
 * and intentional architectural duotone surfaces.
 */

export const IconSafetyLogo = ({ size = 20 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" aria-hidden="true">
    <path
      d="M12 2L20.5 5.4V11.8C20.5 16.9 16.9 20.4 12 22C7.1 20.4 3.5 16.9 3.5 11.8V5.4L12 2Z"
      fill="currentColor"
      fillOpacity="0.16"
      stroke="currentColor"
      strokeWidth="1.75"
      strokeLinejoin="round"
    />
    <path
      d="M7.5 12.2C7.5 9.2 9.4 7.5 12 7.5C14.6 7.5 16.5 9.2 16.5 12.2H7.5Z"
      fill="#F59E0B"
      stroke="currentColor"
      strokeWidth="1.35"
      strokeLinejoin="round"
    />
    <path d="M12 6.8V10.8" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
    <path d="M6.2 12.2H17.8" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
    <circle cx="12" cy="16.2" r="2.1" stroke="currentColor" strokeWidth="1.5" />
    <circle cx="12" cy="16.2" r="0.8" fill="currentColor" />
  </svg>
);

export const IconShield = ({ size = 16 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d="M12 2.5L19.5 5.5V11.8C19.5 16.6 16.3 20 12 21.5C7.7 20 4.5 16.6 4.5 11.8V5.5L12 2.5Z" fill="currentColor" fillOpacity="0.12" />
    <path d="M9 12.2L11 14.2L15.2 9.8" />
  </svg>
);

export const IconCamera = ({ size = 16 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <rect x="2.5" y="6" width="14" height="12" rx="2.2" fill="currentColor" fillOpacity="0.12" />
    <path d="M16.5 10L21.5 7.2V16.8L16.5 14V10Z" fill="currentColor" fillOpacity="0.18" />
    <circle cx="9.5" cy="12" r="2.6" />
    <circle cx="5.2" cy="8.5" r="0.7" fill="currentColor" stroke="none" />
  </svg>
);

export const IconGrid1x1 = ({ size = 14 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <rect x="3" y="3.5" width="18" height="17" rx="2" fill="currentColor" fillOpacity="0.12" />
    <path d="M3 8H21" />
  </svg>
);

export const IconGrid2x2 = ({ size = 14 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <rect x="3" y="3.5" width="7.5" height="7.5" rx="1.4" fill="currentColor" fillOpacity="0.12" />
    <rect x="13.5" y="3.5" width="7.5" height="7.5" rx="1.4" />
    <rect x="3" y="13.5" width="7.5" height="7.5" rx="1.4" />
    <rect x="13.5" y="13.5" width="7.5" height="7.5" rx="1.4" fill="currentColor" fillOpacity="0.12" />
  </svg>
);

export const IconGrid3x2 = ({ size = 14 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <rect x="2.5" y="4.5" width="5" height="6" rx="1" fill="currentColor" fillOpacity="0.12" />
    <rect x="9.5" y="4.5" width="5" height="6" rx="1" />
    <rect x="16.5" y="4.5" width="5" height="6" rx="1" fill="currentColor" fillOpacity="0.12" />
    <rect x="2.5" y="13.5" width="5" height="6" rx="1" />
    <rect x="9.5" y="13.5" width="5" height="6" rx="1" fill="currentColor" fillOpacity="0.12" />
    <rect x="16.5" y="13.5" width="5" height="6" rx="1" />
  </svg>
);

export const IconFocus = ({ size = 14 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <rect x="2.5" y="4" width="12.5" height="16" rx="1.6" fill="currentColor" fillOpacity="0.14" />
    <rect x="17.5" y="4" width="4" height="4.2" rx="0.9" />
    <rect x="17.5" y="9.9" width="4" height="4.2" rx="0.9" />
    <rect x="17.5" y="15.8" width="4" height="4.2" rx="0.9" />
  </svg>
);

export const IconSidebarClose = ({ size = 15 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <rect x="3" y="3.5" width="18" height="17" rx="2" />
    <line x1="15" y1="3.5" x2="15" y2="20.5" />
    <path d="M15 3.5H19A2 2 0 0 1 21 5.5V18.5A2 2 0 0 1 19 20.5H15V3.5Z" fill="currentColor" fillOpacity="0.14" stroke="none" />
    <polyline points="8.5 9.5 11 12 8.5 14.5" />
  </svg>
);

export const IconSidebarOpen = ({ size = 15 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <rect x="3" y="3.5" width="18" height="17" rx="2" />
    <line x1="15" y1="3.5" x2="15" y2="20.5" />
    <polyline points="11.5 9.5 9 12 11.5 14.5" />
  </svg>
);

export const IconHelmet = ({ size = 13 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d="M4.5 14.5C4.5 9.8 7.8 6.5 12 6.5C16.2 6.5 19.5 9.8 19.5 14.5" fill="currentColor" fillOpacity="0.14" />
    <path d="M10.5 6.6V4.5H13.5V6.6" />
    <path d="M12 6.5V14.5" />
    <path d="M2.5 14.5H21.5C21.5 16.4 19.8 17.5 12 17.5C4.2 17.5 2.5 16.4 2.5 14.5Z" />
  </svg>
);

export const IconVest = ({ size = 13 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d="M6.5 3.5H9.5L12 8.5L14.5 3.5H17.5L19.5 9.5V20.5H4.5V9.5L6.5 3.5Z" fill="currentColor" fillOpacity="0.14" />
    <line x1="12" y1="8.5" x2="12" y2="20.5" />
    <line x1="4.8" y1="14" x2="19.2" y2="14" />
    <line x1="4.8" y1="17.2" x2="19.2" y2="17.2" />
  </svg>
);

export const IconBoots = ({ size = 13 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d="M7 4H14V12.5L18.5 14.2C19.8 14.7 20.5 15.8 20.5 17.2V19.5H5.5V4H7Z" fill="currentColor" fillOpacity="0.14" />
    <line x1="5.5" y1="17" x2="20.5" y2="17" />
    <line x1="7" y1="8" x2="14" y2="8" />
  </svg>
);

export const IconGloves = ({ size = 13 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d="M7.5 11V5.5A1.3 1.3 0 0 1 10.1 5.5V10M10.1 10V4.5A1.3 1.3 0 0 1 12.7 4.5V10M12.7 10V5.2A1.3 1.3 0 0 1 15.3 5.2V10.5M15.3 10.5V7A1.2 1.2 0 0 1 17.7 7V14.5C17.7 17.5 15.6 19.5 12.8 19.5H9.6C7.5 19.5 6 18 5.4 15.8L4.2 11.8A1.3 1.3 0 0 1 6.6 10.8L7.5 12.5" fill="currentColor" fillOpacity="0.12" />
    <line x1="7.5" y1="19.5" x2="15.5" y2="19.5" />
  </svg>
);

export const IconGoggles = ({ size = 13 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d="M3 9.5C3 8.4 3.9 7.5 5 7.5H19C20.1 7.5 21 8.4 21 9.5V13.8C21 15.5 19.6 16.5 18 16.5H15.2C14.1 16.5 13.2 15.8 12.8 14.8L12.4 13.8C12.2 13.3 11.8 13.3 11.6 13.8L11.2 14.8C10.8 15.8 9.9 16.5 8.8 16.5H6C4.4 16.5 3 15.5 3 13.8V9.5Z" fill="currentColor" fillOpacity="0.14" />
    <path d="M6.5 10.8L8.2 10.2" />
  </svg>
);

export const IconPlus = ({ size = 14 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <line x1="12" y1="5" x2="12" y2="19" />
    <line x1="5" y1="12" x2="19" y2="12" />
  </svg>
);

export const IconTrash = ({ size = 13 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d="M4 6.5H20" />
    <path d="M9 6.5V4.5C9 3.9 9.4 3.5 10 3.5H14C14.6 3.5 15 3.9 15 4.5V6.5" />
    <path d="M6.5 6.5L7.4 19.2C7.5 20 8.1 20.5 8.9 20.5H15.1C15.9 20.5 16.5 20 16.6 19.2L17.5 6.5" fill="currentColor" fillOpacity="0.1" />
    <line x1="10.2" y1="10.5" x2="10.5" y2="16.5" />
    <line x1="13.8" y1="10.5" x2="13.5" y2="16.5" />
  </svg>
);

export const IconMaximize = ({ size = 13 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.85" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d="M4 9V4H9" />
    <path d="M15 4H20V9" />
    <path d="M20 15V20H15" />
    <path d="M9 20H4V15" />
    <rect x="8" y="8" width="8" height="8" rx="1" fill="currentColor" fillOpacity="0.15" strokeWidth="1.2" />
  </svg>
);

export const IconMinimize = ({ size = 13 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.85" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d="M9 4V9H4" />
    <path d="M20 9H15V4" />
    <path d="M15 20V15H20" />
    <path d="M4 15H9V20" />
  </svg>
);

export const IconPlay = ({ size = 12 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="currentColor" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <polygon points="6.5 4.5 19.5 12 6.5 19.5 6.5 4.5" />
  </svg>
);

export const IconStop = ({ size = 12 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="currentColor" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <rect x="5.5" y="5.5" width="13" height="13" rx="2" />
  </svg>
);

export const IconExport = ({ size = 14 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d="M14 3H6.5A2 2 0 0 0 4.5 5V19A2 2 0 0 0 6.5 21H17.5A2 2 0 0 0 19.5 19V8.5L14 3Z" fill="currentColor" fillOpacity="0.12" />
    <polyline points="14 3 14 8.5 19.5 8.5" />
    <path d="M12 11.5V17.5" />
    <polyline points="9.2 14.8 12 17.5 14.8 14.8" />
  </svg>
);

export const IconGear = ({ size = 14 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <circle cx="12" cy="12" r="3.2" fill="currentColor" fillOpacity="0.18" />
    <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1Z" />
  </svg>
);

export const IconSparkles = ({ size = 14 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d="M12 3L13.9 8.6L19.5 10.5L13.9 12.4L12 18L10.1 12.4L4.5 10.5L10.1 8.6L12 3Z" fill="currentColor" fillOpacity="0.16" />
    <path d="M19 3.5V6.5M17.5 5H20.5" />
    <path d="M5 17.5V20.5M3.5 19H6.5" />
  </svg>
);

export const IconLayers = ({ size = 14 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <polygon points="12 3 21 7.5 12 12 3 7.5 12 3" fill="currentColor" fillOpacity="0.16" />
    <polyline points="3 12.2 12 16.7 21 12.2" />
    <polyline points="3 16.8 12 21.3 21 16.8" />
  </svg>
);

export const IconAlertTriangle = ({ size = 14 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d="M10.3 3.9L2.2 17.8C1.5 19 2.4 20.5 3.8 20.5H20.2C21.6 20.5 22.5 19 21.8 17.8L13.7 3.9C13 2.7 11 2.7 10.3 3.9Z" fill="currentColor" fillOpacity="0.15" />
    <line x1="12" y1="9.2" x2="12" y2="13.8" />
    <circle cx="12" cy="16.9" r="0.9" fill="currentColor" stroke="none" />
  </svg>
);

export const IconCheckCircle = ({ size = 14 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <circle cx="12" cy="12" r="9.2" fill="currentColor" fillOpacity="0.14" />
    <polyline points="8.5 12.2 11 14.7 15.8 9.6" />
  </svg>
);

export const IconRefresh = ({ size = 14 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <polyline points="22 4.5 22 10 16.5 10" />
    <polyline points="2 19.5 2 14 7.5 14" />
    <path d="M4.2 9.2A8.5 8.5 0 0 1 18.6 6.4L22 10" />
    <path d="M19.8 14.8A8.5 8.5 0 0 1 5.4 17.6L2 14" />
  </svg>
);

export const IconClose = ({ size = 14 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <line x1="18" y1="6" x2="6" y2="18" />
    <line x1="6" y1="6" x2="18" y2="18" />
  </svg>
);

export const IconDownload = ({ size = 14 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d="M4 16.5V19A2 2 0 0 0 6 21H18A2 2 0 0 0 20 19V16.5" />
    <line x1="12" y1="3.5" x2="12" y2="15.5" />
    <polyline points="7.5 11.2 12 15.7 16.5 11.2" />
  </svg>
);

export const IconImage = ({ size = 14 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <rect x="3" y="4" width="18" height="16" rx="2" fill="currentColor" fillOpacity="0.12" />
    <circle cx="8.5" cy="9.5" r="1.4" fill="currentColor" stroke="none" />
    <path d="M21 15.5L16.2 11L7 20" />
  </svg>
);

export const IconBell = ({ size = 14 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d="M18 8.5A6 6 0 0 0 6 8.5C6 15 3.5 17 3.5 17H20.5C20.5 17 18 15 18 8.5Z" fill="currentColor" fillOpacity="0.14" />
    <path d="M13.7 20.2A2 2 0 0 1 10.3 20.2" />
  </svg>
);

export const IconPolygon = ({ size = 14 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <polygon points="5 6 17 4.5 20 15 11.5 20 4.5 15.5 5 6" fill="currentColor" fillOpacity="0.15" />
    <circle cx="5" cy="6" r="1.8" fill="currentColor" />
    <circle cx="17" cy="4.5" r="1.8" fill="currentColor" />
    <circle cx="20" cy="15" r="1.8" fill="currentColor" />
    <circle cx="11.5" cy="20" r="1.8" fill="currentColor" />
    <circle cx="4.5" cy="15.5" r="1.8" fill="currentColor" />
  </svg>
);

export const IconChartBar = ({ size = 14 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <rect x="3.5" y="12.5" width="4" height="7.5" rx="1" fill="currentColor" fillOpacity="0.14" />
    <rect x="10" y="7.5" width="4" height="12.5" rx="1" fill="currentColor" fillOpacity="0.22" />
    <rect x="16.5" y="4" width="4" height="16" rx="1" fill="currentColor" fillOpacity="0.14" />
    <line x1="2.5" y1="20" x2="21.5" y2="20" />
  </svg>
);

export const IconVideoClip = ({ size = 14 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <rect x="2.5" y="5" width="14.5" height="14" rx="2" fill="currentColor" fillOpacity="0.14" />
    <polygon points="8 9.2 13 12 8 14.8 8 9.2" fill="currentColor" />
    <path d="M17 10L21.5 7.5V16.5L17 14V10Z" fill="currentColor" fillOpacity="0.2" />
  </svg>
);

export const IconFlame = ({ size = 14 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d="M12 2.5C12 2.5 18.5 7.5 18.5 13.8C18.5 17.8 15.6 21 12 21C8.4 21 5.5 17.8 5.5 13.8C5.5 11.2 7 8.7 8.5 7.2C8.5 9.2 10 10.2 10.5 10.2C10.2 7.2 12 2.5 12 2.5Z" fill="currentColor" fillOpacity="0.16" />
    <path d="M12 13.5C13.3 14.6 14 15.8 14 17.2C14 18.4 13.1 19.3 12 19.3C10.9 19.3 10 18.4 10 17.2C10 15.8 10.7 14.6 12 13.5Z" fill="currentColor" />
  </svg>
);

export const IconUsers = ({ size = 14 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <circle cx="9" cy="8" r="3.2" fill="currentColor" fillOpacity="0.14" />
    <path d="M3 19.5C3 16.5 5.6 14.2 9 14.2C12.4 14.2 15 16.5 15 19.5" />
    <circle cx="16.8" cy="8.8" r="2.4" />
    <path d="M17.2 14.5C19.5 14.9 21 16.7 21 19.2" />
  </svg>
);

export const IconShieldLock = ({ size = 14 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d="M12 2.5L19.5 5.5V11.8C19.5 16.6 16.3 20 12 21.5C7.7 20 4.5 16.6 4.5 11.8V5.5L12 2.5Z" fill="currentColor" fillOpacity="0.12" />
    <rect x="9" y="11" width="6" height="5" rx="1.2" />
    <path d="M10.2 11V9.5A1.8 1.8 0 0 1 13.8 9.5V11" />
  </svg>
);

export const IconAuditLog = ({ size = 14 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <rect x="4" y="3.5" width="16" height="17" rx="2" fill="currentColor" fillOpacity="0.1" />
    <path d="M8 8.5H16" />
    <path d="M8 12.5H16" />
    <path d="M8 16.5H12.5" />
    <circle cx="16" cy="16.5" r="1.2" fill="currentColor" stroke="none" />
  </svg>
);

export const IconKey = ({ size = 14 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <circle cx="8" cy="14" r="4.2" fill="currentColor" fillOpacity="0.14" />
    <path d="M11.2 11.2L19.5 3.5" />
    <path d="M16.5 6.3L19 8.8" />
    <path d="M14.2 8.5L16.3 10.6" />
  </svg>
);

export const IconLogout = ({ size = 14 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d="M9.5 4.5H5.5A2 2 0 0 0 3.5 6.5V17.5A2 2 0 0 0 5.5 19.5H9.5" />
    <polyline points="15.5 8 20 12 15.5 16" />
    <line x1="20" y1="12" x2="9" y2="12" />
  </svg>
);

export const IconLock = ({ size = 14 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <rect x="4.5" y="10.5" width="15" height="10" rx="2" fill="currentColor" fillOpacity="0.14" />
    <path d="M8 10.5V7.5A4 4 0 0 1 16 7.5V10.5" />
    <circle cx="12" cy="15.5" r="1.2" fill="currentColor" stroke="none" />
  </svg>
);

export const IconUnlock = ({ size = 14 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <rect x="4.5" y="10.5" width="15" height="10" rx="2" fill="currentColor" fillOpacity="0.14" />
    <path d="M8 10.5V7.5A4 4 0 0 1 15.5 5.5" />
    <circle cx="12" cy="15.5" r="1.2" fill="currentColor" stroke="none" />
  </svg>
);

export const IconEye = ({ size = 14 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d="M2.5 12S6 5.5 12 5.5S21.5 12 21.5 12S18 18.5 12 18.5S2.5 12 2.5 12Z" fill="currentColor" fillOpacity="0.1" />
    <circle cx="12" cy="12" r="2.8" />
  </svg>
);

export const IconSearch = ({ size = 14 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <circle cx="10.5" cy="10.5" r="6.5" fill="currentColor" fillOpacity="0.1" />
    <line x1="15.5" y1="15.5" x2="20.5" y2="20.5" />
  </svg>
);

export const IconChevronDown = ({ size = 12 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <polyline points="6 9 12 15 18 9" />
  </svg>
);

export const IconMoreHorizontal = ({ size = 14 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
    <circle cx="5.5" cy="12" r="1.75" />
    <circle cx="12" cy="12" r="1.75" />
    <circle cx="18.5" cy="12" r="1.75" />
  </svg>
);

export const IconArrowUpRight = ({ size = 12 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <line x1="7" y1="17" x2="17" y2="7" />
    <polyline points="8 7 17 7 17 16" />
  </svg>
);

export const IconUpload = ({ size = 14 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d="M4 16.5V19A2 2 0 0 0 6 21H18A2 2 0 0 0 20 19V16.5" fill="currentColor" fillOpacity="0.1" />
    <line x1="12" y1="15.5" x2="12" y2="3.5" />
    <polyline points="7.5 8 12 3.5 16.5 8" />
  </svg>
);

export const IconFileText = ({ size = 14 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d="M14 3H6.5A2 2 0 0 0 4.5 5V19A2 2 0 0 0 6.5 21H17.5A2 2 0 0 0 19.5 19V8.5L14 3Z" fill="currentColor" fillOpacity="0.12" />
    <polyline points="14 3 14 8.5 19.5 8.5" />
    <line x1="8.5" y1="13" x2="15.5" y2="13" />
    <line x1="8.5" y1="16.5" x2="13.5" y2="16.5" />
  </svg>
);

export const IconSend = ({ size = 14 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d="M21 3.5L10 14.5" />
    <path d="M21 3.5L14.2 21L10 14.5L3.5 10.3L21 3.5Z" fill="currentColor" fillOpacity="0.14" />
  </svg>
);

export const IconEdit = ({ size = 13 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d="M4 20H8.5L19.2 9.3A2 2 0 0 0 16.4 6.5L5.7 17.2L4 20Z" fill="currentColor" fillOpacity="0.14" />
    <path d="M13.8 9.1L16.6 11.9" />
  </svg>
);

export const IconChevronUp = ({ size = 12 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <polyline points="18 15 12 9 6 15" />
  </svg>
);

export const IconRotateCcw = ({ size = 13 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <polyline points="3.5 5 3.5 10.5 9 10.5" />
    <path d="M4.5 10.5A8 8 0 1 1 6.3 17.5" />
  </svg>
);
