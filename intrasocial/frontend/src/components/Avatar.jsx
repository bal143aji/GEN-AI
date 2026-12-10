import React from "react";

const COLORS = [
  "bg-[#0878F9]",
  "bg-indigo-600",
  "bg-teal-600",
  "bg-slate-700",
  "bg-sky-600",
  "bg-emerald-600",
  "bg-violet-600",
];

export function getInitials(displayName = "", username = "") {
  const parts = displayName.trim().split(/\s+/).filter(Boolean);
  if (parts.length >= 2) return (parts[0][0] + parts[1][0]).toUpperCase();
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return username.slice(0, 2).toUpperCase() || "IS";
}

export function getColorClass(username = "") {
  const sum = Array.from(username).reduce((acc, ch) => acc + ch.charCodeAt(0), 0);
  return COLORS[sum % COLORS.length];
}

export default function Avatar({
  displayName = "",
  username = "",
  size = "md",
  online = false,
  ring = false,
}) {
  const sizes = {
    xs: "w-7 h-7 text-[10px]",
    sm: "w-9 h-9 text-xs",
    md: "w-10 h-10 text-sm",
    lg: "w-14 h-14 text-base",
    xl: "w-20 h-20 text-xl",
  };
  const dotSizes = {
    xs: "w-2 h-2",
    sm: "w-2.5 h-2.5",
    md: "w-2.5 h-2.5",
    lg: "w-3.5 h-3.5",
    xl: "w-4 h-4",
  };

  const inner = (
    <div
      className={`${sizes[size] || sizes.md} ${getColorClass(username)} rounded-full flex items-center justify-center text-white font-semibold select-none shrink-0 ${
        ring ? "border-2 border-white dark:border-slate-900" : ""
      }`}
    >
      {getInitials(displayName, username)}
    </div>
  );

  return (
    <div className="relative inline-flex shrink-0">
      {ring ? (
        <div className="p-[2.5px] rounded-full bg-gradient-to-tr from-[#0878F9] via-sky-400 to-indigo-500">
          {inner}
        </div>
      ) : (
        inner
      )}
      {online && (
        <span
          className={`absolute bottom-0 right-0 ${dotSizes[size] || dotSizes.md} rounded-full bg-emerald-500 ring-2 ring-white dark:ring-slate-900`}
        />
      )}
    </div>
  );
}

