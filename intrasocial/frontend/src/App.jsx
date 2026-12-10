import React, { useEffect, useState } from "react";
import { Menu, Zap, Plus, Search, Sun, Moon } from "lucide-react";
import AuthScreen from "./components/AuthScreen";
import LeftSidebar from "./components/LeftSidebar";
import RightSidebar from "./components/RightSidebar";
import StoriesBar from "./components/StoriesBar";
import CreatePostCard from "./components/CreatePostCard";
import PostCard from "./components/PostCard";
import {
  BookmarksPage,
  CommunitiesPage,
  DirectoryPage,
  ExplorePage,
  MediaGalleryPage,
  MessagesPage,
  NotificationsPage,
  ProfilePage,
  SettingsPage,
} from "./components/Pages";
import { apiRequest } from "./lib/api";

export default function App() {
  const [auth, setAuth] = useState(null);
  const [activePage, setActivePage] = useState("home");
  const [feedTab, setFeedTab] = useState("for_you");
  const [activeTag, setActiveTag] = useState("");
  const [searchQuery, setSearchQuery] = useState("");
  const [darkMode, setDarkMode] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const [posts, setPosts] = useState([]);
  const [hasMore, setHasMore] = useState(false);
  const [nextOffset, setNextOffset] = useState(0);
  const [stories, setStories] = useState([]);
  const [users, setUsers] = useState([]);
  const [trends, setTrends] = useState([]);
  const [pulse, setPulse] = useState(null);
  const [lanInfo, setLanInfo] = useState(null);
  const [notifications, setNotifications] = useState({ unread_count: 0, items: [] });
  const [messagePeer, setMessagePeer] = useState(null);
  const [wsTick, setWsTick] = useState(0);

  useEffect(() => {
    document.documentElement.classList.toggle("dark", darkMode);
  }, [darkMode]);

  async function loadFeed({ reset = true, tab = feedTab, tag = activeTag, q = searchQuery } = {}) {
    if (!auth) return;
    const cursor = reset ? 0 : nextOffset;
    const params = new URLSearchParams({
      cursor: String(cursor),
      batch_size: "8",
      tab,
    });
    if (tag) params.set("tag", tag);
    if (q) params.set("q", q);
    const data = await apiRequest(`/api/posts/feed?${params.toString()}`, {
      token: auth.token,
    });
    setPosts((prev) => (reset ? data.posts : [...prev, ...data.posts]));
    setHasMore(data.has_more);
    setNextOffset(data.next_offset);
  }

  async function loadDashboard() {
    if (!auth) return;
    const [feedRes, storiesRes, usersRes, trendsRes, pulseRes, notifRes, lanRes] =
      await Promise.all([
        apiRequest(`/api/posts/feed?cursor=0&batch_size=8&tab=${feedTab}`, { token: auth.token }),
        apiRequest("/api/stories", { token: auth.token }),
        apiRequest("/api/users", { token: auth.token }),
        apiRequest("/api/trends", { token: auth.token }),
        apiRequest("/api/lan/pulse", { token: auth.token }),
        apiRequest("/api/notifications", { token: auth.token }),
        apiRequest("/api/lan/info", { token: auth.token }),
      ]);
    setPosts(feedRes.posts);
    setHasMore(feedRes.has_more);
    setNextOffset(feedRes.next_offset);
    setStories(storiesRes);
    setUsers(usersRes);
    setTrends(trendsRes);
    setPulse(pulseRes);
    setNotifications(notifRes);
    setLanInfo(lanRes);
  }

  useEffect(() => {
    if (!auth) return;
    loadDashboard();

    const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
    const ws = new WebSocket(`${proto}//${window.location.host}/ws?token=${encodeURIComponent(auth.token)}`);
    ws.onmessage = (evt) => {
      try {
        const msg = JSON.parse(evt.data);
        if (msg.type === "presence") {
          apiRequest("/api/lan/pulse", { token: auth.token }).then(setPulse).catch(() => {});
          apiRequest("/api/users", { token: auth.token }).then(setUsers).catch(() => {});
        } else if (msg.type === "new_message" || msg.type === "new_post") {
          setWsTick((t) => t + 1);
          apiRequest("/api/notifications", { token: auth.token }).then(setNotifications).catch(() => {});
        }
      } catch {
        // ignore malformed frames
      }
    };
    return () => ws.close();
  }, [auth]);

  useEffect(() => {
    if (!auth) return;
    loadFeed({ reset: true, tab: feedTab, tag: activeTag, q: searchQuery });
  }, [feedTab, activeTag, searchQuery]);

  async function handleToggleFollow(targetUsername) {
    const res = await apiRequest(`/api/users/${targetUsername}/follow`, {
      method: "POST",
      token: auth.token,
    });
    setUsers((prev) =>
      prev.map((u) =>
        u.username === targetUsername ? { ...u, following_by_viewer: res.following } : u
      )
    );
    if (feedTab === "following") {
      loadFeed({ reset: true });
    }
  }

  if (!auth) {
    return <AuthScreen onAuthenticated={setAuth} />;
  }

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-slate-100 flex">
      {/* Left Fixed Sidebar (320px) */}
      <LeftSidebar
        user={auth.user}
        activePage={activePage}
        onNavigate={setActivePage}
        unreadCount={notifications.unread_count}
        onOpenCreate={() => setActivePage("create")}
        mobileOpen={mobileMenuOpen}
        onCloseMobile={() => setMobileMenuOpen(false)}
      />

      {/* Center Section (Flexible Main Feed) */}
      <main className="flex-1 min-w-0">
        {/* Mobile/Tablet Header */}
        <header className="lg:hidden sticky top-0 z-30 bg-white/95 dark:bg-slate-900/95 backdrop-blur-xs border-b border-slate-200 dark:border-slate-800 px-4 py-3 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <button
              type="button"
              onClick={() => setMobileMenuOpen(true)}
              className="p-1.5 rounded-lg text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800"
            >
              <Menu className="w-5 h-5" />
            </button>
            <div className="flex items-center gap-1.5">
              <div className="w-7 h-7 rounded-lg bg-[#0878F9] flex items-center justify-center text-white">
                <Zap className="w-4 h-4 fill-white" />
              </div>
              <span className="font-bold text-base">IntraSocial</span>
              <span className="text-[10px] font-bold px-1.5 py-0.5 rounded-full bg-blue-50 text-[#0878F9]">
                LAN
              </span>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => setDarkMode((d) => !d)}
              className="p-2 rounded-lg text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800"
            >
              {darkMode ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
            </button>
            <button
              type="button"
              onClick={() => setActivePage("create")}
              className="px-3 py-1.5 rounded-xl bg-[#0878F9] text-white text-xs font-semibold flex items-center gap-1"
            >
              <Plus className="w-3.5 h-3.5" /> Post
            </button>
          </div>
        </header>

        <div className="max-w-2xl mx-auto px-3 sm:px-6 py-5 space-y-5">
          {activePage === "home" && (
            <>
              {/* Home Top Navigation: For You / Following */}
              <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl px-5 pt-4 shadow-xs">
                <div className="flex items-center justify-between mb-3">
                  <h1 className="text-lg font-bold text-slate-900 dark:text-white">Home</h1>
                  {activeTag && (
                    <button
                      type="button"
                      onClick={() => setActiveTag("")}
                      className="text-xs font-semibold px-2.5 py-1 rounded-full bg-blue-50 text-[#0878F9]"
                    >
                      #{activeTag} ×
                    </button>
                  )}
                </div>
                <div className="flex gap-8 border-t border-slate-100 dark:border-slate-800 pt-1">
                  {[
                    { id: "for_you", label: "For You" },
                    { id: "following", label: "Following" },
                  ].map((t) => (
                    <button
                      key={t.id}
                      type="button"
                      onClick={() => setFeedTab(t.id)}
                      className={`relative py-2.5 text-sm font-semibold transition ${
                        feedTab === t.id
                          ? "text-[#0878F9]"
                          : "text-slate-500 hover:text-slate-800 dark:text-slate-400"
                      }`}
                    >
                      {t.label}
                      {feedTab === t.id && (
                        <span className="absolute bottom-0 inset-x-0 h-[3px] rounded-full bg-[#0878F9]" />
                      )}
                    </button>
                  ))}
                </div>
              </div>

              {/* Mobile Search */}
              <div className="xl:hidden relative">
                <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
                <input
                  type="text"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="Search IntraSocial..."
                  className="w-full pl-10 pr-4 py-2.5 text-sm rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800"
                />
              </div>

              {/* Stories */}
              <StoriesBar
                user={auth.user}
                stories={stories}
                token={auth.token}
                onStoryCreated={() =>
                  apiRequest("/api/stories", { token: auth.token }).then(setStories)
                }
              />

              {/* Create Post Card */}
              <CreatePostCard
                user={auth.user}
                token={auth.token}
                onPostCreated={(newPost) => {
                  setPosts((prev) => [newPost, ...prev]);
                  apiRequest("/api/trends", { token: auth.token }).then(setTrends);
                }}
              />

              {/* Social Feed Posts */}
              <div className="space-y-4">
                {posts.length === 0 ? (
                  <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-8 text-center text-sm text-slate-500">
                    No posts match the current filter.
                  </div>
                ) : (
                  posts.map((post) => (
                    <PostCard
                      key={post.post_id}
                      post={post}
                      currentUser={auth.user}
                      token={auth.token}
                      onTagClick={(tag) => setActiveTag(tag)}
                      onPostUpdated={(updated) =>
                        setPosts((prev) =>
                          prev.map((p) => (p.post_id === updated.post_id ? updated : p))
                        )
                      }
                      onPostDeleted={(id) =>
                        setPosts((prev) => prev.filter((p) => p.post_id !== id))
                      }
                    />
                  ))
                )}

                {hasMore && (
                  <button
                    type="button"
                    onClick={() => loadFeed({ reset: false })}
                    className="w-full py-2.5 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 text-sm font-semibold text-[#0878F9] hover:bg-slate-50 dark:hover:bg-slate-800 transition"
                  >
                    Load More Posts
                  </button>
                )}
              </div>
            </>
          )}

          {activePage === "create" && (
            <CreatePostCard
              user={auth.user}
              token={auth.token}
              onPostCreated={(newPost) => {
                setPosts((prev) => [newPost, ...prev]);
                setActivePage("home");
              }}
            />
          )}

          {activePage === "explore" && (
            <ExplorePage
              posts={posts}
              trends={trends}
              currentUser={auth.user}
              token={auth.token}
              onSelectTag={(tag) => {
                setActiveTag(tag);
                setActivePage("home");
              }}
              onPostUpdated={(u) =>
                setPosts((prev) => prev.map((p) => (p.post_id === u.post_id ? u : p)))
              }
              onPostDeleted={(id) =>
                setPosts((prev) => prev.filter((p) => p.post_id !== id))
              }
            />
          )}

          {activePage === "notifications" && (
            <NotificationsPage
              token={auth.token}
              notifications={notifications}
              onRefresh={() =>
                apiRequest("/api/notifications", { token: auth.token }).then(setNotifications)
              }
            />
          )}

          {activePage === "messages" && (
            <MessagesPage
              user={auth.user}
              token={auth.token}
              privateKey={auth.privateKey}
              initialPeer={messagePeer}
              wsTick={wsTick}
            />
          )}

          {activePage === "bookmarks" && (
            <BookmarksPage
              token={auth.token}
              currentUser={auth.user}
              onSelectTag={(tag) => {
                setActiveTag(tag);
                setActivePage("home");
              }}
              onPostUpdated={(u) =>
                setPosts((prev) => prev.map((p) => (p.post_id === u.post_id ? u : p)))
              }
              onPostDeleted={(id) =>
                setPosts((prev) => prev.filter((p) => p.post_id !== id))
              }
            />
          )}

          {activePage === "communities" && <CommunitiesPage token={auth.token} />}
          {activePage === "media" && <MediaGalleryPage posts={posts} />}
          {activePage === "directory" && (
            <DirectoryPage
              users={users}
              currentUser={auth.user}
              onToggleFollow={handleToggleFollow}
              onMessageUser={(uname) => {
                setMessagePeer(uname);
                setActivePage("messages");
              }}
            />
          )}
          {activePage === "profile" && (
            <ProfilePage
              user={auth.user}
              posts={posts}
              lanInfo={lanInfo}
              token={auth.token}
              onUserUpdated={(u) => setAuth((prev) => ({ ...prev, user: u }))}
              onTagClick={(tag) => {
                setActiveTag(tag);
                setActivePage("home");
              }}
              onPostUpdated={(u) =>
                setPosts((prev) => prev.map((p) => (p.post_id === u.post_id ? u : p)))
              }
              onPostDeleted={(id) =>
                setPosts((prev) => prev.filter((p) => p.post_id !== id))
              }
            />
          )}
          {activePage === "settings" && (
            <SettingsPage
              user={auth.user}
              lanInfo={lanInfo}
              darkMode={darkMode}
              onToggleDark={() => setDarkMode((d) => !d)}
              token={auth.token}
              onSignOut={() => setAuth(null)}
            />
          )}
        </div>
      </main>

      {/* Right Sidebar (470px) */}
      <RightSidebar
        user={auth.user}
        darkMode={darkMode}
        onToggleDark={() => setDarkMode((d) => !d)}
        searchQuery={searchQuery}
        onSearchChange={setSearchQuery}
        unreadCount={notifications.unread_count}
        onNavigate={setActivePage}
        pulse={pulse}
        trends={trends}
        users={users}
        onSelectTag={(tag) => {
          setActiveTag(tag);
          setActivePage("home");
        }}
        onToggleFollow={handleToggleFollow}
        onSignOut={() => setAuth(null)}
      />
    </div>
  );
}

