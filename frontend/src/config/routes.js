import {
  LayoutDashboard,
  Camera,
  History,
  Bell,
  Cpu,
  MapPin,
  ChartNoAxesCombined,
  Settings,
} from "lucide-react";

export const APP_ROUTES = [
  {
    path: "/",
    label: "Dashboard",
    title: "Farm Safety Dashboard",
    subtitle: "Real-time crop protection status, active alerts, and system readiness",
    breadcrumb: "Dashboard",
    group: "MAIN MENU",
    icon: LayoutDashboard,
  },
  {
    path: "/live",
    label: "Live Monitoring",
    title: "Live AI Monitoring",
    subtitle: "Backend-managed camera stream with real-time YOLO wildlife overlays",
    breadcrumb: "Live Monitoring",
    group: "MAIN MENU",
    icon: Camera,
  },
  {
    path: "/detections",
    label: "Detection History",
    title: "Detection History",
    subtitle: "Filterable archive of wildlife detections recorded in PostgreSQL",
    breadcrumb: "Detection History",
    group: "MAIN MENU",
    icon: History,
  },
  {
    path: "/alerts",
    label: "Animal Alerts",
    title: "Animal Alerts",
    subtitle: "Review active wildlife intrusions, acknowledge threats, and resolve incidents",
    breadcrumb: "Animal Alerts",
    group: "MAIN MENU",
    icon: Bell,
    showAlertBadge: true,
  },
  {
    path: "/devices",
    label: "IoT Devices",
    title: "IoT Devices & ESP32",
    subtitle: "Manual ESP32 deterrent controls and registered hardware field nodes",
    breadcrumb: "IoT Devices",
    group: "FARM MANAGEMENT",
    icon: Cpu,
  },
  {
    path: "/zones",
    label: "Farm Zones",
    title: "Farm Perimeter Zones",
    subtitle: "Protected crop sectors, vulnerability details, and boundary records",
    breadcrumb: "Farm Zones",
    group: "FARM MANAGEMENT",
    icon: MapPin,
  },
  {
    path: "/analytics",
    label: "Analytics & Reports",
    title: "Analytics & Reports",
    subtitle: "Wildlife species breakdown and intrusion threat-level trends",
    breadcrumb: "Analytics & Reports",
    group: "FARM MANAGEMENT",
    icon: ChartNoAxesCombined,
  },
  {
    path: "/settings",
    label: "Settings",
    title: "Settings & Diagnostics",
    subtitle: "Theme preferences, farmer account session, and backend API verification",
    breadcrumb: "Settings",
    group: "FARM MANAGEMENT",
    icon: Settings,
  },
];

export const MENU_GROUPS = [
  {
    title: "MAIN MENU",
    items: APP_ROUTES.filter((route) => route.group === "MAIN MENU"),
  },
  {
    title: "FARM MANAGEMENT",
    items: APP_ROUTES.filter((route) => route.group === "FARM MANAGEMENT"),
  },
];

export function getRouteMeta(pathname) {
  const exact = APP_ROUTES.find((route) => route.path === pathname);
  if (exact) return exact;

  const prefix = APP_ROUTES.find(
    (route) => route.path !== "/" && pathname.startsWith(route.path)
  );
  if (prefix) return prefix;

  return {
    path: pathname,
    label: "Page Not Found",
    title: "Page Not Found",
    subtitle: "The requested farm monitoring view does not exist",
    breadcrumb: "404 Not Found",
  };
}
