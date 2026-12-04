/**
 * Compile-time contract check: every hand-written response type must accept what the
 * backend actually sends (src/lib/openapi.d.ts is generated from FastAPI; see
 * `npm run gen:api`). If the API changes shape, `npm run typecheck` fails here.
 */
import type { components } from "./openapi";
import type * as T from "./types";
import type * as A from "./account-types";

type S = components["schemas"];
/** Server type G can be used where the client expects C. */
type Accepts<C, G extends C> = G;

export type Contract = [
  Accepts<T.SportRef, S["SportRef"]>,
  Accepts<T.Sport, S["SportOut"]>,
  Accepts<T.SportCategory, S["SportCategoryOut"]>,
  Accepts<T.District, S["DistrictOut"]>,
  Accepts<T.Location, S["LocationOut"]>,
  Accepts<T.GymSummary, S["GymSummary"]>,
  Accepts<T.GymDetail, S["GymDetail"]>,
  Accepts<T.WeeklyClass, S["WeeklyClassOut"]>,
  Accepts<T.Occurrence, S["OccurrenceOut"]>,
  Accepts<T.SearchResponse, S["SearchResponse"]>,
  Accepts<T.WeeklyResponse, S["WeeklyResponse"]>,
  Accepts<T.PlanVariant, S["VariantOut"]>,
  Accepts<T.MapPoint, S["MapPoint"]>,
  Accepts<T.SeoIndex, S["SeoIndex"]>,
  Accepts<A.Me, S["MeOut"]>,
  Accepts<A.Claim, S["ClaimOut"]>,
  Accepts<A.OwnerClass, S["OwnerClassOut"]>,
  Accepts<A.OwnerGym, S["OwnerGymOut"]>,
  Accepts<A.NotificationList, S["NotificationList"]>,
  Accepts<A.NotificationSettings, S["SettingsOut"]>,
];
