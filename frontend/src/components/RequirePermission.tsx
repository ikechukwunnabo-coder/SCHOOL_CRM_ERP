import { useAuth } from "../auth/AuthContext";
import { can, hasAnyRole, type ModuleKey } from "../auth/permissions";

export function RequirePermission({
  module,
  roles,
  children,
}: {
  module: ModuleKey;
  roles?: string[];
  children: React.ReactNode;
}) {
  const { user } = useAuth();
  const allowed = can(user, module, "view") && (!roles || hasAnyRole(user, roles));
  if (!allowed) {
    return (
      <section className="card">
        <h2>Not available</h2>
        <p className="muted">Your role does not have access to this module.</p>
      </section>
    );
  }
  return <>{children}</>;
}
