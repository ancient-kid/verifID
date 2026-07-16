"use client";

import { Profile } from "@/lib/types";

interface ProfileHeaderProps {
  profile: Profile;
  platform?: "x" | "instagram";
}

export default function ProfileHeader({ profile, platform = "x" }: ProfileHeaderProps) {
  const {
    username,
    displayName,
    bio,
    verified,
    followers,
    following,
    totalPosts,
    listedCount,
    accountCreatedAt,
    avatarUrl
  } = profile;

  // Format creation date
  const createDate = accountCreatedAt
    ? new Date(accountCreatedAt).toLocaleDateString(undefined, {
        year: "numeric",
        month: "long",
        day: "numeric"
      })
    : "Unknown date";

  // Formatter for counts (e.g. 15.4K)
  const formatCount = (num?: number | null) => {
    if (num === undefined || num === null) return "—";
    if (num >= 1000000) return (num / 1000000).toFixed(1) + "M";
    if (num >= 1000) return (num / 1000).toFixed(1) + "K";
    return num.toLocaleString();
  };

  // Get initial letters for avatar
  const initials = (displayName || username || "U")
    .split(" ")
    .slice(0, 2)
    .map((name) => name[0])
    .join("")
    .toUpperCase();

  return (
    <div className="apple-card p-6 md:p-8 space-y-6 w-full animate-fade-in [animation-delay:100ms]">
      <div className="flex flex-col sm:flex-row items-center sm:items-start gap-5 text-center sm:text-left">
        {/* Avatar image or text representation */}
        {avatarUrl ? (
          <img
            src={avatarUrl}
            alt={displayName}
            className="w-16 h-16 rounded-full object-cover border border-[var(--card-border)] bg-gray-100"
            onError={(e) => {
              // Fallback to text initials if image fails to load (due to X hotlink protection)
              (e.target as HTMLElement).style.display = "none";
              const fallback = document.getElementById("avatar-fallback");
              if (fallback) fallback.style.display = "flex";
            }}
          />
        ) : null}
        
        <div
          id="avatar-fallback"
          className="w-16 h-16 rounded-full bg-[var(--accent-light)] border border-[var(--card-border)] text-[var(--accent)] font-semibold flex items-center justify-center text-xl flex-shrink-0"
          style={{ display: avatarUrl ? "none" : "flex" }}
        >
          {initials}
        </div>

        <div className="flex-grow space-y-2">
          <div>
            <div className="flex items-center justify-center sm:justify-start gap-1.5 flex-wrap">
              <h3 className="text-xl font-bold tracking-tight text-[var(--foreground)]">
                {displayName || username}
              </h3>
              {verified && (
                <svg className="w-5.5 h-5.5 text-[var(--accent)]" fill="currentColor" viewBox="0 0 24 24">
                  <path d="M22.5 12.5c0-1.58-.875-2.95-2.148-3.6.154-.435.238-.905.238-1.4 0-2.21-1.71-3.99-3.818-3.99-.48 0-.941.1-1.358.275C14.77 2.52 13.5 1.5 12 1.5c-1.5 0-2.77 1.02-3.412 2.285-.417-.175-.877-.275-1.358-.275-2.108 0-3.818 1.78-3.818 3.99 0 .495.084.965.238 1.4-1.273.65-2.148 2.02-2.148 3.6 0 1.58.875 2.95 2.148 3.6-.154.435-.238.905-.238 1.4 0 2.21 1.71 3.99 3.818 3.99.48 0 .941-.1 1.358-.275C9.23 21.48 10.5 22.5 12 22.5c1.5 0 2.77-1.02 3.412-2.285.417.175.877.275 1.358.275 2.108 0 3.818-1.78 3.818-3.99 0-.495-.084-.965-.238-1.4 1.273-.65 2.148-2.02 2.148-3.6zm-12.72 4.19l-3.32-3.32 1.31-1.31 2.01 2 5.09-5.1 1.31 1.31-6.4 6.42z" />
                </svg>
              )}
            </div>
            <p className="text-sm text-[var(--secondary-foreground)]">@{username}</p>
          </div>

          <p className="text-sm leading-relaxed max-w-2xl text-[var(--foreground)] opacity-90">
            {bio || <span className="italic text-[var(--secondary-foreground)]">No biography provided.</span>}
          </p>

          {platform === "instagram" ? (
            <div className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-[var(--secondary-foreground)] pt-0.5">
              <span>Account Type: <span className="font-semibold text-[var(--foreground)]">{profile.isPrivate ? "Private" : "Public"}</span></span>
              {profile.externalUrl && (
                <span>Website: <a href={profile.externalUrl} target="_blank" rel="noopener noreferrer" className="text-[var(--accent)] hover:underline font-medium">{profile.externalUrl}</a></span>
              )}
            </div>
          ) : (
            <p className="text-xs text-[var(--secondary-foreground)]">
              Account created: <span className="font-semibold text-[var(--foreground)]">{createDate}</span>
            </p>
          )}
        </div>
      </div>

      {/* Profile Metrics Grid */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 pt-4 border-t border-[var(--card-border)]">
        <div className="flex flex-col p-3.5 rounded-xl bg-[var(--background)] border border-[var(--card-border)] text-center sm:text-left">
          <span className="text-xs text-[var(--secondary-foreground)] font-medium">Followers</span>
          <span className="text-lg font-bold text-[var(--foreground)] mt-0.5">{formatCount(followers)}</span>
        </div>
        <div className="flex flex-col p-3.5 rounded-xl bg-[var(--background)] border border-[var(--card-border)] text-center sm:text-left">
          <span className="text-xs text-[var(--secondary-foreground)] font-medium">Following</span>
          <span className="text-lg font-bold text-[var(--foreground)] mt-0.5">{formatCount(following)}</span>
        </div>
        <div className="flex flex-col p-3.5 rounded-xl bg-[var(--background)] border border-[var(--card-border)] text-center sm:text-left">
          <span className="text-xs text-[var(--secondary-foreground)] font-medium">Total Posts</span>
          <span className="text-lg font-bold text-[var(--foreground)] mt-0.5">{formatCount(totalPosts)}</span>
        </div>
        {platform === "instagram" ? (
          <div className="flex flex-col p-3.5 rounded-xl bg-[var(--background)] border border-[var(--card-border)] text-center sm:text-left">
            <span className="text-xs text-[var(--secondary-foreground)] font-medium">Avatar Image</span>
            <span className="text-lg font-bold text-[var(--foreground)] mt-0.5">{profile.hasProfilePic ? "Custom" : "Default"}</span>
          </div>
        ) : (
          <div className="flex flex-col p-3.5 rounded-xl bg-[var(--background)] border border-[var(--card-border)] text-center sm:text-left">
            <span className="text-xs text-[var(--secondary-foreground)] font-medium">Listed In</span>
            <span className="text-lg font-bold text-[var(--foreground)] mt-0.5">{formatCount(listedCount)}</span>
          </div>
        )}
      </div>
    </div>
  );
}
