import React, { useRef, useState } from "react";
import {
  Image as ImageIcon,
  Video,
  BarChart2,
  Paperclip,
  Code2,
  Globe,
  X,
  Plus,
} from "lucide-react";
import Avatar from "./Avatar";
import { apiRequest } from "../lib/api";

export default function CreatePostCard({ user, token, onPostCreated }) {
  const [content, setContent] = useState("");
  const [audience, setAudience] = useState("lan_only");
  const [showPoll, setShowPoll] = useState(false);
  const [pollQuestion, setPollQuestion] = useState("");
  const [pollOptions, setPollOptions] = useState(["", ""]);
  const [showCode, setShowCode] = useState(false);
  const [codeSnippet, setCodeSnippet] = useState("");
  const [codeLang, setCodeLang] = useState("python");
  const [uploadedMedia, setUploadedMedia] = useState(null);
  const [uploadedFile, setUploadedFile] = useState(null);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  const imageInputRef = useRef(null);
  const videoInputRef = useRef(null);
  const fileInputRef = useRef(null);

  async function handleFileSelect(e, mode) {
    const file = e.target.files?.[0];
    if (!file) return;
    setError("");
    const form = new FormData();
    form.append("file", file);
    try {
      const res = await apiRequest("/api/media/upload", {
        method: "POST",
        token,
        body: form,
      });
      if (mode === "file") {
        setUploadedFile(res);
      } else {
        setUploadedMedia(res);
      }
    } catch (err) {
      setError(err.message || "File upload failed.");
    }
    e.target.value = "";
  }

  function extractTags(text) {
    const matches = text.match(/#([a-zA-Z0-9_-]{2,24})/g) || [];
    return [...new Set(matches.map((m) => m.slice(1).toLowerCase()))].slice(0, 5);
  }

  async function handleSubmit(e) {
    e.preventDefault();
    if (!content.trim()) {
      setError("Please enter a post message.");
      return;
    }
    setError("");
    setSubmitting(true);
    try {
      const body = {
        content: content.trim(),
        tags: extractTags(content),
        audience,
        post_type: uploadedMedia?.kind || (uploadedFile ? "file" : "text"),
      };
      if (uploadedMedia) {
        body.media_filename = uploadedMedia.filename;
      }
      if (uploadedFile) {
        body.file_filename = uploadedFile.filename;
        body.file_original_name = uploadedFile.original_name;
      }
      if (showCode && codeSnippet.trim()) {
        body.code_snippet = codeSnippet;
        body.code_lang = codeLang;
        body.post_type = "code";
      }
      if (showPoll && pollQuestion.trim()) {
        const cleanOpts = pollOptions.map((o) => o.trim()).filter(Boolean);
        if (cleanOpts.length < 2) {
          setError("Polls require at least 2 options.");
          setSubmitting(false);
          return;
        }
        body.poll = { question: pollQuestion.trim(), options: cleanOpts };
        body.post_type = "poll";
      }

      const created = await apiRequest("/api/posts", {
        method: "POST",
        token,
        body,
      });

      setContent("");
      setShowPoll(false);
      setPollQuestion("");
      setPollOptions(["", ""]);
      setShowCode(false);
      setCodeSnippet("");
      setUploadedMedia(null);
      setUploadedFile(null);
      onPostCreated?.(created);
    } catch (err) {
      setError(err.message || "Could not publish post.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-4 shadow-xs">
      <form onSubmit={handleSubmit}>
        <div className="flex gap-3">
          <Avatar displayName={user.display_name} username={user.username} size="md" />
          <div className="flex-1 min-w-0">
            <textarea
              rows={2}
              value={content}
              onChange={(e) => setContent(e.target.value)}
              placeholder="What's happening in the team?"
              className="w-full resize-none bg-transparent text-sm sm:text-[15px] text-slate-900 dark:text-white placeholder:text-slate-400 focus:outline-none"
            />

            {uploadedMedia && (
              <div className="relative mt-2 rounded-xl overflow-hidden border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800">
                <button
                  type="button"
                  onClick={() => setUploadedMedia(null)}
                  className="absolute top-2 right-2 z-10 p-1 rounded-full bg-slate-900/70 text-white"
                >
                  <X className="w-3.5 h-3.5" />
                </button>
                {uploadedMedia.kind === "video" ? (
                  <video src={uploadedMedia.url} controls className="w-full max-h-64 object-cover" />
                ) : (
                  <img src={uploadedMedia.url} alt="Upload preview" className="w-full max-h-64 object-cover" />
                )}
              </div>
            )}

            {uploadedFile && (
              <div className="mt-2 flex items-center justify-between px-3 py-2 rounded-xl bg-blue-50 dark:bg-blue-950/40 border border-blue-200 dark:border-blue-800 text-xs">
                <span className="font-medium text-slate-800 dark:text-slate-200 truncate">
                  Attached: {uploadedFile.original_name}
                </span>
                <button type="button" onClick={() => setUploadedFile(null)}>
                  <X className="w-3.5 h-3.5 text-slate-500" />
                </button>
              </div>
            )}

            {showCode && (
              <div className="mt-2 p-3 rounded-xl bg-slate-900 text-slate-100 space-y-2">
                <div className="flex items-center justify-between">
                  <select
                    value={codeLang}
                    onChange={(e) => setCodeLang(e.target.value)}
                    className="text-xs bg-slate-800 text-slate-200 rounded-lg px-2 py-1 border border-slate-700"
                  >
                    <option value="python">Python</option>
                    <option value="javascript">JavaScript</option>
                    <option value="bash">Bash</option>
                    <option value="sql">SQL</option>
                  </select>
                  <button type="button" onClick={() => setShowCode(false)}>
                    <X className="w-3.5 h-3.5 text-slate-400" />
                  </button>
                </div>
                <textarea
                  rows={3}
                  value={codeSnippet}
                  onChange={(e) => setCodeSnippet(e.target.value)}
                  placeholder="Paste code snippet..."
                  className="w-full bg-transparent font-mono text-xs text-slate-100 focus:outline-none"
                />
              </div>
            )}

            {showPoll && (
              <div className="mt-2 p-3 rounded-xl bg-slate-50 dark:bg-slate-800/70 border border-slate-200 dark:border-slate-700 space-y-2">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold text-slate-700 dark:text-slate-200">
                    LAN Team Poll
                  </span>
                  <button type="button" onClick={() => setShowPoll(false)}>
                    <X className="w-3.5 h-3.5 text-slate-400" />
                  </button>
                </div>
                <input
                  type="text"
                  value={pollQuestion}
                  onChange={(e) => setPollQuestion(e.target.value)}
                  placeholder="Ask a question..."
                  className="w-full px-3 py-1.5 text-xs rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-900 dark:text-white"
                />
                {pollOptions.map((opt, idx) => (
                  <input
                    key={idx}
                    type="text"
                    value={opt}
                    onChange={(e) => {
                      const next = [...pollOptions];
                      next[idx] = e.target.value;
                      setPollOptions(next);
                    }}
                    placeholder={`Option ${idx + 1}`}
                    className="w-full px-3 py-1.5 text-xs rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-900 dark:text-white"
                  />
                ))}
                {pollOptions.length < 4 && (
                  <button
                    type="button"
                    onClick={() => setPollOptions([...pollOptions, ""])}
                    className="inline-flex items-center gap-1 text-xs font-semibold text-[#0878F9]"
                  >
                    <Plus className="w-3.5 h-3.5" /> Add option
                  </button>
                )}
              </div>
            )}

            {error && (
              <div className="mt-2 text-xs font-medium text-rose-600">{error}</div>
            )}

            <div className="mt-3 pt-3 border-t border-slate-100 dark:border-slate-800 flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-1">
                <input
                  ref={imageInputRef}
                  type="file"
                  accept="image/*"
                  className="hidden"
                  onChange={(e) => handleFileSelect(e, "image")}
                />
                <input
                  ref={videoInputRef}
                  type="file"
                  accept="video/mp4,video/webm"
                  className="hidden"
                  onChange={(e) => handleFileSelect(e, "video")}
                />
                <input
                  ref={fileInputRef}
                  type="file"
                  accept=".pdf,.txt,.md,.zip,.docx"
                  className="hidden"
                  onChange={(e) => handleFileSelect(e, "file")}
                />
                <button
                  type="button"
                  onClick={() => imageInputRef.current?.click()}
                  title="Photo upload"
                  className="p-2 rounded-lg text-slate-500 hover:text-[#0878F9] hover:bg-blue-50 dark:hover:bg-slate-800 transition"
                >
                  <ImageIcon className="w-4 h-4" />
                </button>
                <button
                  type="button"
                  onClick={() => videoInputRef.current?.click()}
                  title="Video upload"
                  className="p-2 rounded-lg text-slate-500 hover:text-[#0878F9] hover:bg-blue-50 dark:hover:bg-slate-800 transition"
                >
                  <Video className="w-4 h-4" />
                </button>
                <button
                  type="button"
                  onClick={() => setShowPoll((v) => !v)}
                  title="Create Poll"
                  className="p-2 rounded-lg text-slate-500 hover:text-[#0878F9] hover:bg-blue-50 dark:hover:bg-slate-800 transition"
                >
                  <BarChart2 className="w-4 h-4" />
                </button>
                <button
                  type="button"
                  onClick={() => fileInputRef.current?.click()}
                  title="Attach File"
                  className="p-2 rounded-lg text-slate-500 hover:text-[#0878F9] hover:bg-blue-50 dark:hover:bg-slate-800 transition"
                >
                  <Paperclip className="w-4 h-4" />
                </button>
                <button
                  type="button"
                  onClick={() => setShowCode((v) => !v)}
                  title="Code Snippet"
                  className="p-2 rounded-lg text-slate-500 hover:text-[#0878F9] hover:bg-blue-50 dark:hover:bg-slate-800 transition"
                >
                  <Code2 className="w-4 h-4" />
                </button>
              </div>

              <div className="flex items-center gap-2">
                <div className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-xl bg-slate-100 dark:bg-slate-800 text-xs font-medium text-slate-600 dark:text-slate-300">
                  <Globe className="w-3.5 h-3.5 text-[#0878F9]" />
                  <select
                    value={audience}
                    onChange={(e) => setAudience(e.target.value)}
                    className="bg-transparent focus:outline-none"
                  >
                    <option value="lan_only">LAN Only</option>
                    <option value="following">Followers</option>
                  </select>
                </div>
                <button
                  type="submit"
                  disabled={submitting}
                  className="px-4 py-1.5 rounded-xl bg-[#0878F9] hover:bg-blue-600 text-white text-xs sm:text-sm font-semibold transition shadow-xs disabled:opacity-60"
                >
                  {submitting ? "Posting..." : "Post"}
                </button>
              </div>
            </div>
          </div>
        </div>
      </form>
    </div>
  );
}

