import React from "react";
import { useOutletContext } from "react-router-dom";
import Alerts from "../components/Alerts";

export default function AlertsPage() {
  const { fetchDashboard } = useOutletContext() || {};
  return (
    <div className="page-stack">
      <Alerts onAlertsChanged={fetchDashboard} />
    </div>
  );
}
