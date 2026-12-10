import React, { useEffect, useState } from "react";
import {
  ShieldCheck,
  Send,
  RefreshCw,
  Users,
  Bookmark,
  Bell,
  Compass,
  Image as ImageIcon,
  MessageSquare,
  CheckCheck,
  Wifi,
  Sun,
  Moon,
  Lock,
} from "lucide-react";
import Avatar from "./Avatar";
import PostCard from "./PostCard";
import { apiRequest, formatTimeAgo } from "../lib/api";
import { decryptMessage, encryptMessage } from "../lib/crypto";

export function ExplorePage({ posts, trends, currentUser, token, onSelectTag, onPostUpdated, onPostDeleted }) {
  const [filterText, setFilterText] = useState("");
  const filtered = posts.filter((p) => {
    if (!filterText.trim()) return true;
    const q = filterText.toLowerCase();
    return (
      p.content.toLowerCase().includes(q) ||
      p.author_username.toLowerCase().includes(q) ||
      p.tags.some((t) => t.includes(q))
    );
  });

  return (
    <div className="space-y-4">
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-4 shadow-xs space-y-3">
        <div className="flex items-center gap-2">
          <Compass className="w-5 h-5 text-[#0878F9]" />
          <h2 className="text-base font-bold text-slate-900 dark:text-white">Explore LAN</h2>
        </div>
        <input
          type="text"
          value={filterText}
          onChange={(e) => setFilterText(e.target.value)}
          placeholder="Search hashtags, topics, or team members..."
          className="w-full px-3.5 py-2.5 text-sm rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-[#0878F9]"
        />
        <div className="flex flex-wrap gap-2">
          {trends.map((t) => (
            <button
              key={t.tag}
              type="button"
              onClick={() => onSelectTag(t.tag)}
              className="px-3 py-1 rounded-full text-xs font-semibold bg-blue-50 text-[#0878F9] border border-blue-200 hover:bg-blue-100 dark:bg-blue-950 dark:border-blue-800 transition"
            >
              #{t.tag} ({t.post_count})
            </button>
          ))}
        </div>
      </div>

      {filtered.map((post) => (
        <PostCard
          key={post.post_id}
          post={post}
          currentUser={currentUser}
          token={token}
          onTagClick={onSelectTag}
          onPostUpdated={onPostUpdated}
          onPostDeleted={onPostDeleted}
        />
      ))}
    </div>
  );
}

