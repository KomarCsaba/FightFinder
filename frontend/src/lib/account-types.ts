export interface Me {
  id: string;
  email: string | null;
  display_name: string | null;
  role: "user" | "moderator" | "admin";
  locale: "hu" | "en";
  memberships: { gym_id: number; gym_slug: string; gym_name: string; role: string }[];
}

export interface PersonalPlan {
  id: number;
  name: string;
  calendar_url: string;
  items: {
    item_id: number;
    template_id: number;
    title: string;
    sport: { slug: string; name_hu: string; name_en: string; color: string };
    gym: { slug: string; name: string };
    weekday: number;
    start_time: string;
    end_time: string;
    is_active: boolean;
    verification_status: string;
  }[];
  conflicts: [number, number][];
  weekly_minutes: number;
  sessions: number;
  rest_days: number;
}

export interface Claim {
  id: number;
  gym_id: number;
  gym_name: string;
  status: "pending" | "approved" | "rejected";
  created_at: string;
  review_note: string | null;
}

export interface OwnerClass {
  id: number;
  location_id: number;
  sport_slug: string;
  title: string;
  coach_name: string | null;
  weekday: number;
  start_time: string;
  end_time: string;
  level: string;
  training_type: string;
  languages: string[];
  trial: string;
  verification_status: string;
  last_verified_at: string | null;
  is_active: boolean;
}

export interface OwnerGym {
  id: number;
  slug: string;
  name: string;
  locations: { id: number; name: string; address: string }[];
  classes: OwnerClass[];
  exceptions: { id: number; template_id: number; date: string; kind: string; reason: string | null; new_start_time: string | null; new_end_time: string | null }[];
  closures: { id: number; location_id: number; start_date: string; end_date: string; reason: string | null }[];
  plans: OwnerPlan[];
  pending_changes: number;
  open_reports: number;
  stats: { weekly_classes: number; needs_attention: number };
}

export interface AppNotification {
  id: number;
  kind: string;
  title: string;
  body: string;
  url: string | null;
  created_at: string;
  read_at: string | null;
}

export interface NotificationList {
  unread: number;
  items: AppNotification[];
}

export interface NotificationSettings {
  email_enabled: boolean;
  push_enabled: boolean;
  owner_reminders: boolean;
  push_available: boolean;
  push_devices: number;
}

export interface OwnerPlan {
  id: number;
  name: string;
  kind: "drop_in" | "pass" | "unlimited";
  price_huf: string;
  sessions: number | null;
  validity_days: number | null;
  is_student: boolean;
  sport_slugs: string[];
}
