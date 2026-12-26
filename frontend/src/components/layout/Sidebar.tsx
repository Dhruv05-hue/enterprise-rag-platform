
import { NavLink } from "react-router-dom";

const navigationItems = [
  {
    label: "Dashboard",
    path: "/dashboard",
    icon: "◫",
  },
  {
    label: "Documents",
    path: "/documents",
    icon: "▤",
  },
  {
    label: "Organizations",
    path: "/organizations",
    icon: "♧",
  },
  {
    label: "AI Chat",
    path: "/chat",
    icon: "◎",
  },
];

export default function Sidebar() {
  return (
    <aside className="hidden w-64 shrink-0 flex-col border-r border-white/[0.07] bg-[#0B1426] md:flex">
      {/* Brand */}
      <div className="flex h-20 items-center gap-3 border-b border-white/[0.07] px-6">
        <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-blue-600 text-xl font-bold shadow-lg shadow-blue-600/20">
          N
        </div>

        <div>
          <h1 className="text-lg font-bold tracking-wide text-white">
            Northstar
          </h1>
          <p className="text-[10px] font-medium uppercase tracking-[0.2em] text-slate-500">
            Document Intelligence
          </p>
        </div>
      </div>

      {/* Navigation */}
      <nav className="flex-1 space-y-2 px-4 py-7">
        <p className="mb-4 px-3 text-[10px] font-semibold uppercase tracking-[0.18em] text-slate-500">
          Workspace
        </p>

        {navigationItems.map((item) => (
          <NavLink
            key={item.path}
            to={item.path}
            className={({ isActive }) =>
              `group flex items-center gap-3 rounded-xl px-4 py-3 text-sm font-medium transition-all duration-200 ${
                isActive
                  ? "border border-blue-400/15 bg-blue-500/15 text-blue-300 shadow-lg shadow-blue-950/20"
                  : "border border-transparent text-slate-400 hover:bg-white/[0.04] hover:text-white"
              }`
            }
          >
            {({ isActive }) => (
              <>
                <span
                  className={`flex h-7 w-7 items-center justify-center rounded-lg text-lg ${
                    isActive
                      ? "bg-blue-500/15 text-blue-300"
                      : "text-slate-500 group-hover:text-slate-300"
                  }`}
                >
                  {item.icon}
                </span>

                <span>{item.label}</span>

                {isActive && (
                  <span className="ml-auto h-1.5 w-1.5 rounded-full bg-blue-400" />
                )}
              </>
            )}
          </NavLink>
        ))}
      </nav>

      {/* Bottom section */}
      <div className="border-t border-white/[0.07] p-4">
        <NavLink
          to="/settings"
          className={({ isActive }) =>
            `flex items-center gap-3 rounded-xl px-4 py-3 text-sm font-medium transition-colors ${
              isActive
                ? "bg-blue-500/15 text-blue-300"
                : "text-slate-400 hover:bg-white/[0.04] hover:text-white"
            }`
          }
        >
          <span className="text-lg">⚙</span>
          <span>Settings</span>
        </NavLink>

        <div className="mt-5 rounded-xl border border-white/[0.06] bg-white/[0.025] p-3">
          <p className="text-xs font-semibold text-slate-300">
            Northstar AI
          </p>
          <p className="mt-1 text-[11px] leading-relaxed text-slate-500">
            Intelligent document analysis and retrieval.
          </p>
        </div>
      </div>
    </aside>
  );
}
