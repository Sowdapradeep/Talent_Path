import { describe, expect, it } from "vitest";
import { passportFieldError, passportRowError, phoneCountry, telChars, type Country } from "./passportRules";

const C: Country[] = [
  { code: "IN", name: "India", dial: "+91", lengths: [10], main: true },
  { code: "US", name: "United States", dial: "+1", lengths: [10], main: true },
  { code: "CA", name: "Canada", dial: "+1", lengths: [10], main: false },
  { code: "AE", name: "United Arab Emirates", dial: "+971", lengths: [9], main: true },
];

describe("passport field rules", () => {
  it("country must come from the list", () => {
    expect(passportFieldError("Country", "country", "india", C)).toBeNull();
    expect(passportFieldError("Country", "country", "Indiaa", C)).toMatch(/suggestions/);
  });
  it("mobile number length follows the country code", () => {
    expect(passportFieldError("Mobile number", "tel", "+919876543210", C)).toBeNull();
    expect(passportFieldError("Mobile number", "tel", "+91987654", C)).toMatch(/10 digits after \+91/);
    expect(passportFieldError("Mobile number", "tel", "+97150123456", C)).toMatch(/9 digits/);
    expect(passportFieldError("Mobile number", "tel", "98765abc", C)).toMatch(/digits only/);
  });
  it("shared codes pick the person's country, else the main one", () => {
    expect(phoneCountry("+14165550000", C, "Canada")?.code).toBe("CA");
    expect(phoneCountry("+14165550000", C)?.code).toBe("US");
  });
  it("words, prose and symbols", () => {
    expect(passportFieldError("Preferred language", "100", "Tamil, English")).toBeNull();
    expect(passportFieldError("Preferred language", "100", "Tamil1")).toMatch(/words/);
    expect(passportFieldError("About me", "1000", "dxfcbnk;!@#$^OP7845")).toMatch(/words and numbers/);
    expect(passportFieldError("Title", "200", "C++ app 2")).toBeNull();
    expect(passportFieldError("Title", "200", "Shop@#$")).toMatch(/not/);
  });
  it("links, dates and ranges", () => {
    expect(passportFieldError("GitHub", "url", "https://github.com/someone")).toBeNull();
    expect(passportFieldError("GitHub", "url", "https://gitlab.com/someone")).toMatch(/GitHub profile/);
    expect(passportFieldError("Portfolio", "url", "http://site.dev")).toMatch(/https/);
    expect(passportFieldError("Issue date", "date", "2999-01-01")).toMatch(/future/);
    expect(passportFieldError("Semester", "1-16", "3.5")).toMatch(/whole/);
    expect(passportFieldError("Years", "0-60", "61")).toMatch(/0 to 60/);
  });
  it("start before end", () => {
    expect(passportRowError({ "Start date": "2026-02-01", "End date": "2026-01-01" })).toMatch(/after/);
    expect(passportRowError({ "End date": "2026-01-01" })).toMatch(/start date/);
    expect(passportRowError({ "Start date": "2026-01-01", "Currently working": "Yes", "End date": "2026-02-01" })).toMatch(/ongoing/);
  });
  it("tel box keeps + and digits only", () => expect(telChars("ab+91 98765-43210!")).toBe("+919876543210"));
});
