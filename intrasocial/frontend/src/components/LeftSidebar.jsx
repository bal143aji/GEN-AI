import React from "react";
import {
  Home,
  Compass,
  Bell,
  MessageSquare,
  Bookmark,
  Users,
  Image as ImageIcon,
  Contact,
  User,
  Settings,
  Plus,
  Zap,
  X,
} from "lucide-react";
import Avatar from "./Avatar";

const NAV_ITEMS = [
  { id: "home", label: "Home", icon: Home },
  { id: "explore", label: "Explore", icon: Compass },
  { id: "notifications", label: "Notifications", icon: Bell },
  { id: "messages", label: "Messages", icon: MessageSquare },
  { id: "bookmarks", label: "Bookmarks", icon: Bookmark },
  { id: "communities", label: "Communities", icon: Users },
  { id: "media", label: "Media", icon: ImageIcon },
  { id: "directory", label: "Team Directory", icon: Contact },
  { id: "profile", label: "Profile", icon: User },
  { id: "settings", label: "Settings", icon: Settings },
];

export default function LeftSidebar({
  user,
  activePage,
  onNavigate,
  unreadCount,
  onOpenCreate,
  mobileOpen,
  onCloseMobile,
}) {
  const sidebarBody = (
    <div className="flex flex-col h-full bg-white dark:bg-slate-900 border-r border-slate-200 dark:border-slate-800 p-5">
      <div className="flex items-center justify-between mb-6">
        <div className="flex items-center gap-2.5">
          <div className="w-9 h-9 rounded-xl bg-[#0878F9] flex items-center justify-center text-white shadow-sm">
            <Zap className="w-5 h-5 fill-white" />
          </div>
          <div className="flex items-center gap-2">
            <span className="text-lg font-bold tracking-tight text-slate-900 dark:text-white">
              IntraSocial
            </span>
            <span className="text-[11px] font-bold px-2 py-0.5 rounded-full bg-blue-50 text-[#0878F9] border border-blue-200 dark:bg-blue-950 dark:border-blue-800">
              LAN
            </span>
          </div>
        </div>
        {mobileOpen && (
          <button
            type="button"
            onClick={onCloseMobile}
            className="lg:hidden p-1.5 rounded-lg text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800"
          >
            <X className="w-5 h-5" />
          </button>
        )}
      </div>

      <button
        type="button"
        onClick={() => {
          onNavigate("profile");
          onCloseMobile?.();
        }}
        className="flex items-center gap-3 p-3 rounded-2xl bg-slate-50 dark:bg-slate-800/70 border border-slate-200/80 dark:border-slate-700/70 mb-5 text-left hover:border-[#0878F9]/40 transition"
      >
        <Avatar displayName={user.display_name} username={user.username} size="md" online />
        <div className="min-w-0 flex-1">
          <div className="text-sm font-semibold text-slate-900 dark:text-white truncate">
            {user.display_name}
          </div>
          <div className="text-xs text-slate-500 dark:text-slate-400 truncate">
            @{user.username} · Online
          </div>
        </div>
      </button>

      <nav className="flex-1 space-y-1 overflow-y-auto no-scrollbar pr-1">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const isActive = activePage === item.id;
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => {
                onNavigate(item.id);
                onCloseMobile?.();
              }}
              className={`w-full flex items-center justify-between px-3.5 py-2.5 rounded-xl text-sm font-medium transition ${
                isActive
                  ? "bg-[#0878F9] text-white shadow-sm"
                  : "text-slate-700 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800"
              }`}
            >
              <span className="flex items-center gap-3">
                <Icon className="w-[18px] h-[18px]" />
                <span>{item.label}</span>
              </span>
              {item.id === "notifications" && unreadCount > 0 && (
                <span
                  className={`text-[11px] font-bold px-2 py-0.5 rounded-full ${
                    isActive
                      ? "bg-white text-[#0878F9]"
                      : "bg-[#0878F9] text-white"
                  }`}
                >
                  {unreadCount}
                </span>
              )}
            </button>
          );
        })}
      </nav>

      <button
        type="button"
        onClick={() => {
          onOpenCreate();
          onCloseMobile?.();
        }}
        className="mt-4 w-full py-3 rounded-xl bg-[#0878F9] hover:bg-blue-600 text-white font-semibold text-sm flex items-center justify-center gap-2 shadow-sm transition"
      >
        <Plus className="w-4 h-4" />
        Create Post
      </button>
    </div>
  );

  return (
    <>
      <aside className="hidden lg:block w-[320px] shrink-0 h-screen sticky top-0">
        {sidebarBody}
      </aside>
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div className="fixed inset-0 bg-slate-900/40 backdrop-blur-xs" onClick={onCloseMobile} />
          <div className="relative w-[300px] max-w-[85vw] h-full z-10">{sidebarBody}</div>
        </div>
      )}
    </>
  );
}

