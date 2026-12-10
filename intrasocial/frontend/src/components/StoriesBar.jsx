import React, { useState } from "react";
import { Plus, X } from "lucide-react";
import Avatar from "./Avatar";
import { apiRequest, formatTimeAgo } from "../lib/api";

const GRADIENTS = {
  blue: "from-[#0878F9] to-indigo-600",
  indigo: "from-indigo-600 to-violet-600",
  teal: "from-teal-500 to-emerald-600",
  purple: "from-fuchsia-600 to-purple-700",
  slate: "from-slate-700 to-slate-900",
  sky: "from-sky-500 to-[#0878F9]",
};

export default function StoriesBar({ user, stories, token, onStoryCreated }) {
  const [activeStory, setActiveStory] = useState(null);
  const [createOpen, setCreateOpen] = useState(false);
  const [storyText, setStoryText] = useState("");
  const [storyGrad, setStoryGrad] = useState("blue");
  const [saving, setSaving] = useState(false);

  async function handleCreateStory(e) {
    e.preventDefault();
    if (!storyText.trim()) return;
    setSaving(true);
    try {
      await apiRequest("/api/stories", {
        method: "POST",
        token,
        body: { content: storyText.trim(), bg_gradient: storyGrad },
      });
      setStoryText("");
      setCreateOpen(false);
      onStoryCreated?.();
    } finally {
      setSaving(false);
    }
  }

  return (
    <>
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-4 shadow-xs">
        <div className="flex items-center gap-4 overflow-x-auto no-scrollbar pb-1">
          {/* Your Story (+) */}
          <button
            type="button"
            onClick={() => setCreateOpen(true)}
            className="flex flex-col items-center shrink-0 group"
          >
            <div className="relative p-[2.5px] rounded-full border-2 border-dashed border-[#0878F9]/60 group-hover:border-[#0878F9] transition">
              <Avatar displayName={user.display_name} username={user.username} size="lg" />
              <span className="absolute bottom-0 right-0 w-5 h-5 rounded-full bg-[#0878F9] text-white flex items-center justify-center ring-2 ring-white dark:ring-slate-900">
                <Plus className="w-3.5 h-3.5" />
              </span>
            </div>
            <span className="text-xs font-semibold text-slate-700 dark:text-slate-200 mt-1.5 max-w-[68px] truncate">
              Your Story
            </span>
          </button>

          {stories.map((story) => (
            <button
              key={story.story_id}
              type="button"
              onClick={() => setActiveStory(story)}
              className="flex flex-col items-center shrink-0 group"
            >
              <Avatar
                displayName={story.author_display_name}
                username={story.author_username}
                size="lg"
                ring
              />
              <span className="text-xs font-medium text-slate-700 dark:text-slate-200 mt-1.5 max-w-[68px] truncate group-hover:text-[#0878F9]">
                {story.author_display_name.split(" ")[0]}
              </span>
            </button>
          ))}
        </div>
      </div>

      {/* Story Viewer Modal */}
      {activeStory && (
        <div className="fixed inset-0 z-50 bg-slate-950/70 backdrop-blur-xs flex items-center justify-center p-4">
          <div
            className={`w-full max-w-sm rounded-3xl bg-gradient-to-br ${
              GRADIENTS[activeStory.bg_gradient] || GRADIENTS.blue
            } text-white p-6 shadow-2xl relative`}
          >
            <button
              type="button"
              onClick={() => setActiveStory(null)}
              className="absolute top-4 right-4 p-1.5 rounded-full bg-black/20 hover:bg-black/35 transition"
            >
              <X className="w-4 h-4" />
            </button>
            <div className="flex items-center gap-3 mb-8">
              <Avatar
                displayName={activeStory.author_display_name}
                username={activeStory.author_username}
                size="md"
              />
              <div>
                <div className="text-sm font-bold">{activeStory.author_display_name}</div>
                <div className="text-xs text-white/80">
                  @{activeStory.author_username} · {formatTimeAgo(activeStory.created_at)}
                </div>
              </div>
            </div>
            <p className="text-lg font-medium leading-relaxed mb-8">{activeStory.content}</p>
            <div className="text-[11px] uppercase tracking-wider text-white/75 font-semibold">
              IntraSocial LAN Story
            </div>
          </div>
        </div>
      )}

      {/* Create Story Modal */}
      {createOpen && (
        <div className="fixed inset-0 z-50 bg-slate-950/50 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="w-full max-w-md bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-5 shadow-xl">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-base font-bold text-slate-900 dark:text-white">
                Share a LAN Story
              </h3>
              <button
                type="button"
                onClick={() => setCreateOpen(false)}
                className="p-1.5 rounded-lg text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
            <form onSubmit={handleCreateStory} className="space-y-4">
              <textarea
                rows={3}
                maxLength={280}
                required
                value={storyText}
                onChange={(e) => setStoryText(e.target.value)}
                placeholder="Share a quick status update with your LAN team..."
                className="w-full p-3 text-sm rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-[#0878F9]"
              />
              <div className="flex items-center gap-2">
                {Object.keys(GRADIENTS).map((g) => (
                  <button
                    key={g}
                    type="button"
                    onClick={() => setStoryGrad(g)}
                    className={`w-7 h-7 rounded-full bg-gradient-to-br ${GRADIENTS[g]} ${
                      storyGrad === g ? "ring-2 ring-offset-2 ring-[#0878F9]" : ""
                    }`}
                  />
                ))}
              </div>
              <button
                type="submit"
                disabled={saving}
                className="w-full py-2.5 rounded-xl bg-[#0878F9] hover:bg-blue-600 text-white text-sm font-semibold transition"
              >
                {saving ? "Publishing..." : "Publish Story"}
              </button>
            </form>
          </div>
        </div>
      )}
    </>
  );
}

