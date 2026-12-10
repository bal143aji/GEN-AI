import React, { useState } from "react";
import { motion } from "framer-motion";
import {
  Heart,
  MessageCircle,
  Repeat2,
  Bookmark,
  Share2,
  MoreHorizontal,
  Trash2,
  Pencil,
  FileText,
  Send,
  Check,
} from "lucide-react";
import Avatar from "./Avatar";
import { apiRequest, formatTimeAgo } from "../lib/api";

export default function PostCard({
  post,
  currentUser,
  token,
  onTagClick,
  onPostUpdated,
  onPostDeleted,
}) {
  const [menuOpen, setMenuOpen] = useState(false);
  const [commentsOpen, setCommentsOpen] = useState(false);
  const [commentText, setCommentText] = useState("");
  const [editing, setEditing] = useState(false);
  const [editContent, setEditContent] = useState(post.content);
  const [copied, setCopied] = useState(false);

  const canModify =
    post.author_id === currentUser.user_id ||
    ["moderator", "admin"].includes(currentUser.role);

  function renderFormattedContent(text) {
    const parts = text.split(/(#[a-zA-Z0-9_-]+)/g);
    return parts.map((part, i) => {
      if (part.startsWith("#") && part.length > 1) {
        const cleanTag = part.slice(1).toLowerCase();
        return (
          <button
            key={i}
            type="button"
            onClick={() => onTagClick?.(cleanTag)}
            className="text-[#0878F9] hover:underline font-medium"
          >
            {part}
          </button>
        );
      }
      return <span key={i}>{part}</span>;
    });
  }

  async function handleAction(endpoint, method = "POST", body = null) {
    const res = await apiRequest(endpoint, { method, token, body });
    return res;
  }

  async function toggleLike() {
    const res = await handleAction(`/api/posts/${post.post_id}/like`);
    onPostUpdated({
      ...post,
      liked_by_viewer: res.liked,
      like_count: res.like_count,
    });
  }

  async function toggleRepost() {
    const res = await handleAction(`/api/posts/${post.post_id}/repost`);
    onPostUpdated({
      ...post,
      reposted_by_viewer: res.reposted,
      repost_count: res.repost_count,
    });
  }

  async function toggleBookmark() {
    const res = await handleAction(`/api/posts/${post.post_id}/bookmark`);
    onPostUpdated({
      ...post,
      bookmarked_by_viewer: res.bookmarked,
      bookmark_count: res.bookmark_count,
    });
  }

  async function handleVote(optionIndex) {
    const updated = await handleAction(`/api/posts/${post.post_id}/vote`, "POST", {
      option_index: optionIndex,
    });
    onPostUpdated(updated);
  }

  async function handleCommentSubmit(e) {
    e.preventDefault();
    if (!commentText.trim()) return;
    const cmt = await handleAction(`/api/posts/${post.post_id}/comments`, "POST", {
      content: commentText.trim(),
    });
    setCommentText("");
    onPostUpdated({
      ...post,
      comment_count: post.comment_count + 1,
      comments: [...post.comments, cmt],
    });
  }

  async function handleSaveEdit() {
    if (!editContent.trim()) return;
    const updated = await handleAction(`/api/posts/${post.post_id}`, "PATCH", {
      content: editContent.trim(),
      tags: post.tags,
    });
    setEditing(false);
    onPostUpdated(updated);
  }

  async function handleDelete() {
    await handleAction(`/api/posts/${post.post_id}`, "DELETE");
    onPostDeleted?.(post.post_id);
  }

  function handleShare() {
    if (navigator.clipboard) {
      navigator.clipboard.writeText(`${window.location.origin}/?post=${post.post_id}`);
    }
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  }

  return (
    <motion.article
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.18 }}
      className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-4 sm:p-5 shadow-xs"
    >
      {/* Header */}
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-center gap-3 min-w-0">
          <Avatar
            displayName={post.author_display_name}
            username={post.author_username}
            size="md"
          />
          <div className="min-w-0">
            <div className="flex items-center gap-1.5 flex-wrap">
              <span className="text-sm font-bold text-slate-900 dark:text-white truncate">
                {post.author_display_name}
              </span>
              <span className="text-xs text-slate-500 dark:text-slate-400 truncate">
                @{post.author_username}
              </span>
            </div>
            <div className="text-xs text-slate-400">
              {formatTimeAgo(post.created_at)} · LAN Only
            </div>
          </div>
        </div>

        <div className="relative">
          <button
            type="button"
            onClick={() => setMenuOpen((v) => !v)}
            className="p-1.5 rounded-lg text-slate-400 hover:text-slate-600 hover:bg-slate-100 dark:hover:bg-slate-800 transition"
          >
            <MoreHorizontal className="w-4 h-4" />
          </button>
          {menuOpen && (
            <div className="absolute right-0 mt-1 w-36 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl shadow-lg py-1 z-20">
              {canModify && (
                <>
                  <button
                    type="button"
                    onClick={() => { setMenuOpen(false); setEditing(true); }}
                    className="w-full px-3 py-1.5 text-xs text-slate-700 dark:text-slate-200 hover:bg-slate-50 dark:hover:bg-slate-800 flex items-center gap-2"
                  >
                    <Pencil className="w-3.5 h-3.5" /> Edit
                  </button>
                  <button
                    type="button"
                    onClick={() => { setMenuOpen(false); handleDelete(); }}
                    className="w-full px-3 py-1.5 text-xs text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-950/30 flex items-center gap-2"
                  >
                    <Trash2 className="w-3.5 h-3.5" /> Delete
                  </button>
                </>
              )}
              <button
                type="button"
                onClick={() => { setMenuOpen(false); handleShare(); }}
                className="w-full px-3 py-1.5 text-xs text-slate-700 dark:text-slate-200 hover:bg-slate-50 dark:hover:bg-slate-800 flex items-center gap-2"
              >
                <Share2 className="w-3.5 h-3.5" /> Copy Link
              </button>
            </div>
          )}
        </div>
      </div>

      {/* Content */}
      <div className="mt-3">
        {editing ? (
          <div className="space-y-2">
            <textarea
              rows={3}
              value={editContent}
              onChange={(e) => setEditContent(e.target.value)}
              className="w-full p-2.5 text-sm rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-slate-900 dark:text-white"
            />
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setEditing(false)}
                className="px-3 py-1 text-xs font-semibold rounded-lg border border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={handleSaveEdit}
                className="px-3 py-1 text-xs font-semibold rounded-lg bg-[#0878F9] text-white"
              >
                Save
              </button>
            </div>
          </div>
        ) : (
          <p className="text-sm sm:text-[15px] leading-relaxed text-slate-800 dark:text-slate-100 whitespace-pre-wrap">
            {renderFormattedContent(post.content)}
          </p>
        )}

        {/* Media attachment */}
        {post.media_url && (
          <div className="mt-3 rounded-xl overflow-hidden border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-950">
            {post.media_url.endsWith(".mp4") || post.media_url.endsWith(".webm") ? (
              <video src={post.media_url} controls className="w-full max-h-96 object-cover" />
            ) : (
              <img src={post.media_url} alt="Post media" className="w-full max-h-96 object-cover" />
            )}
          </div>
        )}

        {/* Code snippet */}
        {post.code_snippet && (
          <pre className="mt-3 p-3.5 rounded-xl bg-slate-950 text-slate-100 text-xs font-mono overflow-x-auto border border-slate-800">
            <code>{post.code_snippet}</code>
          </pre>
        )}

        {/* Document attachment */}
        {post.file_url && (
          <a
            href={post.file_url}
            download={post.file_original_name || "attachment"}
            className="mt-3 flex items-center gap-2.5 p-3 rounded-xl bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 hover:border-[#0878F9] transition text-xs font-semibold text-slate-700 dark:text-slate-200"
          >
            <FileText className="w-4 h-4 text-[#0878F9]" />
            <span>{post.file_original_name || "Download Attachment"}</span>
          </a>
        )}

        {/* Interactive Poll */}
        {post.poll && (
          <div className="mt-3 p-3.5 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700 space-y-2">
            <div className="text-xs font-bold text-slate-900 dark:text-white">
              {post.poll.question}
            </div>
            {post.poll.options.map((opt) => {
              const selected = post.poll.viewer_vote_index === opt.index;
              return (
                <button
                  key={opt.index}
                  type="button"
                  onClick={() => handleVote(opt.index)}
                  className={`relative w-full text-left px-3 py-2 rounded-lg border text-xs font-medium overflow-hidden transition ${
                    selected
                      ? "border-[#0878F9] text-[#0878F9] bg-blue-50/40 dark:bg-blue-950/30"
                      : "border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-200 hover:border-slate-300"
                  }`}
                >
                  <div
                    className="absolute inset-y-0 left-0 bg-[#0878F9]/10 transition-all"
                    style={{ width: `${opt.percentage}%` }}
                  />
                  <div className="relative flex items-center justify-between">
                    <span>{opt.text}</span>
                    <span className="font-semibold">{opt.percentage}%</span>
                  </div>
                </button>
              );
            })}
            <div className="text-[11px] text-slate-500">
              {post.poll.total_votes} {post.poll.total_votes === 1 ? "vote" : "votes"}
            </div>
          </div>
        )}
      </div>

      {/* Action Bar */}
      <div className="mt-4 pt-3 border-t border-slate-100 dark:border-slate-800 flex items-center justify-between text-slate-500 dark:text-slate-400">
        <div className="flex items-center gap-4 sm:gap-6">
          <button
            type="button"
            onClick={toggleLike}
            className={`inline-flex items-center gap-1.5 text-xs font-semibold transition ${
              post.liked_by_viewer ? "text-rose-500" : "hover:text-rose-500"
            }`}
          >
            <Heart className={`w-4 h-4 ${post.liked_by_viewer ? "fill-rose-500" : ""}`} />
            <span>{post.like_count}</span>
          </button>
          <button
            type="button"
            onClick={() => setCommentsOpen((v) => !v)}
            className="inline-flex items-center gap-1.5 text-xs font-semibold hover:text-[#0878F9] transition"
          >
            <MessageCircle className="w-4 h-4" />
            <span>{post.comment_count}</span>
          </button>
          <button
            type="button"
            onClick={toggleRepost}
            className={`inline-flex items-center gap-1.5 text-xs font-semibold transition ${
              post.reposted_by_viewer ? "text-emerald-600" : "hover:text-emerald-600"
            }`}
          >
            <Repeat2 className="w-4 h-4" />
            <span>{post.repost_count}</span>
          </button>
        </div>

        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={toggleBookmark}
            className={`p-1.5 rounded-lg transition ${
              post.bookmarked_by_viewer
                ? "text-[#0878F9] bg-blue-50 dark:bg-blue-950/40"
                : "hover:text-[#0878F9] hover:bg-slate-100 dark:hover:bg-slate-800"
            }`}
            title="Bookmark"
          >
            <Bookmark className={`w-4 h-4 ${post.bookmarked_by_viewer ? "fill-[#0878F9]" : ""}`} />
          </button>
          <button
            type="button"
            onClick={handleShare}
            className="p-1.5 rounded-lg hover:text-[#0878F9] hover:bg-slate-100 dark:hover:bg-slate-800 transition"
            title="Share"
          >
            {copied ? <Check className="w-4 h-4 text-emerald-600" /> : <Share2 className="w-4 h-4" />}
          </button>
        </div>
      </div>

      {/* Comments Section */}
      {commentsOpen && (
        <div className="mt-3 pt-3 border-t border-slate-100 dark:border-slate-800 space-y-2.5">
          {post.comments.map((cmt) => (
            <div
              key={cmt.comment_id}
              className="p-2.5 rounded-xl bg-slate-50 dark:bg-slate-800/60 text-xs"
            >
              <div className="flex items-center justify-between mb-1">
                <span className="font-bold text-slate-900 dark:text-white">
                  @{cmt.author_username}
                </span>
                <span className="text-slate-400">{formatTimeAgo(cmt.created_at)}</span>
              </div>
              <p className="text-slate-700 dark:text-slate-200">{cmt.content}</p>
            </div>
          ))}
          <form onSubmit={handleCommentSubmit} className="flex items-center gap-2">
            <input
              type="text"
              value={commentText}
              onChange={(e) => setCommentText(e.target.value)}
              placeholder="Write a comment..."
              maxLength={500}
              className="flex-1 px-3 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-[#0878F9]"
            />
            <button
              type="submit"
              className="p-2 rounded-xl bg-[#0878F9] text-white hover:bg-blue-600 transition"
            >
              <Send className="w-3.5 h-3.5" />
            </button>
          </form>
        </div>
      )}
    </motion.article>
  );
}

