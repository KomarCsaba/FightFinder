import { describe, expect, it } from "vitest";
import { parseFilters, toApiQuery } from "@/lib/search-params";
import { toQueryString } from "@/lib/api";
import { addDays, budapestNow, hhmm, timeRange } from "@/lib/format";

describe("parseFilters", () => {
  it("parses the shareable URL from the design doc", () => {
    const f = parseFilters({
      sports: "kickbox,muay-thai",
      day: "tuesday",
      start_after: "17:00",
      level: "beginner",
      lat: "47.5",
      lng: "19.04",
      max_travel_minutes: "30",
    });
    expect(f).toMatchObject({
      sports: ["kickbox", "muay-thai"],
      day: "tuesday",
      start_after: "17:00",
      level: "beginner",
      max_travel_minutes: 30,
      sort: "start",
    });
  });

  it("accepts repeated params from GET forms", () => {
    expect(parseFilters({ sports: ["bjj", "mma,boxing"] }).sports).toEqual(["bjj", "mma", "boxing"]);
  });

  it("drops invalid values instead of forwarding them", () => {
    const f = parseFilters({ day: "funday", start_after: "25:00", level: "god", sort: "x", max_price: "-5" });
    expect(f).toEqual(expect.objectContaining({ day: undefined, start_after: undefined, level: undefined, sort: "start", max_price: undefined }));
  });

  it("ignores travel limits without a complete origin", () => {
    const f = parseFilters({ lat: "47.5", max_travel_minutes: "20" });
    expect(f.lat).toBeUndefined();
    expect(f.max_travel_minutes).toBeUndefined();
  });

  it("builds the API query without empty values", () => {
    const qs = toQueryString(toApiQuery(parseFilters({ sports: "bjj", trial: "true" }), "2026-12-07", "2026-12-13"));
    expect(qs).toBe("?sports=bjj&trial=true&date_from=2026-12-07&date_to=2026-12-13&limit=200");
  });
});

describe("format", () => {
  it("formats times", () => {
    expect(hhmm("18:00:00")).toBe("18:00");
    expect(timeRange("18:00:00", "19:30:00")).toBe("18:00–19:30");
  });

  it("adds days across month and DST boundaries", () => {
    expect(addDays("2026-12-28", 7)).toBe("2027-01-04");
    expect(addDays("2026-03-28", 1)).toBe("2026-03-29");
  });

  it("uses Budapest wall-clock time", () => {
    // 2026-07-01 22:30 UTC is already 00:30 on July 2nd in Budapest (CEST, UTC+2)
    expect(budapestNow(new Date("2026-07-01T22:30:00Z"))).toEqual({ date: "2026-07-02", time: "00:30" });
  });
});
