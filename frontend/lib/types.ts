export interface Post {
  text: string;
  timestamp?: string | null;
  hashtags?: string[];
  mentions?: string[];
  urls?: string[];
  hasMedia?: boolean | null;
}

export interface Profile {
  username: string;
  displayName: string;
  bio: string;
  verified: boolean;
  followers?: number | null;
  following?: number | null;
  totalPosts?: number | null;
  listedCount?: number | null;
  accountCreatedAt?: string | null;
  avatarUrl?: string | null;
  defaultProfile: boolean;
  defaultProfileImage: boolean;
  
  // Instagram specific
  fullName?: string | null;
  isPrivate?: boolean | null;
  hasProfilePic?: boolean | null;
  externalUrl?: string | null;
}

export interface RawProfile {
  platform: "x" | "instagram" | "reddit";
  extractedAt: string;
  profile: Profile;
  posts: Post[];
}

export interface ReasonResponse {
  code: string;
  title: string;
  detail: string;
  direction: "suspicious" | "genuine";
  severity: number;
  feature?: string | null;
  value?: number | null;
}

export interface AnalysisResponse {
  platform: "x" | "instagram";
  username: string;
  url: string;
  verdict: "bot" | "human" | "unknown";
  fake_probability: number;
  confidence: number;
  threshold: number;
  risk_tier: "Genuine" | "Monitor" | "High Risk" | "Confirmed Flag" | "Insufficient Data";
  summary: string;
  reasons: ReasonResponse[];
  profile: Profile;
  features: Record<string, number>;
  source: "extension" | "mock" | "rapidapi";
  is_demo: boolean;
  model_version: string;
  analyzed_at: string;
}
