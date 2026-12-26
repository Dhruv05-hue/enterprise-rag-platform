
import { useState } from "react";
import { NavLink, useNavigate } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";

const mobileNavigation = [
  { label: "Dashboard", path: "/dashboard" },
  { label: "Documents", path: "/documents" },
  { label: "AI Chat", path: "/chat" },
  { label: "Settings", path: "/settings" },
];

export default function Topbar() {
  const { user, logout } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();

  const [menuOpen, setMenuOpen] = useState(false);
  const [isLoggingOut, setIsLoggingOut] = useState(false);

  const initials = user?.email?.charAt(0).toUpperCase() ?? "U";

  const handleLogout = async () => {
    if (isLoggingOut) return;

    setIsLoggingOut(true);

    try {
      await logout();

      showToast(
        "success",
        "Logged out successfully",
        "You have been securely signed out of your Northstar account."
      );

      navigate("/login", { replace: true });
    } catch (error) {
      console.error("Logout failed:", error);

      showToast(
        "error",
        "Logout failed",
        "We couldn't complete your logout request. Please try again."
      );
    } finally {
      setIsLoggingOut(false);
    }
  };

  return (
    <header className="sticky top-0 z-30 border-b border-white/[0.07] bg-[#0B1426]/90 backdrop-blur-xl">
      <div className="flex h-20 items-center justify-between px-5 lg:px-8">

        {/* Left section */}
        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={() => setMenuOpen((previous) => !previous)}
            className="rounded-lg border border-white/10 px-3 py-2 text-slate-300 hover:bg-white/[0.05] md:hidden"
            aria-label="Toggle navigation menu"
            aria-expanded={menuOpen}
          >
            {menuOpen ? "✕" : "☰"}
          </button>

          <div>
            <p className="text-sm font-semibold text-white">
              Northstar Workspace
            </p>
            <p className="hidden text-xs text-slate-500 sm:block">
              Your intelligent document workspace
            </p>
          </div>
        </div>

        {/* Right section */}
        <div className="flex items-center gap-3 sm:gap-5">
          <div className="hidden text-right sm:block">
            <p className="max-w-48 truncate text-sm font-medium text-slate-200">
              {user?.email ?? "User"}
            </p>
            <p className="text-xs text-slate-500">
              Authenticated user
            </p>
          </div>

          <div className="flex h-10 w-10 items-center justify-center rounded-full border border-blue-400/20 bg-blue-500/15 font-semibold text-blue-300">
            {initials}
          </div>

          <button
            type="button"
            onClick={handleLogout}
            disabled={isLoggingOut}
            className="rounded-lg border border-red-400/20 bg-red-500/10 px-3 py-2 text-xs font-semibold text-red-300 transition-colors hover:bg-red-500/20 disabled:cursor-not-allowed disabled:opacity-50 sm:px-4 sm:text-sm"
          >
            {isLoggingOut ? "Signing out..." : "Logout"}
          </button>
        </div>
      </div>

      {/* Mobile navigation */}
      {menuOpen && (
        <nav className="space-y-1 border-t border-white/[0.07] p-3 md:hidden">
          {mobileNavigation.map((item) => (
            <NavLink
              key={item.path}
              to={item.path}
              onClick={() => setMenuOpen(false)}
              className={({ isActive }) =>
                `block rounded-lg px-4 py-3 text-sm font-medium ${
                  isActive
                    ? "bg-blue-500/15 text-blue-300"
                    : "text-slate-400 hover:bg-white/[0.05] hover:text-white"
                }`
              }
            >
              {item.label}
            </NavLink>
          ))}
        </nav>
      )}
    </header>
  );
}
