// Mirrors the FastAPI OpenAPI schema (/api/openapi.json). Regenerate with
// `npm run gen:api` once the schema stabilises; kept hand-written for the MVP.

export type SkillLevel = "all" | "beginner" | "intermediate" | "advanced" | "competitor";
export type TrainingType = "technique" | "sparring" | "conditioning" | "open_mat" | "mixed";
export type VerificationStatus = "owner_confirmed" | "source_verified" | "needs_refresh" | "uncertain";
export type OccurrenceStatus = "scheduled" | "modified" | "cancelled";

export interface SportRef {
  slug: string;
  name_hu: string;
  name_en: string;
  color: string;
}

export interface Sport extends SportRef {
  id: number;
  category_slug: string;
  parent_slug?: string | null;
  description_hu?: string | null;
  description_en?: string | null;
  aliases: string[];
}

export interface SportCategory {
  slug: string;
  name_hu: string;
  name_en: string;
  sports: Sport[];
}

export interface District {
  slug: string;
  number: number | null;
  name_hu: string;
  name_en: string;
}

export interface Location {
  id: number;
  slug: string;
  name: string;
  address: string;
  postal_code: string | null;
  district: District | null;
  latitude: number;
  longitude: number;
  facilities: string[];
  amenities: string[];
  gear_rental: boolean;
  accepted_passes: string[];
  last_verified_at: string | null;
}

export interface GymSummary {
  id: number;
  slug: string;
  name: string;
  website: string | null;
  logo_url: string | null;
  locations: Location[];
  sports: SportRef[];
}

export interface Plan {
  id: number;
  name: string;
  kind: "drop_in" | "pass" | "unlimited";
  price_huf: string;
  sessions: number | null;
  validity_days: number | null;
  is_student: boolean;
  sport_slugs: string[];
}

export interface WeeklyClass {
  id: number;
  title: string;
  sport: SportRef;
  location_slug: string;
  weekday: number;
  start_time: string;
  end_time: string;
  level: SkillLevel;
  training_type: TrainingType;
  languages: string[];
  coach_name: string | null;
  verification_status: VerificationStatus;
}

export interface GymDetail extends GymSummary {
  description_hu: string | null;
  description_en: string | null;
  email: string | null;
  phone: string | null;
  instagram: string | null;
  facebook: string | null;
  has_competition_team: boolean;
  plans: Plan[];
  classes: WeeklyClass[];
  sources: string[];
}

export interface Travel {
  minutes: number;
  distance_km: number;
  mode: "walk" | "transit";
  provider: string;
}

export interface Occurrence {
  template_id: number;
  title: string;
  sport: SportRef;
  gym: { slug: string; name: string };
  location: {
    slug: string;
    name: string;
    address: string;
    latitude: number;
    longitude: number;
    district: District | null;
  };
  level: SkillLevel;
  age_group: string;
  training_type: TrainingType;
  languages: string[];
  trial: "none" | "free" | "paid" | "unknown";
  booking_required: boolean;
  capacity: number | null;
  coach_name: string | null;
  verification_status: VerificationStatus;
  last_verified_at: string | null;
  date: string;
  start_time: string;
  end_time: string;
  status: OccurrenceStatus;
  note: string | null;
  original_start_time: string | null;
  travel: Travel | null;
  drop_in_price_huf: string | null;
}

export interface SearchResponse {
  total: number;
  items: Occurrence[];
}

export interface WeeklyResponse {
  week_start: string;
  days: { weekday: number; date: string; items: Occurrence[] }[];
}

export interface PlanVariant {
  variant: "best_match" | "cheapest" | "least_travel";
  status: string;
  monthly_cost_huf: string;
  weekly_travel_minutes: number;
  sessions: number;
  classes: {
    template_id: number;
    title: string;
    sport_slug: string;
    gym_slug: string;
    gym_name: string;
    weekday: number;
    start_time: string;
    end_time: string;
  }[];
}

export interface MapPoint {
  location_id: number;
  gym_slug: string;
  gym_name: string;
  location_name: string;
  address: string;
  latitude: number;
  longitude: number;
  sports: SportRef[];
}

export interface SeoIndex {
  landing_pages: { sport: string; district: string | null; classes: number; gyms: number }[];
  gyms: { slug: string; updated_at: string | null }[];
  sports: string[];
}
