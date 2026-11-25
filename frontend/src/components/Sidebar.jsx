import React from "react";
import {
  ShieldCheck,
  LayoutDashboard,
  Camera,
  History,
  Bell,
  Cpu,
  MapPin,
  ChartNoAxesCombined,
  Settings,
  ChevronLeft,
  ChevronRight,
  Leaf,
} from "lucide-react";

const menuGroups = [
  {
    title: "MAIN MENU",
    items: [
      { label: "Dashboard", icon: LayoutDashboard },
      { label: "Live Monitoring", icon: Camera },
      { label: "Detection History", icon: History },
      { label: "Alerts", icon: Bell },
    ],
  },
  {
    title: "FARM MANAGEMENT",
    items: [
      { label: "IoT Devices", icon: Cpu },
      { label: "Farm Zones", icon: MapPin },
      { label: "Analytics & Reports", icon: ChartNoAxesCombined },
      { label: "Settings", icon: Settings },
    ],
  },
];

export default function Sidebar({
  activePage,
  setActivePage,
  collapsed,
  setCollapsed,
}) {
  return (
    <aside className={`sidebar ${collapsed ? "sidebar-collapsed" : ""}`}>
      <div className="sidebar-brand">
        <div className="sidebar-logo">
          <ShieldCheck size={25} />
        </div>

        {!collapsed && (
          <div>
            <h2>SMART CROP</h2>
            <span>PROTECTION SYSTEM</span>
          </div>
        )}
      </div>

      <button
        className="sidebar-toggle"
        onClick={() => setCollapsed(!collapsed)}
        title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
      >
        {collapsed ? <ChevronRight size={18} /> : <ChevronLeft size={18} />}
      </button>

      <nav className="sidebar-navigation">
        {menuGroups.map((group) => (
          <div className="sidebar-group" key={group.title}>
            {!collapsed && <p className="sidebar-group-title">{group.title}</p>}

            {group.items.map((item) => {
              const Icon = item.icon;
              const isActive = activePage === item.label;

              return (
                <button
                  key={item.label}
                  className={`sidebar-item ${isActive ? "active" : ""}`}
                  onClick={() => {
                    setActivePage(item.label);

                    const sectionIds = {
                      Dashboard: "dashboard-overview",
                      "Live Monitoring": "live-monitoring",
                      "Detection History": "detection-history",
                      "Analytics & Reports": "analytics",
                      Alerts: "alerts-management",
                    };

                    const targetId = sectionIds[item.label];

                    if (targetId) {
                      document.getElementById(targetId)?.scrollIntoView({
                        behavior: "smooth",
                        block: "start",
                      });
                    }
                  }}
                  title={collapsed ? item.label : ""}
                >
                  <Icon size={20} />

                  {!collapsed && <span>{item.label}</span>}
                </button>
              );
            })}
          </div>
        ))}
      </nav>

      <div className="sidebar-footer">
        <Leaf size={18} />
        {!collapsed && <span>Smart Agriculture</span>}
      </div>
    </aside>
  );
}
