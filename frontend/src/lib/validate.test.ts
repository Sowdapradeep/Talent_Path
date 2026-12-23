import { describe, expect, it } from "vitest";
import * as v from "@/lib/validate";

describe("personName", () => {
  it("accepts names in any language with . ' and -", () => {
    expect(v.personName("Anu Priya")).toBeNull();
    expect(v.personName("O'Neil-Smith Jr.")).toBeNull();
    expect(v.personName("அருண் குமார்")).toBeNull();
  });
  it("rejects numbers, symbols and names shorter than two letters", () => {
    expect(v.personName("Arun2")).toMatch(/letters only/);
    expect(v.personName("Arun@")).toMatch(/letters only/);
    expect(v.personName(" a ")).toMatch(/at least 2 letters/);
  });
  it("nameChars drops what a name box does not keep while typing", () => {
    expect(v.nameChars("Ar1un #K.")).toBe("Arun K.");
  });
});

describe("place", () => {
  it("allows an empty value: the field is optional", () => {
    expect(v.place("   ")).toBeNull();
  });
  it("limits the length to the database column size", () => {
    expect(v.place("a".repeat(100), 100)).toBeNull();
    expect(v.place("a".repeat(101), 100)).toBe("Keep this to 100 characters");
    expect(v.place("a".repeat(201))).toBe("Keep this to 200 characters");
  });
  it("needs words and refuses markup characters", () => {
    expect(v.place("1234")).toMatch(/Use words/);
    expect(v.place("<b>Chennai</b>")).toMatch(/< and >/);
  });
});

describe("location", () => {
  it("refuses @ and other symbols, even beside words", () => {
    for (const bad of ["@", "Chennai@home", "Madurai $", "Coimbatore 100%"]) expect(v.location(bad)).toMatch(/location may use/);
  });
  it("keeps real addresses with numbers and address punctuation", () => {
    expect(v.location("No. 12/4, Anna Nagar (West), Chennai - 600040 #3")).toBeNull();
    expect(v.location("")).toBeNull();
    expect(v.location("1234")).toMatch(/Use words/);
  });
});

describe("required", () => {
  it("does not count spaces and checks the minimum after trimming", () => {
    expect(v.required("   ", 1, "Message")).toBe("Message can't be empty");
    expect(v.required(" ab ", 3, "Subject")).toBe("Subject is too short (at least 3 characters)");
    expect(v.required("abc", 3)).toBeNull();
  });
});

describe("newPassword", () => {
  it("needs 8 characters with a letter and a number", () => {
    expect(v.newPassword("short1")).toBe("Use at least 8 characters");
    expect(v.newPassword("onlyletters")).toMatch(/one letter and one number/);
    expect(v.newPassword("letters123")).toBeNull();
  });
  it("refuses the email address and more than 72 bytes", () => {
    expect(v.newPassword("Me@Mail.com1", "me@mail.com1")).toMatch(/email address/);
    expect(v.newPassword("a1".repeat(37))).toMatch(/too long/);
  });
});

describe("employeeId", () => {
  it("is optional and uses 2-20 letters, numbers or hyphens", () => {
    expect(v.employeeId("")).toBeNull();
    expect(v.employeeId("VS-1024")).toBeNull();
    expect(v.employeeId("V")).toMatch(/2–20/);
    expect(v.employeeId("VS 1024")).toMatch(/2–20/);
  });
});

describe("collegeName", () => {
  it("allows a slash between words but nothing that reads like a file path", () => {
    expect(v.collegeName("A/B Engineering College")).toBeNull();
    for (const bad of ["../../etc/passwd", "/colleges", "Engineering College/", "A//B College", "St.. Mary"])
      expect(v.collegeName(bad)).toMatch(/can't start or end with/);
  });
});
