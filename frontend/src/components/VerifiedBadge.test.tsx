import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import { GrantedBadge, VerifiedBadge, VerifiedBadges } from "./VerifiedBadge";
import { badgeSkills, isSampleVerification } from "@/lib/verifiedBadge";

const real = { technology_id: "python", technology: "Python", level: 3, met: true, last_verified: "2026-12-07T10:00:00", components: { values: {} } };
const sample = { ...real, technology_id: "sql", technology: "SQL", level: 2, components: { note: "SYNTHETIC seed record — not a real verification" } };
const notMet = { ...real, technology_id: "java", technology: "Java", met: false };

describe("verified badge", () => {
  it("tells seed records apart from real verifications", () => {
    expect(isSampleVerification(sample)).toBe(true);
    expect(isSampleVerification(real)).toBe(false);
    expect(isSampleVerification({ components: null })).toBe(false);
  });

  it("gives badges only for verifications that were met", () => {
    expect(badgeSkills([real, sample, notMet]).map((v) => v.technology_id)).toEqual(["python", "sql"]);
  });

  it("labels a real verification Verified and a seed record Sample, never Verified", () => {
    const r = renderToStaticMarkup(<VerifiedBadge skill={real} />);
    expect(r).toContain("Verified");
    expect(r).toContain("Python");
    expect(r).toContain("Practitioner");
    const s = renderToStaticMarkup(<VerifiedBadge skill={sample} />);
    expect(s).toContain("Sample");
    expect(s).toContain("not a real verification");
    expect(s).not.toContain(">Verified<");
  });

  it("shows nothing when no verification was met", () => {
    expect(renderToStaticMarkup(<VerifiedBadges verified={[notMet]} />)).toBe("");
  });
});

describe("granted badge", () => {
  const grant = { id: 7, technology_id: "python", technology: "Python", level: 3, reason: "AWS Certified Developer", granted_at: "2026-12-24T09:00:00" };

  it("says Granted by administrator with the reason, never Verified", () => {
    const html = renderToStaticMarkup(<GrantedBadge grant={grant} />);
    expect(html).toContain("Granted");
    expect(html).toContain("By administrator");
    expect(html).toContain("AWS Certified Developer");
    expect(html).not.toContain(">Verified<");
  });

  it("shows granted skills even when nothing is verified", () => {
    const html = renderToStaticMarkup(<VerifiedBadges verified={[notMet]} granted={[grant]} />);
    expect(html).toContain("granted-badge");
    expect(html).not.toContain('data-testid="verified-badge"');
  });
});
