import React from "react";
import { Link } from "react-router-dom";
import { Compass, ArrowLeft } from "lucide-react";

export default function NotFoundPage() {
  return (
    <section className="surface-card not-found-card">
      <div className="not-found-icon">
        <Compass size={34} />
      </div>
      <h2>Page Not Found</h2>
      <p>
        The farm monitoring view you requested does not exist or has moved.
      </p>
      <Link to="/" className="btn btn-primary">
        <ArrowLeft size={16} /> Return to Dashboard
      </Link>
    </section>
  );
}
