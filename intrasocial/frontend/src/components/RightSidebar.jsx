import React, { useState } from "react";
import {
  Search,
  Bell,
  Sun,
  Moon,
  ChevronDown,
  MoreHorizontal,
  LogOut,
  User as UserIcon,
  Settings,
  Radio,
} from "lucide-react";
import Avatar from "./Avatar";

export default function RightSidebar({
  user,
  darkMode,
  onToggleDark,
  searchQuery,
  onSearchChange,
  unreadCount,
  onNavigate,
  pulse,
  trends,
  users,
  onSelectTag,
  onToggleFollow,
  onSignOut,
}) {
  const [menuOpen, setMenuOpen] = useState(false);
  const [showAllSuggested, setShowAllSuggested] = useState(false);

  const suggested = users.filter((u) => u.username !== user.username);
  const priorityNames = ["arun", "poornima", "gokul"];
  const orderedSuggested = [
    ...suggested.filter((u) => priorityNames.includes(u.username)),
    ...suggested.filter((u) => !priorityNames.includes(u.username)),
  ];
  const visibleSuggested = showAllSuggested ? orderedSuggested : orderedSuggested.slice(0, 3);

  const onlineUsers = pulse?.online_users || [];
  const extraOnline = Math.max(0, onlineUsers.length - 4);

  return (
    <aside className="hidden xl:block w-[470px] shrink-0 h-screen sticky top-0 overflow-y-auto no-scrollbar border-l border-slate-200 dark:border-slate-800 bg-slate-50/60 dark:bg-slate-950 p-5 space-y-5">
      {/* Top Bar: Search + Notification + Theme + Profile */}
      <div className="flex items-center gap-2.5">
        <div className="relative flex-1">
          <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => onSearchChange(e.target.value)}
            placeholder="Search IntraSocial"
            className="w-full pl-10 pr-4 py-2.5 text-sm rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-[#0878F9]"
          />
        </div>
        <button
          type="button"
          onClick={() => onNavigate("notifications")}
          className="relative p-2.5 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 text-slate-600 dark:text-slate-300 hover:border-[#0878F9]/50 transition"
          title="Notifications"
        >
          <Bell className="w-4 h-4" />
          {unreadCount > 0 && (
            <span className="absolute -top-1 -right-1 w-4 h-4 rounded-full bg-[#0878F9] text-white text-[10px] font-bold flex items-center justify-center">
              {unreadCount}
            </span>
          )}
        </button>
        <button
          type="button"
          onClick={onToggleDark}
          className="p-2.5 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 text-slate-600 dark:text-slate-300 hover:border-[#0878F9]/50 transition"
          title="Toggle Theme"
        >
          {darkMode ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
        </button>
        <div className="relative">
          <button
            type="button"
            onClick={() => setMenuOpen((v) => !v)}
            className="flex items-center gap-1.5 p-1 pr-2 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 hover:border-[#0878F9]/50 transition"
          >
            <Avatar displayName={user.display_name} username={user.username} size="sm" />
            <ChevronDown className="w-3.5 h-3.5 text-slate-500" />
          </button>
          {menuOpen && (
            <div className="absolute right-0 mt-2 w-48 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl shadow-lg py-1.5 z-30">
              <button
                type="button"
                onClick={() => { setMenuOpen(false); onNavigate("profile"); }}
                className="w-full px-3.5 py-2 text-xs font-medium text-slate-700 dark:text-slate-200 hover:bg-slate-50 dark:hover:bg-slate-800 flex items-center gap-2"
              >
                <UserIcon className="w-3.5 h-3.5" /> View Profile
              </button>
              <button
                type="button"
                onClick={() => { setMenuOpen(false); onNavigate("settings"); }}
                className="w-full px-3.5 py-2 text-xs font-medium text-slate-700 dark:text-slate-200 hover:bg-slate-50 dark:hover:bg-slate-800 flex items-center gap-2"
              >
                <Settings className="w-3.5 h-3.5" /> Settings
              </button>
              <div className="my-1 border-t border-slate-100 dark:border-slate-800" />
              <button
                type="button"
                onClick={() => { setMenuOpen(false); onSignOut(); }}
                className="w-full px-3.5 py-2 text-xs font-medium text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-950/30 flex items-center gap-2"
              >
                <LogOut className="w-3.5 h-3.5" /> Sign Out
              </button>
            </div>
          )}
        </div>
      </div>

      {/* LAN Pulse Card */}
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-4 shadow-xs">
        <div className="flex items-center justify-between mb-3">
          <div className="flex items-center gap-2">
            <Radio className="w-4 h-4 text-[#0878F9]" />
            <h3 className="text-sm font-bold text-slate-900 dark:text-white">LAN Pulse</h3>
          </div>
          <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-emerald-700 bg-emerald-50 border border-emerald-200 px-2.5 py-0.5 rounded-full dark:bg-emerald-950 dark:text-emerald-300 dark:border-emerald-800">
            <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse" />
            Online Now
          </span>
        </div>
        <div className="flex items-center justify-between">
          <div>
            <div className="text-2xl font-bold text-slate-900 dark:text-white">
              {pulse?.online_count || 1} <span className="text-xs font-medium text-slate-500">/ {pulse?.total_users || users.length} active</span>
            </div>
            <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
              Private LAN subnet healthy
            </p>
          </div>
          <div className="flex items-center -space-x-2">
            {onlineUsers.slice(0, 4).map((ou) => (
              <div key={ou.username} className="ring-2 ring-white dark:ring-slate-900 rounded-full">
                <Avatar displayName={ou.display_name} username={ou.username} size="sm" />
              </div>
            ))}
            {extraOnline > 0 && (
              <div className="w-9 h-9 rounded-full bg-slate-100 dark:bg-slate-800 border-2 border-white dark:border-slate-900 flex items-center justify-center text-xs font-bold text-slate-700 dark:text-slate-200">
                +{extraOnline}
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Trending in LAN */}
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-4 shadow-xs">
        <div className="flex items-center justify-between mb-3">
          <h3 className="text-sm font-bold text-slate-900 dark:text-white">Trending in LAN</h3>
          <button
            type="button"
            onClick={() => onSelectTag("")}
            className="text-xs font-semibold text-[#0878F9] hover:underline"
          >
            Clear filter
          </button>
        </div>
        <div className="space-y-2.5">
          {trends.slice(0, 5).map((item) => (
            <div
              key={item.tag}
              className="flex items-center justify-between p-2 rounded-xl hover:bg-slate-50 dark:hover:bg-slate-800/70 transition group"
            >
              <button
                type="button"
                onClick={() => onSelectTag(item.tag)}
                className="text-left flex-1"
              >
                <div className="text-sm font-semibold text-slate-900 dark:text-white group-hover:text-[#0878F9]">
                  #{item.tag}
                </div>
                <div className="text-xs text-slate-500 dark:text-slate-400">
                  {item.post_count} {item.post_count === 1 ? "post" : "posts"}
                </div>
              </button>
              <button
                type="button"
                onClick={() => onSelectTag(item.tag)}
                className="p-1.5 rounded-lg text-slate-400 hover:text-slate-600 hover:bg-slate-100 dark:hover:bg-slate-800"
              >
                <MoreHorizontal className="w-4 h-4" />
              </button>
            </div>
          ))}
        </div>
      </div>

      {/* Who to Follow */}
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-4 shadow-xs">
        <div className="flex items-center justify-between mb-3">
          <h3 className="text-sm font-bold text-slate-900 dark:text-white">Who to Follow</h3>
          <button
            type="button"
            onClick={() => setShowAllSuggested((v) => !v)}
            className="text-xs font-semibold text-[#0878F9] hover:underline"
          >
            {showAllSuggested ? "Show Less" : "Show More"}
          </button>
        </div>
        <div className="space-y-3">
          {visibleSuggested.map((peer) => (
            <div key={peer.username} className="flex items-center justify-between gap-3">
              <div className="flex items-center gap-2.5 min-w-0">
                <Avatar
                  displayName={peer.display_name}
                  username={peer.username}
                  size="sm"
                  online={peer.is_online}
                />
                <div className="min-w-0">
                  <div className="text-sm font-semibold text-slate-900 dark:text-white truncate">
                    {peer.display_name}
                  </div>
                  <div className="text-xs text-slate-500 dark:text-slate-400 truncate">
                    @{peer.username} · {peer.department}
                  </div>
                </div>
              </div>
              <button
                type="button"
                onClick={() => onToggleFollow(peer.username)}
                className={`px-3.5 py-1.5 rounded-xl text-xs font-semibold transition shrink-0 ${
                  peer.following_by_viewer
                    ? "bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-200 border border-slate-200 dark:border-slate-700"
                    : "bg-[#0878F9] hover:bg-blue-600 text-white"
                }`}
              >
                {peer.following_by_viewer ? "Following" : "Follow"}
              </button>
            </div>
          ))}
        </div>
      </div>
    </aside>
  );
}

