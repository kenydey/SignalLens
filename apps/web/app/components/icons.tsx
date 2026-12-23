import type { ReactNode, SVGProps } from "react";

type IconProps = SVGProps<SVGSVGElement> & { size?: number };

function Svg({ size = 18, children, ...rest }: IconProps & { children: ReactNode }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.7}
      strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...rest}>
      {children}
    </svg>
  );
}

export function LensIcon(props: IconProps) {
  return (
    <Svg {...props}>
      <circle cx="12" cy="12" r="8" />
      <circle cx="12" cy="12" r="4.2" />
      <circle cx="12" cy="12" r="1" fill="currentColor" stroke="none" />
    </Svg>
  );
}
export function HomeIcon(props: IconProps) {
  return (
    <Svg {...props}><path d="M4 10.5 12 4l8 6.5" /><path d="M6 9.5V20h12V9.5" /><path d="M10 20v-5h4v5" /></Svg>
  );
}
export function TargetIcon(props: IconProps) {
  return (
    <Svg {...props}><circle cx="12" cy="12" r="8.5" /><circle cx="12" cy="12" r="4.5" /><circle cx="12" cy="12" r="1" fill="currentColor" stroke="none" /></Svg>
  );
}
export function ActivityIcon(props: IconProps) {
  return (
    <Svg {...props}><path d="M3 12h4l2.5-7 5 14 2.5-7h4" /></Svg>
  );
}
export function CalendarIcon(props: IconProps) {
  return (
    <Svg {...props}><rect x="3.5" y="5" width="17" height="15" rx="2.5" /><path d="M3.5 10h17M8 3v4M16 3v4" /></Svg>
  );
}
export function WrenchIcon(props: IconProps) {
  return (
    <Svg {...props}><path d="M14.5 6.5a4 4 0 0 0 5 5l-8.8 8.8a2.1 2.1 0 0 1-3-3L16.5 8.5" /><path d="M14.5 6.5 17 4l3 3-2.5 2.5" /></Svg>
  );
}
export function ShieldIcon(props: IconProps) {
  return (
    <Svg {...props}><path d="M12 3.5 19 6v6c0 4.2-2.9 7.2-7 8.5-4.1-1.3-7-4.3-7-8.5V6l7-2.5Z" /><path d="m9 12 2.2 2.2L15.2 10" /></Svg>
  );
}
export function FileIcon(props: IconProps) {
  return (
    <Svg {...props}><path d="M6.5 3.5h7l4 4V20a1 1 0 0 1-1 1h-10a1 1 0 0 1-1-1V4.5a1 1 0 0 1 1-1Z" /><path d="M13.5 3.5v4h4M9 12h6M9 16h6" /></Svg>
  );
}
export function SearchIcon(props: IconProps) {
  return (<Svg {...props}><circle cx="11" cy="11" r="6.5" /><path d="m16 16 4.5 4.5" /></Svg>);
}
export function ChevronRightIcon(props: IconProps) {
  return (<Svg {...props}><path d="m9 5 7 7-7 7" /></Svg>);
}
export function ChevronDownIcon(props: IconProps) {
  return (<Svg {...props}><path d="m5 9 7 7 7-7" /></Svg>);
}
export function ChevronLeftIcon(props: IconProps) {
  return (<Svg {...props}><path d="m15 5-7 7 7 7" /></Svg>);
}
export function CloseIcon(props: IconProps) {
  return (<Svg {...props}><path d="M6 6l12 12M18 6 6 18" /></Svg>);
}
export function CheckIcon(props: IconProps) {
  return (<Svg {...props}><path d="m5 12.5 4.5 4.5L19 7" /></Svg>);
}
export function PlusIcon(props: IconProps) {
  return (<Svg {...props}><path d="M12 5v14M5 12h14" /></Svg>);
}
export function DownloadIcon(props: IconProps) {
  return (<Svg {...props}><path d="M12 4v11M7.5 11 12 15.5 16.5 11M5 19.5h14" /></Svg>);
}
export function CopyIcon(props: IconProps) {
  return (<Svg {...props}><rect x="9" y="9" width="11" height="11" rx="2" /><path d="M5 15V6a2 2 0 0 1 2-2h9" /></Svg>);
}
export function ExternalIcon(props: IconProps) {
  return (<Svg {...props}><path d="M14 5h5v5M19 5l-8 8M11 6H6.5A1.5 1.5 0 0 0 5 7.5v10A1.5 1.5 0 0 0 6.5 19h10a1.5 1.5 0 0 0 1.5-1.5V13" /></Svg>);
}
export function MailIcon(props: IconProps) {
  return (<Svg {...props}><rect x="3.5" y="5.5" width="17" height="13" rx="2.5" /><path d="m4 7 8 6 8-6" /></Svg>);
}
export function PhoneIcon(props: IconProps) {
  return (<Svg {...props}><path d="M6.5 4h3l1.5 4-2 1.5a11 11 0 0 0 5.5 5.5L16 13l4 1.5v3a2 2 0 0 1-2.2 2A15.5 15.5 0 0 1 4.5 6.2 2 2 0 0 1 6.5 4Z" /></Svg>);
}
export function BuildingIcon(props: IconProps) {
  return (<Svg {...props}><path d="M4.5 20.5V5.5a1 1 0 0 1 1-1h8a1 1 0 0 1 1 1v15M14.5 10.5h4a1 1 0 0 1 1 1v9M3 20.5h18M8 8.5h3M8 12h3M8 15.5h3" /></Svg>);
}
export function ClockIcon(props: IconProps) {
  return (<Svg {...props}><circle cx="12" cy="12" r="8.5" /><path d="M12 7.5V12l3 2" /></Svg>);
}
export function SortIcon(props: IconProps) {
  return (<Svg {...props}><path d="M8 4v16M5 17l3 3 3-3M16 20V4M13 7l3-3 3 3" /></Svg>);
}
export function RefreshIcon(props: IconProps) {
  return (<Svg {...props}><path d="M19 12a7 7 0 1 1-2.1-5M19 4v4.5h-4.5" /></Svg>);
}
export function AlertIcon(props: IconProps) {
  return (<Svg {...props}><path d="M12 4 21 20H3L12 4Z" /><path d="M12 10v4.5M12 17.3v.2" /></Svg>);
}
export function SparkIcon(props: IconProps) {
  return (<Svg {...props}><path d="M12 3.5 13.8 9 19.5 11l-5.7 2L12 18.5 10.2 13 4.5 11l5.7-2L12 3.5Z" /></Svg>);
}
export function UserIcon(props: IconProps) {
  return (<Svg {...props}><circle cx="12" cy="8.5" r="3.5" /><path d="M5 20a7 7 0 0 1 14 0" /></Svg>);
}
export function MenuIcon(props: IconProps) {
  return (<Svg {...props}><path d="M4 7h16M4 12h16M4 17h16" /></Svg>);
}

export function GearIcon(props: IconProps) {
  return (
    <Svg {...props}>
      <circle cx="12" cy="12" r="3.2" />
      <path d="M19.2 12c0-.4 0-.8-.1-1.2l1.9-1.4-1.9-3.3-2.2.8a7.2 7.2 0 0 0-2-1.2L14.4 3h-4.8l-.5 2.7a7.2 7.2 0 0 0-2 1.2l-2.2-.8-1.9 3.3 1.9 1.4a7.4 7.4 0 0 0 0 2.4l-1.9 1.4 1.9 3.3 2.2-.8c.6.5 1.3.9 2 1.2l.5 2.7h4.8l.5-2.7c.7-.3 1.4-.7 2-1.2l2.2.8 1.9-3.3-1.9-1.4c.1-.4.1-.8.1-1.2Z" />
    </Svg>
  );
}