export function NotificationsPage({ token, notifications, onRefresh }) {
  async function markAllRead() {
    await apiRequest("/api/notifications/read", { method: "POST", token });
    onRefresh();
  }

  return (
    <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-5 shadow-xs">
      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center gap-2">
          <Bell className="w-5 h-5 text-[#0878F9]" />
          <h2 className="text-base font-bold text-slate-900 dark:text-white">Notifications</h2>
        </div>
        <button
          type="button"
          onClick={markAllRead}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-semibold bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-200 hover:bg-slate-200 transition"
        >
          <CheckCheck className="w-3.5 h-3.5 text-[#0878F9]" /> Mark all read
        </button>
      </div>

      {notifications.items.length === 0 ? (
        <p className="text-sm text-slate-500 py-6 text-center">No notifications yet.</p>
      ) : (
        <div className="space-y-2.5">
          {notifications.items.map((n) => (
            <div
              key={n.notif_id}
              className={`flex items-center justify-between p-3 rounded-xl border text-sm ${
                n.is_read
                  ? "border-slate-100 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-800/30"
                  : "border-blue-200 dark:border-blue-800 bg-blue-50/40 dark:bg-blue-950/30"
              }`}
            >
              <div>
                <div className="font-medium text-slate-900 dark:text-white">{n.message}</div>
                <div className="text-xs text-slate-400 mt-0.5">{formatTimeAgo(n.created_at)}</div>
              </div>
              {!n.is_read && <span className="w-2.5 h-2.5 rounded-full bg-[#0878F9]" />}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export function MessagesPage({ user, token, privateKey, initialPeer = null, wsTick = 0 }) {
  const [inbox, setInbox] = useState([]);
  const [selectedUsername, setSelectedUsername] = useState(initialPeer || "");
  const [thread, setThread] = useState([]);
  const [draft, setDraft] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");

  async function loadInbox() {
    const data = await apiRequest("/api/messages/inbox", { token });
    setInbox(data);
    if (!selectedUsername && data.length > 0) {
      setSelectedUsername(data[0].username);
    }
  }

  async function loadThread(peerUsername) {
    if (!peerUsername) return;
    const data = await apiRequest(`/api/messages/thread/${peerUsername}`, { token });
    setThread(data.messages || []);
  }

  useEffect(() => {
    loadInbox();
  }, [wsTick]);

  useEffect(() => {
    if (initialPeer) setSelectedUsername(initialPeer);
  }, [initialPeer]);

  useEffect(() => {
    if (selectedUsername) loadThread(selectedUsername);
  }, [selectedUsername, wsTick]);

  const peer = inbox.find((p) => p.username === selectedUsername);

  async function handleSend(e) {
    e.preventDefault();
    if (!draft.trim() || !peer) return;
    setError("");
    setSending(true);
    try {
      const envelope = encryptMessage(
        draft.trim(),
        user.user_id,
        peer.user_id,
        privateKey,
        user.public_key_pem,
        peer.public_key_pem
      );
      await apiRequest("/api/messages", {
        method: "POST",
        token,
        body: {
          recipient_username: peer.username,
          ...envelope,
        },
      });
      setDraft("");
      await loadThread(peer.username);
      await loadInbox();
    } catch (err) {
      setError(err.message || "Failed to encrypt and send message.");
    } finally {
      setSending(false);
    }
  }

  return (
    <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl shadow-xs overflow-hidden grid grid-cols-1 md:grid-cols-3 min-h-[540px]">
      {/* Inbox List */}
      <div className="border-b md:border-b-0 md:border-r border-slate-200 dark:border-slate-800 p-3 space-y-1.5 overflow-y-auto max-h-[220px] md:max-h-[600px]">
        <div className="flex items-center justify-between px-2 py-1.5">
          <span className="text-xs font-bold uppercase tracking-wider text-slate-500">
            Direct Chats
          </span>
          <button
            type="button"
            onClick={() => { loadInbox(); if (selectedUsername) loadThread(selectedUsername); }}
            className="p-1 rounded-lg text-slate-400 hover:text-[#0878F9]"
          >
            <RefreshCw className="w-3.5 h-3.5" />
          </button>
        </div>
        {inbox.map((p) => (
          <button
            key={p.username}
            type="button"
            onClick={() => setSelectedUsername(p.username)}
            className={`w-full flex items-center justify-between p-2.5 rounded-xl text-left transition ${
              selectedUsername === p.username
                ? "bg-blue-50 dark:bg-blue-950/50 border border-blue-200 dark:border-blue-800"
                : "hover:bg-slate-50 dark:hover:bg-slate-800"
            }`}
          >
            <div className="flex items-center gap-2.5 min-w-0">
              <Avatar displayName={p.display_name} username={p.username} size="sm" />
              <div className="min-w-0">
                <div className="text-xs font-bold text-slate-900 dark:text-white truncate">
                  {p.display_name}
                </div>
                <div className="text-[11px] text-slate-500 truncate">@{p.username}</div>
              </div>
            </div>
            {p.message_count > 0 && (
              <span className="text-[10px] font-bold px-1.5 py-0.5 rounded-full bg-[#0878F9] text-white">
                {p.message_count}
              </span>
            )}
          </button>
        ))}
      </div>

      {/* Chat Thread */}
      <div className="md:col-span-2 flex flex-col">
        {peer ? (
          <>
            <div className="px-4 py-3 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
              <div className="flex items-center gap-2.5">
                <Avatar displayName={peer.display_name} username={peer.username} size="sm" />
                <div>
                  <div className="text-sm font-bold text-slate-900 dark:text-white">
                    {peer.display_name}
                  </div>
                  <div className="text-[11px] text-slate-500">
                    @{peer.username} · {peer.department}
                  </div>
                </div>
              </div>
              <span className="inline-flex items-center gap-1 text-[11px] font-semibold text-emerald-700 bg-emerald-50 border border-emerald-200 px-2.5 py-1 rounded-full dark:bg-emerald-950 dark:text-emerald-300 dark:border-emerald-800">
                <ShieldCheck className="w-3.5 h-3.5" /> E2EE
              </span>
            </div>

            <div className="flex-1 p-4 space-y-3 overflow-y-auto max-h-[380px] bg-slate-50/60 dark:bg-slate-950/40">
              {thread.length === 0 ? (
                <div className="text-center text-xs text-slate-500 py-12">
                  End-to-end encrypted thread ready. Send the first message below.
                </div>
              ) : (
                thread.map((env) => {
                  let plaintext = "";
                  let verified = false;
                  try {
                    const senderPub =
                      env.sender_id === user.user_id
                        ? user.public_key_pem
                        : peer.public_key_pem;
                    const dec = decryptMessage(env, user.user_id, privateKey, senderPub);
                    plaintext = dec.plaintext;
                    verified = dec.signature_verified;
                  } catch {
                    plaintext = "[Encrypted payload - unable to decrypt with current key]";
                  }
                  const isSelf = env.sender_id === user.user_id;
                  return (
                    <div
                      key={env.message_id}
                      className={`flex ${isSelf ? "justify-end" : "justify-start"}`}
                    >
                      <div
                        className={`max-w-[80%] px-3.5 py-2.5 rounded-2xl text-sm ${
                          isSelf
                            ? "bg-[#0878F9] text-white rounded-br-xs"
                            : "bg-white dark:bg-slate-800 text-slate-900 dark:text-white border border-slate-200 dark:border-slate-700 rounded-bl-xs"
                        }`}
                      >
                        <p className="whitespace-pre-wrap">{plaintext}</p>
                        <div
                          className={`text-[10px] mt-1 ${
                            isSelf ? "text-blue-100" : "text-slate-400"
                          }`}
                        >
                          {formatTimeAgo(env.created_at)} · {verified ? "Verified" : "Unverified"}
                        </div>
                      </div>
                    </div>
                  );
                })
              )}
            </div>

            {error && <div className="px-4 py-1.5 text-xs text-rose-600">{error}</div>}

            <form
              onSubmit={handleSend}
              className="p-3 border-t border-slate-200 dark:border-slate-800 flex items-center gap-2"
            >
              <input
                type="text"
                value={draft}
                onChange={(e) => setDraft(e.target.value)}
                placeholder={`Encrypt & send to @${peer.username}...`}
                className="flex-1 px-3.5 py-2.5 text-sm rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-[#0878F9]"
              />
              <button
                type="submit"
                disabled={sending}
                className="px-4 py-2.5 rounded-xl bg-[#0878F9] hover:bg-blue-600 text-white text-sm font-semibold flex items-center gap-1.5 transition disabled:opacity-60"
              >
                <Send className="w-4 h-4" />
                Send
              </button>
            </form>
          </>
        ) : (
          <div className="flex-1 flex items-center justify-center text-sm text-slate-500">
            <MessageSquare className="w-5 h-5 mr-2 text-slate-400" />
            Select a colleague to start an encrypted chat.
          </div>
        )}
      </div>
    </div>
  );
}

export function BookmarksPage({ token, currentUser, onSelectTag, onPostUpdated, onPostDeleted }) {
  const [items, setItems] = useState([]);
  useEffect(() => {
    apiRequest("/api/bookmarks", { token }).then(setItems);
  }, [token]);

  return (
    <div className="space-y-4">
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-4 shadow-xs flex items-center gap-2">
        <Bookmark className="w-5 h-5 text-[#0878F9]" />
        <h2 className="text-base font-bold text-slate-900 dark:text-white">
          Saved Bookmarks ({items.length})
        </h2>
      </div>
      {items.length === 0 ? (
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-8 text-center text-sm text-slate-500">
          No bookmarked posts yet. Click the bookmark icon on any post to save it here.
        </div>
      ) : (
        items.map((post) => (
          <PostCard
            key={post.post_id}
            post={post}
            currentUser={currentUser}
            token={token}
            onTagClick={onSelectTag}
            onPostUpdated={(u) => {
              setItems((prev) => prev.map((p) => (p.post_id === u.post_id ? u : p)));
              onPostUpdated(u);
            }}
            onPostDeleted={(id) => {
              setItems((prev) => prev.filter((p) => p.post_id !== id));
              onPostDeleted(id);
            }}
          />
        ))
      )}
    </div>
  );
}

export function CommunitiesPage({ token }) {
  const [communities, setCommunities] = useState([]);

  async function load() {
    const data = await apiRequest("/api/communities", { token });
    setCommunities(data);
  }
  useEffect(() => { load(); }, [token]);

  async function toggleJoin(cid) {
    await apiRequest(`/api/communities/${cid}/join`, { method: "POST", token });
    load();
  }

  return (
    <div className="space-y-4">
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-4 shadow-xs flex items-center gap-2">
        <Users className="w-5 h-5 text-[#0878F9]" />
        <h2 className="text-base font-bold text-slate-900 dark:text-white">LAN Communities</h2>
      </div>
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        {communities.map((c) => (
          <div
            key={c.community_id}
            className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-4 shadow-xs flex flex-col justify-between gap-3"
          >
            <div>
              <span className="text-[11px] font-semibold px-2 py-0.5 rounded-full bg-blue-50 text-[#0878F9] dark:bg-blue-950">
                {c.department}
              </span>
              <h3 className="text-sm font-bold text-slate-900 dark:text-white mt-2">{c.name}</h3>
              <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">{c.description}</p>
            </div>
            <div className="flex items-center justify-between pt-2 border-t border-slate-100 dark:border-slate-800">
              <span className="text-xs text-slate-500">{c.member_count} members</span>
              <button
                type="button"
                onClick={() => toggleJoin(c.community_id)}
                className={`px-3 py-1.5 rounded-xl text-xs font-semibold transition ${
                  c.joined_by_viewer
                    ? "bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-200"
                    : "bg-[#0878F9] text-white hover:bg-blue-600"
                }`}
              >
                {c.joined_by_viewer ? "Joined" : "Join"}
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

export function MediaGalleryPage({ posts }) {
  const mediaPosts = posts.filter((p) => p.media_url);
  return (
    <div className="space-y-4">
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-4 shadow-xs flex items-center gap-2">
        <ImageIcon className="w-5 h-5 text-[#0878F9]" />
        <h2 className="text-base font-bold text-slate-900 dark:text-white">
          LAN Media Gallery ({mediaPosts.length})
        </h2>
      </div>
      {mediaPosts.length === 0 ? (
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-8 text-center text-sm text-slate-500">
          No photos or videos uploaded yet. Share a photo or video in Create Post to see it here.
        </div>
      ) : (
        <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
          {mediaPosts.map((p) => (
            <div
              key={p.post_id}
              className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl overflow-hidden shadow-xs"
            >
              {p.media_url.endsWith(".mp4") || p.media_url.endsWith(".webm") ? (
                <video src={p.media_url} controls className="w-full h-40 object-cover" />
              ) : (
                <img src={p.media_url} alt={p.content} className="w-full h-40 object-cover" />
              )}
              <div className="p-2 text-[11px] text-slate-600 dark:text-slate-300 truncate">
                @{p.author_username}: {p.content}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export function DirectoryPage({ users, currentUser, onToggleFollow, onMessageUser }) {
  const [search, setSearch] = useState("");
  const filtered = users.filter((u) => {
    const q = search.toLowerCase();
    return (
      u.display_name.toLowerCase().includes(q) ||
      u.username.toLowerCase().includes(q) ||
      u.department.toLowerCase().includes(q)
    );
  });

  return (
    <div className="space-y-4">
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-4 shadow-xs space-y-3">
        <h2 className="text-base font-bold text-slate-900 dark:text-white">
          Team Directory ({users.length} members)
        </h2>
        <input
          type="text"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Filter by name, @handle, or department..."
          className="w-full px-3.5 py-2 text-sm rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-slate-900 dark:text-white"
        />
      </div>
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
        {filtered.map((u) => (
          <div
            key={u.username}
            className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-4 shadow-xs flex flex-col justify-between gap-3"
          >
            <div className="flex items-start gap-3">
              <Avatar
                displayName={u.display_name}
                username={u.username}
                size="md"
                online={u.is_online}
              />
              <div className="min-w-0">
                <div className="text-sm font-bold text-slate-900 dark:text-white truncate">
                  {u.display_name}
                </div>
                <div className="text-xs text-slate-500">
                  @{u.username} · {u.department}
                </div>
                <p className="text-xs text-slate-600 dark:text-slate-300 mt-1.5 line-clamp-2">
                  {u.bio || "IntraSocial LAN member"}
                </p>
              </div>
            </div>
            {u.username !== currentUser.username && (
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={() => onToggleFollow(u.username)}
                  className={`flex-1 py-1.5 rounded-xl text-xs font-semibold transition ${
                    u.following_by_viewer
                      ? "bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-200"
                      : "bg-[#0878F9] text-white hover:bg-blue-600"
                  }`}
                >
                  {u.following_by_viewer ? "Following" : "Follow"}
                </button>
                <button
                  type="button"
                  onClick={() => onMessageUser(u.username)}
                  className="px-3 py-1.5 rounded-xl text-xs font-semibold border border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-200 hover:bg-slate-50 dark:hover:bg-slate-800"
                >
                  Message
                </button>
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}

export function ProfilePage({ user, posts, lanInfo, token, onUserUpdated, onTagClick, onPostUpdated, onPostDeleted }) {
  const [editing, setEditing] = useState(false);
  const [displayName, setDisplayName] = useState(user.display_name);
  const [department, setDepartment] = useState(user.department || "General");
  const [bio, setBio] = useState(user.bio || "");
  const myPosts = posts.filter((p) => p.author_id === user.user_id);

  async function saveProfile(e) {
    e.preventDefault();
    const updated = await apiRequest("/api/users/me", {
      method: "PATCH",
      token,
      body: { display_name: displayName, department, bio },
    });
    onUserUpdated(updated);
    setEditing(false);
  }

  return (
    <div className="space-y-4">
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-5 shadow-xs">
        <div className="flex items-start justify-between gap-4">
          <div className="flex items-center gap-4">
            <Avatar displayName={user.display_name} username={user.username} size="xl" online />
            <div>
              <h2 className="text-lg font-bold text-slate-900 dark:text-white">
                {user.display_name}
              </h2>
              <div className="text-sm text-slate-500">@{user.username}</div>
              <div className="flex items-center gap-2 mt-2">
                <span className="text-xs font-semibold px-2.5 py-0.5 rounded-full bg-blue-50 text-[#0878F9] dark:bg-blue-950">
                  {user.department}
                </span>
                <span className="text-xs font-semibold px-2.5 py-0.5 rounded-full bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300">
                  {user.role}
                </span>
              </div>
            </div>
          </div>
          <button
            type="button"
            onClick={() => setEditing((v) => !v)}
            className="px-3.5 py-1.5 rounded-xl text-xs font-semibold border border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-200 hover:bg-slate-50 dark:hover:bg-slate-800"
          >
            {editing ? "Close" : "Edit Profile"}
          </button>
        </div>

        <p className="text-sm text-slate-700 dark:text-slate-300 mt-4">
          {user.bio || "No bio added yet."}
        </p>

        <div className="mt-4 pt-3 border-t border-slate-100 dark:border-slate-800 flex items-center justify-between text-xs text-slate-500">
          <span className="inline-flex items-center gap-1">
            <Lock className="w-3.5 h-3.5 text-emerald-600" />
            Key Fingerprint: <strong className="text-slate-700 dark:text-slate-300">{user.key_fingerprint}</strong>
          </span>
          {lanInfo && (
            <span className="inline-flex items-center gap-1">
              <Wifi className="w-3.5 h-3.5 text-[#0878F9]" />
              {lanInfo.lan_ip}
            </span>
          )}
        </div>

        {editing && (
          <form onSubmit={saveProfile} className="mt-4 pt-4 border-t border-slate-100 dark:border-slate-800 space-y-3">
            <input
              type="text"
              value={displayName}
              onChange={(e) => setDisplayName(e.target.value)}
              className="w-full px-3 py-2 text-sm rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-slate-900 dark:text-white"
              placeholder="Full Name"
            />
            <input
              type="text"
              value={department}
              onChange={(e) => setDepartment(e.target.value)}
              className="w-full px-3 py-2 text-sm rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-slate-900 dark:text-white"
              placeholder="Department"
            />
            <textarea
              rows={2}
              value={bio}
              onChange={(e) => setBio(e.target.value)}
              className="w-full px-3 py-2 text-sm rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-slate-900 dark:text-white"
              placeholder="Bio"
            />
            <button
              type="submit"
              className="px-4 py-2 rounded-xl bg-[#0878F9] text-white text-xs font-semibold"
            >
              Save Changes
            </button>
          </form>
        )}
      </div>

      {myPosts.map((post) => (
        <PostCard
          key={post.post_id}
          post={post}
          currentUser={user}
          token={token}
          onTagClick={onTagClick}
          onPostUpdated={onPostUpdated}
          onPostDeleted={onPostDeleted}
        />
      ))}
    </div>
  );
}

export function SettingsPage({ user, lanInfo, darkMode, onToggleDark, token, onSignOut }) {
  const [auditLogs, setAuditLogs] = useState([]);
  const [auditError, setAuditError] = useState("");

  useEffect(() => {
    if (user.role === "admin") {
      apiRequest("/api/admin/audit?limit=15", { token })
        .then(setAuditLogs)
        .catch((e) => setAuditError(e.message));
    }
  }, [user.role, token]);

  return (
    <div className="space-y-4">
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-5 shadow-xs space-y-4">
        <h2 className="text-base font-bold text-slate-900 dark:text-white">
          IntraSocial LAN Settings
        </h2>

        <div className="flex items-center justify-between p-3 rounded-xl bg-slate-50 dark:bg-slate-800">
          <div>
            <div className="text-sm font-semibold text-slate-900 dark:text-white">Appearance</div>
            <div className="text-xs text-slate-500">Switch between light and dark mode</div>
          </div>
          <button
            type="button"
            onClick={onToggleDark}
            className="inline-flex items-center gap-2 px-3.5 py-2 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 text-xs font-semibold text-slate-700 dark:text-slate-200"
          >
            {darkMode ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
            {darkMode ? "Light Mode" : "Dark Mode"}
          </button>
        </div>

        {lanInfo && (
          <div className="p-3.5 rounded-xl bg-blue-50/60 dark:bg-blue-950/30 border border-blue-200 dark:border-blue-800 space-y-1">
            <div className="text-xs font-bold text-[#0878F9]">LAN Access URLs</div>
            <div className="text-xs text-slate-700 dark:text-slate-200 font-mono">
              Web UI: http://{lanInfo.lan_ip}:5173 (or http://{lanInfo.lan_ip}:8000)
            </div>
            <div className="text-xs text-slate-600 dark:text-slate-400 font-mono">
              API Docs: http://{lanInfo.lan_ip}:8000/docs
            </div>
          </div>
        )}

        <button
          type="button"
          onClick={onSignOut}
          className="px-4 py-2 rounded-xl bg-rose-600 hover:bg-rose-700 text-white text-xs font-semibold transition"
        >
          Sign Out
        </button>
      </div>

      {user.role === "admin" && (
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-5 shadow-xs">
          <h3 className="text-sm font-bold text-slate-900 dark:text-white mb-3">
            Security Audit Log (Admin RBAC)
          </h3>
          {auditError && <div className="text-xs text-rose-600">{auditError}</div>}
          <div className="space-y-1.5 max-h-64 overflow-y-auto text-xs font-mono">
            {auditLogs.map((log, i) => (
              <div key={i} className="p-2 rounded-lg bg-slate-50 dark:bg-slate-800 text-slate-700 dark:text-slate-200">
                {log.created_at.slice(0, 19)}Z | <strong>{log.actor}</strong> | {log.action} | {log.detail}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

