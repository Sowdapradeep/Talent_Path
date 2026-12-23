// Checklist sections 1–12: input, name, email, password, number, phone, dropdown, checkbox, date, file upload,
// form submission and error messages, applied to every TalentPath form.
import { expect, test } from "@playwright/test";
import { alerts, invalid, ready, save, signIn, signInAdmin, signOut, studentInvite, tc } from "./lib";

test.describe.configure({ mode: "serial" });

test("Sign in", async ({ page }) => {
  const dialogs: string[] = [];
  page.on("dialog", (d) => { dialogs.push(d.message()); void d.dismiss(); });
  await page.goto("/login");
  const email = page.getByLabel("Email");
  const pw = page.getByLabel("Password", { exact: true });
  const btn = page.getByRole("button", { name: "Sign in" });
  const S = "Sign in";

  await tc(page, { id: "TC-LOGIN-01", category: "11 Form submission", screen: S, scenario: "Submit an empty form", data: "(empty)", expected: "Not sent; the email field asks to be filled" }, async () => {
    await btn.click();
    const blocked = await invalid(email);
    return { pass: blocked && page.url().includes("/login"), actual: blocked ? "Blocked: Email marked as required" : "Form was sent" };
  });
  await tc(page, { id: "TC-LOGIN-02", category: "3 Email", screen: S, scenario: "Email without @", data: "studentdemo.talentpath.dev", expected: "Not sent: invalid email" }, async () => {
    await email.fill("studentdemo.talentpath.dev"); await pw.fill("x"); await btn.click();
    const blocked = await invalid(email);
    return { pass: blocked, actual: blocked ? "Blocked by the email format check" : "Form was sent" };
  });
  await tc(page, { id: "TC-LOGIN-03", category: "3 Email", screen: S, scenario: "Email with two @", data: "student@@demo.talentpath.dev", expected: "Not sent: invalid email" }, async () => {
    await email.fill("student@@demo.talentpath.dev"); await btn.click();
    const blocked = await invalid(email);
    return { pass: blocked, actual: blocked ? "Blocked by the email format check" : "Form was sent" };
  });
  await tc(page, { id: "TC-LOGIN-04", category: "12 Error message", screen: S, scenario: "Wrong password", data: "student@demo.talentpath.dev / wrong-pass1", expected: "Clear message: wrong email or password; nothing technical" }, async () => {
    await email.fill("student@demo.talentpath.dev"); await pw.fill("wrong-pass1"); await btn.click();
    await expect(page.getByText("Wrong email or password")).toBeVisible();
    return { pass: true, actual: "Shows \"Wrong email or password\"" };
  });
  await tc(page, { id: "TC-LOGIN-05", category: "4 Password", screen: S, scenario: "Password is hidden while typing", data: "any password", expected: "Characters are masked" }, async () => {
    const type = await pw.getAttribute("type");
    return { pass: type === "password", actual: `Field type is "${type}"` };
  });
  await tc(page, { id: "TC-LOGIN-06", category: "4 Password", screen: S, scenario: "Show / hide password", data: "click the eye button twice", expected: "Shows, then hides the password" }, async () => {
    await page.getByRole("button", { name: "Show password" }).click();
    const shown = await pw.getAttribute("type");
    await page.getByRole("button", { name: "Hide password" }).click();
    const hidden = await pw.getAttribute("type");
    return { pass: shown === "text" && hidden === "password", actual: `After show: ${shown}; after hide: ${hidden}` };
  });
  await tc(page, { id: "TC-LOGIN-07", category: "4 Password", screen: S, scenario: "Browser autocomplete hints", data: "autocomplete attributes", expected: "email and current-password" }, async () => {
    const a = await email.getAttribute("autocomplete");
    const b = await pw.getAttribute("autocomplete");
    return { pass: a === "email" && b === "current-password", actual: `email: ${a}; password: ${b}` };
  });
  await tc(page, { id: "TC-LOGIN-08", category: "1 Input / 4 Password", screen: S, scenario: "Very long password", data: "300 characters", expected: "Stops at 128 characters" }, async () => {
    await pw.fill("x".repeat(300));
    const len = (await pw.inputValue()).length;
    return { pass: len <= 128, actual: `Field holds ${len} characters` };
  });
  await tc(page, { id: "TC-LOGIN-09", category: "18 Security", screen: S, scenario: "Script typed into the email field", data: "<script>alert(1)</script>@x.com", expected: "Refused; no script runs" }, async () => {
    await email.fill("<script>alert(1)</script>@x.com"); await pw.fill("x"); await btn.click();
    const blocked = await invalid(email);
    return { pass: blocked && dialogs.length === 0, actual: `${blocked ? "Blocked by the email check" : "Sent"}; script dialogs: ${dialogs.length}` };
  });
  await tc(page, { id: "TC-LOGIN-10", category: "1 Input / 3 Email", screen: S, scenario: "Upper case and spaces around the email", data: "  STUDENT@DEMO.TALENTPATH.DEV  ", expected: "Signs in (email is not case-sensitive, spaces ignored)" }, async () => {
    await email.fill("  STUDENT@DEMO.TALENTPATH.DEV  "); await pw.fill("talentpath123");
    await pw.press("Enter"); // also: submit with the Enter key
    await expect(page).not.toHaveURL(/\/login/, { timeout: 10_000 });
    return { pass: true, actual: "Signed in; Enter key submitted the form" };
  });
  await tc(page, { id: "TC-LOGIN-11", category: "14 Navigation", screen: S, scenario: "Still signed in after a page refresh", data: "reload", expected: "Stays signed in" }, async () => {
    await page.reload();
    await page.waitForTimeout(800);
    return { pass: !page.url().includes("/login"), actual: page.url().includes("/login") ? "Sent back to sign in" : "Still signed in" };
  });
  await signOut(page);
  await tc(page, { id: "TC-LOGIN-12", category: "4 Password / 18 Security", screen: S, scenario: "Password not kept after signing out", data: "sign out, look at the form", expected: "Password field is empty" }, async () => {
    const v = await pw.inputValue();
    return { pass: v === "", actual: v ? "Password still filled in" : "Password field is empty" };
  });
  await tc(page, { id: "TC-LOGIN-13", category: "11 Form submission", screen: S, scenario: "Double-click Sign in", data: "valid account, two quick clicks", expected: "Signs in once, no error" }, async () => {
    await email.fill("student@demo.talentpath.dev"); await pw.fill("talentpath123");
    await btn.dblclick();
    await expect(page).not.toHaveURL(/\/login/, { timeout: 10_000 });
    const err = await alerts(page);
    return { pass: !err, actual: err ? `Signed in, but showed: ${err}` : "Signed in once, no error" };
  });
  save("01-sign-in");
});

test("Forgot password", async ({ page }) => {
  const S = "Forgot password";
  const go = async () => { await page.goto("/forgot"); return { email: page.getByLabel("Email"), btn: page.getByRole("button", { name: "Send reset link" }) }; };
  let { email, btn } = await go();
  await tc(page, { id: "TC-FORGOT-01", category: "3 Email", screen: S, scenario: "Empty email", data: "(empty)", expected: "Not sent" }, async () => {
    await btn.click();
    return { pass: await invalid(email), actual: (await invalid(email)) ? "Blocked: required" : "Sent" };
  });
  await tc(page, { id: "TC-FORGOT-02", category: "3 Email", screen: S, scenario: "Missing domain", data: "abc@", expected: "Not sent" }, async () => {
    await email.fill("abc@"); await btn.click();
    return { pass: await invalid(email), actual: (await invalid(email)) ? "Blocked by the email check" : "Sent" };
  });
  await tc(page, { id: "TC-FORGOT-03", category: "3 Email", screen: S, scenario: "Missing domain extension", data: "abc@gmail", expected: "Refused with a clear message" }, async () => {
    await email.fill("abc@gmail"); await btn.click();
    const msg = (await invalid(email)) ? "Blocked by the email check" : await alerts(page);
    return { pass: !!msg && !/success|emailed/i.test(msg), actual: msg || "No message shown" };
  });
  await tc(page, { id: "TC-FORGOT-04", category: "12 Error message", screen: S, scenario: "Email that isn't registered", data: "nobody.here@nowhere.example", expected: "Says to use the registered email; email stays in the box" }, async () => {
    ({ email, btn } = await go());
    await email.fill("nobody.here@nowhere.example"); await btn.click();
    await expect(page.getByText("No TalentPath account uses this email")).toBeVisible();
    return { pass: (await email.inputValue()) === "nobody.here@nowhere.example", actual: "Shows \"No TalentPath account uses this email…\"; email kept" };
  });
  await tc(page, { id: "TC-FORGOT-05", category: "3 Email", screen: S, scenario: "Registered email in capitals with spaces", data: "  STUDENT@demo.talentpath.dev ", expected: "Accepted" }, async () => {
    ({ email, btn } = await go());
    await email.fill("  STUDENT@demo.talentpath.dev "); await btn.click();
    await page.waitForTimeout(800);
    const err = await alerts(page);
    return { pass: !/No TalentPath account/.test(err), actual: err ? `Shows: ${err}` : "Accepted" };
  });
  save("02-forgot");
});

test("Accept invite (new account)", async ({ page }) => {
  const S = "Accept invite";
  const path = await studentInvite(page, `qa.student.${Date.now()}@college.example`);
  await page.goto(path);
  const name = page.getByLabel("Full name");
  const pw = page.getByLabel("Password", { exact: true });
  const confirm = page.getByLabel("Confirm password");
  const create = page.getByRole("button", { name: "Create account" });
  const nameCase = async (id: string, category: string, scenario: string, value: string, shouldRefuse: boolean) =>
    tc(page, { id, category, screen: S, scenario, data: JSON.stringify(value), expected: shouldRefuse ? "Numbers and symbols don't appear in the box; an error if fewer than 2 letters are left" : "Accepted as typed (no error)" }, async () => {
      await name.fill(value);
      const kept = await name.inputValue();
      const err = await alerts(page);
      const dropped = kept !== value;
      const refused = dropped || !!err || (value.trim() === "" && await invalid(name));
      const actual = `Box shows ${JSON.stringify(kept)}${err ? `; error: ${err}` : value.trim() === "" && refused ? "; blocked: required" : "; no error"}`;
      return { pass: refused === shouldRefuse, actual };
    });
  await nameCase("TC-NAME-01", "1 Input / 2 Name", "Empty name", "", true);
  await nameCase("TC-NAME-02", "1 Input / 2 Name", "Only spaces", "     ", true);
  await nameCase("TC-NAME-03", "2 Name", "Letters and numbers", "Ravi123", true);
  await nameCase("TC-NAME-04", "2 Name", "Numbers only", "12345", true);
  await nameCase("TC-NAME-05", "2 Name", "Symbols only", "@@@", true);
  await nameCase("TC-NAME-06", "1 Input", "Emoji", "Ravi 😀", true);
  await nameCase("TC-NAME-07", "18 Security", "Script in the name", "<script>alert(1)</script>", true);
  await nameCase("TC-NAME-08", "1 Input / 2 Name", "Tamil name", "கவிராஜ் சுந்தர்", false);
  await nameCase("TC-NAME-09", "2 Name", "Apostrophe", "O'Brien", false);
  await nameCase("TC-NAME-10", "2 Name", "Initials with dots", "R. K. Sharma", false);
  await nameCase("TC-NAME-11", "2 Name", "Hyphenated", "Anne-Marie", false);
  await nameCase("TC-NAME-12", "2 Name", "Starts with a number", "1Ravi", true);
  await tc(page, { id: "TC-NAME-13", category: "1 Input", screen: S, scenario: "Very long name", data: "500 letters", expected: "Stops at 200 characters" }, async () => {
    await name.fill("a".repeat(500));
    const len = (await name.inputValue()).length;
    return { pass: len <= 200, actual: `Field holds ${len} characters` };
  });
  await tc(page, { id: "TC-NAME-14", category: "12 Error message", screen: S, scenario: "Error disappears after correction", data: "R → Ravi Kumar", expected: "Error goes away" }, async () => {
    await name.fill("R");
    const before = await alerts(page);
    await name.fill("Ravi Kumar");
    const after = await alerts(page);
    return { pass: !!before && !after, actual: `Before: ${before || "no error"}; after: ${after || "no error"}` };
  });
  const pwCase = async (id: string, scenario: string, value: string, expectErr: RegExp | null) =>
    tc(page, { id, category: "4 Password", screen: S, scenario, data: JSON.stringify(value.length > 30 ? `${value.slice(0, 12)}… (${value.length} chars)` : value), expected: expectErr ? "Error under the password" : "Accepted" }, async () => {
      await pw.fill(value);
      const err = await alerts(page);
      return { pass: expectErr ? expectErr.test(err) : !err, actual: err ? `Error: ${err}` : "No error" };
    });
  await pwCase("TC-PW-01", "Shorter than 8", "abc12", /at least 8/i);
  await pwCase("TC-PW-02", "Letters only", "abcdefgh", /letter and one number/i);
  await pwCase("TC-PW-03", "Numbers only", "12345678", /letter and one number/i);
  await pwCase("TC-PW-04", "Over 72 bytes (Tamil letters)", `${"அ".repeat(25)}1`, /too long/i);
  await pwCase("TC-PW-07", "Minimum length with lowercase letters and a digit", "example7", null);
  await pwCase("TC-PW-05", "Valid", "Strong-pass-12", null);
  await tc(page, { id: "TC-PW-06", category: "4 Password", screen: S, scenario: "Confirmation doesn't match", data: "Strong-pass-12 / Strong-pass-13", expected: "\"The two passwords do not match\"" }, async () => {
    await confirm.fill("Strong-pass-13");
    const err = await alerts(page);
    return { pass: /do not match/.test(err), actual: err || "No error" };
  });
  await tc(page, { id: "TC-INV-01", category: "8 Checkbox", screen: S, scenario: "Privacy consent is required", data: "valid form, box not ticked", expected: "Create account stays off" }, async () => {
    await name.fill("  Qa   Student "); await pw.fill("Strong-pass-12"); await confirm.fill("Strong-pass-12");
    return { pass: await create.isDisabled(), actual: (await create.isDisabled()) ? "Button disabled" : "Button enabled" };
  });
  await tc(page, { id: "TC-INV-02", category: "5 Number", screen: S, scenario: "Year of study out of range", data: "0, 7, -1", expected: "Each refused" }, async () => {
    const year = page.getByLabel("Year of study");
    const out: string[] = [];
    for (const v of ["0", "7", "-1"]) { await year.fill(v); out.push(`${v}: ${(await invalid(year)) ? "refused" : "accepted"}`); }
    await year.fill("");
    return { pass: out.every((x) => x.endsWith("refused")), actual: out.join("; ") };
  });
  await tc(page, { id: "TC-INV-03", category: "11 Form submission / 1 Input", screen: S, scenario: "Valid form creates the account; extra spaces tidied", data: "\"  Qa   Student \"", expected: "Signed in; name saved as \"Qa Student\"" }, async () => {
    await page.getByTestId("consent").check();
    await create.click();
    await expect(page.getByText("Welcome,")).toBeVisible({ timeout: 15_000 });
    await page.goto("/profile");
    await page.locator("main").first().waitFor();
    const ok = await page.getByText("Qa Student", { exact: true }).first().isVisible({ timeout: 5_000 }).catch(() => false);
    return { pass: ok, actual: ok ? "Account created; name shown as \"Qa Student\"" : "Name not tidied" };
  });
  await tc(page, { id: "TC-INV-04", category: "14 Navigation / 18 Security", screen: S, scenario: "Opening a used invite link again", data: "same link", expected: "\"Invite not valid\"" }, async () => {
    await signOut(page);
    await page.goto(path);
    await expect(page.getByRole("heading", { name: "Invite not valid" })).toBeVisible();
    return { pass: true, actual: "Shows \"Invite not valid\"" };
  });
  await tc(page, { id: "TC-USER-01", category: "3 Email", screen: "Sign in", scenario: "Email required instead of a bare username", data: "student", expected: "Invalid email, no sign-in request" }, async () => {
    await page.goto("/login");
    const email = page.getByLabel("Email");
    await email.fill("student");
    await expect(email).toHaveAttribute("type", "email");
    const mismatch = await email.evaluate((el: HTMLInputElement) => el.validity.typeMismatch);
    return { pass: mismatch, actual: mismatch ? "Bare username is invalid before submission" : "Accepted as email" };
  });
  save("03-invite");
});

test("Invite people (mentor) and bulk upload", async ({ page }) => {
  const S = "Invite people";
  await signIn(page, "Mentor");
  await page.goto("/people");
  const email = page.getByTestId("invite-email");
  const send = page.getByTestId("send-invite");
  const emailCase = async (id: string, scenario: string, value: string, refuse: boolean, expected?: string) =>
    tc(page, { id, category: "3 Email", screen: S, scenario, data: JSON.stringify(value.length > 40 ? `${value.slice(0, 20)}… (${value.length} chars)` : value), expected: expected ?? (refuse ? "Refused with a clear reason" : "Invite created") }, async () => {
      await page.goto("/people");
      await email.fill(value); await send.click();
      await page.waitForTimeout(700);
      const link = await page.getByTestId("one-time-link").count();
      const blocked = !link && await invalid(email);
      const err = link ? "" : await alerts(page);
      const refused = !link && (blocked || !!err);
      return { pass: refused === refuse, actual: blocked ? "Blocked by the email check" : err ? `Message: ${err}` : link ? "Invite created" : "Nothing happened" };
    });
  await emailCase("TC-EMAIL-01", "Empty", "", true);
  await emailCase("TC-EMAIL-02", "No @", "studentcollege.example", true);
  await emailCase("TC-EMAIL-03", "No domain extension", "student@college", true);
  await emailCase("TC-EMAIL-04", "Spaces inside", "stu dent@college.example", true);
  await emailCase("TC-EMAIL-05", "Very long", `${"a".repeat(250)}@college.example`, true);
  await emailCase("TC-EMAIL-06", "Subdomain", `qa.${Date.now()}@mail.college.example`, false);
  await emailCase("TC-EMAIL-07", "Already has an account", "student2@demo.talentpath.dev", true, "Refused: already has an account");
  const upper = `QA.Upper.${Date.now()}@College.Example`;
  await emailCase("TC-EMAIL-08", "Upper case", upper, false, "Invite created, saved in lower case");
  await tc(page, { id: "TC-EMAIL-09", category: "3 Email", screen: S, scenario: "Upper-case email stored in lower case", data: upper, expected: "Listed in lower case under Invites" }, async () => {
    await page.goto("/people/invites");
    await ready(page); await page.waitForTimeout(1000);
    const ok = await page.getByText(upper.toLowerCase(), { exact: true }).first().isVisible();
    return { pass: ok, actual: ok ? "Listed in lower case" : "Not found in lower case" };
  });
  await page.goto("/people");
  await page.getByRole("button", { name: /Many people/ }).click();
  const csv = page.getByTestId("invite-csv");
  const count = page.getByTestId("invite-count");
  const fileCase = async (id: string, scenario: string, name: string, body: Buffer, mime: string, expected: RegExp, expectedText: string) =>
    tc(page, { id, category: "10 File upload", screen: S, scenario, data: `${name} (${body.length} bytes)`, expected: expectedText }, async () => {
      await page.getByTestId("invite-emails").fill("");
      await csv.setInputFiles({ name, mimeType: mime, buffer: body });
      await page.waitForTimeout(400);
      const text = await count.innerText();
      return { pass: expected.test(text), actual: text };
    });
  await fileCase("TC-FILE-01", "CSV with 2 valid and 1 invalid address", "class list.csv", Buffer.from("a.one@college.example\nnot-an-email\nb.two@college.example\n"), "text/csv", /^2 emails found/, "2 emails found");
  await fileCase("TC-FILE-02", "Empty (0-byte) file", "empty.csv", Buffer.alloc(0), "text/csv", /^0 emails found/, "0 emails found, no crash");
  await fileCase("TC-FILE-03", "Wrong file type (image named .csv)", "photo.csv", Buffer.from([0x89, 0x50, 0x4e, 0x47, 0, 1, 2, 3, 255, 254]), "image/png", /^0 emails found/, "0 emails found, no crash");
  await fileCase("TC-FILE-04", "File name with spaces and symbols", "My Class (A) #1.csv", Buffer.from("c.three@college.example"), "text/csv", /^1 email found/, "1 email found");
  await tc(page, { id: "TC-FILE-05", category: "10 File upload", screen: S, scenario: "More than 100 addresses", data: "150 addresses pasted", expected: "Told to split them" }, async () => {
    await page.getByTestId("invite-emails").fill(Array.from({ length: 150 }, (_, i) => `p${i}@college.example`).join("\n"));
    const text = await count.innerText();
    return { pass: /split/.test(text), actual: text };
  });
  await tc(page, { id: "TC-FILE-06", category: "10 File upload", screen: S, scenario: "Bulk invite service unavailable after CSV preview", data: "One local address, simulated 503", expected: "Error shown, address preserved and Send enabled for retry" }, async () => {
    const address = "retry@college.example";
    const input = page.getByTestId("invite-emails");
    await input.fill("");
    await csv.setInputFiles({ name: "retry.csv", mimeType: "text/csv", buffer: Buffer.from(address) });
    await expect(count).toContainText("1 email found");
    await page.route("**/api/invites/bulk", route => route.fulfill({ status: 503, json: { message: "QA service unavailable" } }));
    await send.click();
    await expect(page.getByRole("alert").filter({ hasText: "QA service unavailable" })).toBeVisible();
    await expect(input).toHaveValue(/retry@college\.example/);
    await expect(send).toBeEnabled();
    return { pass: true, actual: "Bulk send failed visibly and retained the address for retry" };
  });
  save("04-people");
});

test("Colleges (administrator)", async ({ page }) => {
  const S = "Colleges";
  await signInAdmin(page);
  const name = page.getByTestId("college-name");
  const add = page.getByTestId("add-college");
  const city = page.getByLabel("City").last();
  const collegeCase = async (id: string, scenario: string, value: string, refuse: boolean) =>
    tc(page, { id, category: "1 Input", screen: S, scenario, data: JSON.stringify(value), expected: refuse ? "Error under the field; Add disabled" : "Accepted" }, async () => {
      await name.fill(value);
      const err = await alerts(page);
      const off = await add.isDisabled();
      return { pass: (!!err && off) === refuse, actual: err ? `Error: ${err}; Add ${off ? "disabled" : "enabled"}` : `No error; Add ${off ? "disabled" : "enabled"}` };
    });
  await collegeCase("TC-COLLEGE-01", "Numbers only", "123", true);
  await collegeCase("TC-COLLEGE-02", "Symbols only", "!!!", true);
  await collegeCase("TC-COLLEGE-03", "Valid with punctuation", "St. Joseph's College (Trichy)", false);
  await tc(page, { id: "TC-COLLEGE-04", category: "1 Input", screen: S, scenario: "City with numbers only", data: "12345", expected: "Error under the city" }, async () => {
    await city.fill("12345");
    const err = await alerts(page);
    await city.fill("Tiruchirappalli");
    return { pass: /words/.test(err), actual: err || "No error" };
  });
  await tc(page, { id: "TC-COLLEGE-05", category: "11 Form submission", screen: S, scenario: "Add a valid college", data: "St. Joseph's College (Trichy), Tiruchirappalli", expected: "Added to the list" }, async () => {
    await add.click();
    await page.waitForTimeout(1500);
    const n = await page.locator("main li").filter({ hasText: "St. Joseph's College (Trichy)" }).count();
    return { pass: n === 1, actual: n ? "Added to the list" : "Not in the list" };
  });
  await tc(page, { id: "TC-COLLEGE-06", category: "12 Error message", screen: S, scenario: "Duplicate college, different case", data: "st. joseph's college (trichy)", expected: "\"already exists\" message" }, async () => {
    await name.fill("st. joseph's college (trichy)"); await add.click();
    await page.waitForTimeout(700);
    const err = await alerts(page);
    return { pass: /already exists/i.test(err), actual: err || "No message" };
  });
  await tc(page, { id: "TC-DROP-01", category: "7 Dropdown", screen: "Invite people", scenario: "Required college for a student invite", data: "role Student, no college chosen", expected: "Not sent; asks for the college" }, async () => {
    await page.goto("/people");
    const role = page.getByTestId("invite-role");
    if (await role.count()) await role.selectOption("student");
    const college = page.getByTestId("invite-college");
    await page.getByTestId("invite-email").fill(`qa.nocollege.${Date.now()}@college.example`);
    if (await college.count()) await college.selectOption("");
    await page.getByTestId("send-invite").click();
    await page.waitForTimeout(600);
    const blocked = (await college.count()) ? await invalid(college) : false;
    const err = await alerts(page);
    const link = await page.getByTestId("one-time-link").count();
    return { pass: (blocked || !!err) && !link, actual: blocked ? "Blocked: college required" : err ? `Message: ${err}` : link ? "Invite created without a college" : "Nothing happened" };
  });
  await tc(page, { id: "TC-DROP-03", category: "7 Dropdown", screen: "Invite people", scenario: "Required college for a manager invite", preconditions: "Signed in as an administrator", data: "role Manager, no college chosen", expected: "Not sent; asked to choose at least one college", severity: "Medium" }, async () => {
    await page.goto("/people"); await ready(page);
    await page.getByTestId("invite-role").selectOption("manager");
    await page.getByTestId("invite-email").fill(`qa.mgr.nocollege.${Date.now()}@college.example`);
    await page.getByTestId("send-invite").click();
    await page.waitForTimeout(800);
    const link = await page.getByTestId("one-time-link").count();
    const err = await alerts(page);
    return { pass: !link && /college/i.test(err), actual: link ? "Invite created without a college" : err ? `Blocked: ${err}` : "Nothing happened" };
  });
  await tc(page, { id: "TC-DROP-02", category: "7 Dropdown", screen: "Invite people", scenario: "Dependent field: college shows only for roles that need it", data: "role Manager, then Student", expected: "Manager: college list hidden, colleges-to-manage shown; Student: college shown" }, async () => {
    const role = page.getByTestId("invite-role");
    await role.selectOption("manager");
    const mgr = await page.getByText("Colleges this manager can see").isVisible();
    const collegeHidden = !(await page.getByTestId("invite-college").isVisible().catch(() => false));
    await role.selectOption("student");
    const collegeBack = await page.getByTestId("invite-college").isVisible();
    return { pass: mgr && collegeHidden && collegeBack, actual: `Manager: colleges-to-manage ${mgr ? "shown" : "hidden"}, college list ${collegeHidden ? "hidden" : "shown"}; Student: college ${collegeBack ? "shown" : "hidden"}` };
  });
  await tc(page, { id: "TC-DROP-04", category: "7 Dropdown / 16 Accessibility", screen: "Invite people", scenario: "Keyboard changes the dropdown", data: "focus Role, press ArrowDown", expected: "Selection changes" }, async () => {
    const role = page.getByTestId("invite-role");
    const before = await role.inputValue();
    await role.focus(); await page.keyboard.press("ArrowDown");
    const after = await role.inputValue();
    return { pass: before !== after, actual: `${before} → ${after}` };
  });
  save("05-colleges");
});

test("Edit profile and About you", async ({ page }) => {
  const S = "Edit profile";
  const dialogs: string[] = [];
  // the in-app "Leave without saving?" question is answered No (stay); the browser's own leave prompt is accepted,
  // so moving to the next case isn't blocked by the unsaved form left behind on purpose
  let confirmYes = false; // what the "tester" answers to the in-app question
  page.on("dialog", (d) => { dialogs.push(d.message()); void (d.type() === "beforeunload" || confirmYes ? d.accept() : d.dismiss()); });
  await signIn(page, "Student");
  await page.goto("/profile");
  await page.getByTestId("edit-profile").click();
  const save_ = page.getByTestId("save-profile");
  const field = (label: string) => page.getByLabel(label, { exact: true });
  const textCase = async (id: string, label: string, scenario: string, value: string, refuse: boolean) =>
    tc(page, { id, category: "1 Input", screen: S, scenario: `${label}: ${scenario}`, data: JSON.stringify(value), expected: refuse ? "Error under the field; Save disabled" : "Accepted" }, async () => {
      const original = await field(label).inputValue();
      await field(label).fill(value);
      const err = await alerts(page);
      const off = await save_.isDisabled();
      await field(label).fill(original);
      return { pass: (!!err && off) === refuse, actual: err ? `Error: ${err}; Save ${off ? "disabled" : "enabled"}` : `No error; Save ${off ? "disabled" : "enabled"}` };
    });
  const NAME_FIELDS = ["First name", "Middle name", "Last name"] as const;
  const nameDigits = async (id: string, label: string) =>
    tc(page, { id, category: "1 Input / 2 Name", screen: S, scenario: `${label}: letters and numbers`, data: "\"Asha123\"", expected: "The numbers don't appear in the box" }, async () => {
      const original = await field(label).inputValue();
      await field(label).fill("Asha123");
      const kept = await field(label).inputValue();
      await field(label).fill(original);
      return { pass: kept === "Asha", actual: `Box shows ${JSON.stringify(kept)}` };
    });
  await nameDigits("TC-PROFILE-01", "First name");
  await nameDigits("TC-PROFILE-10", "Middle name");
  await nameDigits("TC-PROFILE-11", "Last name");
  await textCase("TC-PROFILE-12", "First name", "dots only", "....", true);
  await textCase("TC-PROFILE-13", "Middle name", "dots only", "....", true);
  await textCase("TC-PROFILE-14", "Last name", "dots only", "....", true);
  await textCase("TC-PROFILE-15", "First name", "empty (required)", "", true);
  await textCase("TC-PROFILE-16", "Middle name", "empty (optional)", "", false);
  await textCase("TC-PROFILE-17", "Last name", "empty (optional)", "", false);
  await textCase("TC-PROFILE-02", "Department", "dots only", "....", true);
  await textCase("TC-PROFILE-03", "Department", "HTML tags", "<b>CSE</b>", true);
  await textCase("TC-PROFILE-04", "Current location", "numbers only", "600001", true);
  await textCase("TC-PROFILE-05", "Career goal", "valid text", "Become a backend developer", false);
  await tc(page, { id: "TC-PROFILE-06", category: "8 Selection limits", screen: S, scenario: "More than 20 interests", data: "21 comma-separated entries", expected: "\"At most 20 entries\"" }, async () => {
    await field("Interests").fill(Array.from({ length: 21 }, (_, i) => `topic${i}`).join(", "));
    const err = await alerts(page);
    await field("Interests").fill("");
    return { pass: /At most 20/.test(err), actual: err || "No error" };
  });
  await tc(page, { id: "TC-PROFILE-07", category: "11 Form submission", screen: S, scenario: "Cancel discards changes", data: "Department → \"Mechanical\", then Cancel", expected: "Profile unchanged" }, async () => {
    await field("Department").fill("Mechanical");
    const asked = dialogs.length;
    confirmYes = true;
    await page.getByRole("button", { name: "Cancel" }).click();
    await page.waitForTimeout(300);
    confirmYes = false;
    const shown = await page.getByText("Mechanical").count();
    const confirmed = dialogs.length > asked;
    return { pass: shown === 0 && confirmed, actual: `${shown ? "Unsaved value appears on the profile" : "Profile unchanged"}; ${confirmed ? "asked before discarding" : "no question asked"}` };
  });
  await tc(page, { id: "TC-PROFILE-08", category: "11 Form submission", screen: S, scenario: "Warning when leaving with unsaved changes", data: "change Department, click Overview", expected: "Asks before discarding the change", severity: "Low" }, async () => {
    await page.getByTestId("edit-profile").click();
    await field("Department").fill("Civil");
    await page.getByRole("link", { name: "Overview" }).first().click();
    await page.waitForTimeout(600);
    const stayed = page.url().endsWith("/profile");
    return { pass: stayed || dialogs.length > 0, actual: stayed || dialogs.length ? "Warned" : "Left the page without warning; the change was lost" };
  });
  const openEdit = async () => { await page.goto("/profile"); await page.getByTestId("edit-profile").click(); };
  await tc(page, { id: "TC-PROFILE-09", category: "11 Form submission", screen: S, scenario: "Save a valid change, then refresh", data: "Department \"ECE\" (\"EEE\" if it is already ECE), save, reload", expected: "\"Profile saved\"; shown on the profile and still there after the reload" }, async () => {
    await openEdit();
    const next = (await field("Department").inputValue()) === "ECE" ? "EEE" : "ECE"; // always a real change
    await field("Department").fill(next);
    await save_.click();
    await expect(page.getByText("Profile saved")).toBeVisible();
    // the Department row under About, so the text can't be matched somewhere else on the page
    const shown = page.locator("main dl > div").filter({ has: page.locator("dt", { hasText: /^Department$/ }) }).locator("dd");
    await expect(shown).toHaveText(next);
    await page.reload();
    await expect(shown).toHaveText(next, { timeout: 15_000 });
    await page.getByTestId("edit-profile").click();
    const kept = await field("Department").inputValue();
    return { pass: kept === next, actual: `Saved ${next}; shown after the reload; the form holds ${JSON.stringify(kept)}` };
  });
  await tc(page, { id: "TC-PROFILE-18", category: "11 Form submission / 2 Name", screen: S, scenario: "Save first, middle and last name, then refresh", data: "Asha / Devi / Raman, save, reload; then the original name is put back", expected: "All three parts kept after the reload" }, async () => {
    const read = async () => { const out: string[] = []; for (const f of NAME_FIELDS) out.push(await field(f).inputValue()); return out; };
    const write = async (values: readonly string[]) => {
      for (const [i, f] of NAME_FIELDS.entries()) await field(f).fill(values[i] ?? "");
      await save_.click();
      await expect(page.getByTestId("edit-profile")).toBeVisible(); // the form closes only once the save succeeded
    };
    const wanted = ["Asha", "Devi", "Raman"];
    await openEdit();
    const original = await read();
    let kept: string[];
    try {
      await write(wanted);
      await page.reload();
      await expect(page.locator("main h1")).toHaveText(wanted.join(" "), { timeout: 15_000 });
      await page.getByTestId("edit-profile").click();
      kept = await read();
    } finally {
      await openEdit();
      await write(original);
    }
    return { pass: kept.join("|") === wanted.join("|"), actual: `After the reload: ${kept.map((x) => JSON.stringify(x)).join(", ")}` };
  });

  // About you (learner start page): the daily hours number field and career goal
  await page.goto("/start?tab=recommendation");
  const hours = page.getByLabel("Learning hours per day");
  if (!(await hours.isVisible().catch(() => false))) await page.getByRole("button", { name: "Edit", exact: true }).first().click();
  await hours.waitFor({ timeout: 10_000 });
  const hoursCase = async (id: string, scenario: string, value: string, refuse: boolean) =>
    tc(page, { id, category: "5 Number", screen: "About you", scenario, data: value, expected: refuse ? "Refused (1–24)" : "Accepted" }, async () => {
      try { await hours.fill(value); } catch { return { pass: refuse, actual: "The browser does not allow typing it" }; }
      const bad = (await invalid(hours)) || (await hours.getAttribute("aria-invalid")) === "true";
      return { pass: bad === refuse, actual: bad ? "Refused" : `Accepted (value ${await hours.inputValue()})` };
    });
  await hoursCase("TC-NUM-01", "Zero", "0", true);
  await hoursCase("TC-NUM-02", "Above maximum", "25", true);
  await hoursCase("TC-NUM-03", "Negative", "-3", true);
  await hoursCase("TC-NUM-04", "Letters", "abc", true);
  await hoursCase("TC-NUM-05", "Decimal", "1.5", true);
  await hoursCase("TC-NUM-06", "Very large", "1e9", true);
  await hoursCase("TC-NUM-07", "Valid", "3", false);
  await tc(page, { id: "TC-NUM-08", category: "1 Input", screen: "About you", scenario: "Career goal with HTML tags", data: "<b>Developer</b>", expected: "Error shown under the field before saving", severity: "Low" }, async () => {
    const goal = page.getByLabel("Career goal");
    await goal.fill("<b>Developer</b>");
    const err = await alerts(page);
    return { pass: !!err, actual: err ? `Error: ${err}` : "No message until Save; then the server refuses it" };
  });
  await tc(page, { id: "TC-PHONE-01", category: "6 Phone number", screen: "Professional details", scenario: "Indian mobile number validation", data: "Mixed characters, short number and valid length", expected: "Digits only, length error clears at ten digits" }, async () => {
    await page.goto("/profile");
    await page.getByRole("navigation", { name: "Profile sections" }).getByRole("button", { name: "Professional details" }).click();
    await page.getByRole("button", { name: /^(Add|Edit) introduction/ }).click();
    await page.getByLabel("Country", { exact: true }).fill("Ind");
    await page.getByTestId("country-option").filter({ hasText: /^India$/ }).click();
    await expect(page.getByTestId("phone-country")).toHaveValue("IN");
    const phone = page.getByLabel("Mobile number");
    await phone.fill("98765abc432");
    await expect(phone).toHaveValue("98765432");
    const error = page.getByText(/has 10 digits after \+91/);
    await expect(error).toBeVisible();
    await phone.fill("9876543210");
    await expect(phone).toHaveValue("9876543210");
    await expect(error).toBeHidden();
    return { pass: true, actual: "Country code, digit filtering and length correction verified without saving" };
  });
  save("06-profile");
});

test("Projects (manager): text, numbers, dates, dropdowns", async ({ page }) => {
  const S = "Projects";
  await signIn(page, "Manager");
  await page.goto("/manager/projects");
  const name = page.getByLabel("Project name");
  const date = page.getByLabel("Start date");
  const loc = page.getByLabel("Location");
  const weeks = page.getByLabel("Weeks");
  const head = page.getByLabel("Headcount");
  const create = page.getByRole("button", { name: /Create & rank candidates/ });
  const iso = (days: number) => { const d = new Date(); d.setDate(d.getDate() + days); return d.toISOString().slice(0, 10); };
  await name.fill("QA project"); await date.fill(iso(14));
  const check = async (id: string, category: string, scenario: string, data: string, set: () => Promise<void>, reset: () => Promise<void>, expected = "Refused") =>
    tc(page, { id, category, screen: S, scenario, data, expected }, async () => {
      try { await set(); } catch { await reset(); return { pass: true, actual: "The browser does not allow entering it" }; }
      const err = await alerts(page);
      const off = await create.isDisabled();
      await reset();
      return { pass: off || !!err, actual: `${err ? `Error: ${err}; ` : ""}Create ${off ? "disabled" : "enabled"}` };
    });
  await check("TC-PROJ-01", "1 Input", "Only spaces as the name", "\"   \"", () => name.fill("   "), () => name.fill("QA project"));
  await check("TC-PROJ-02", "9 Date", "Start date 2 months ago", iso(-60), () => date.fill(iso(-60)), () => date.fill(iso(14)));
  await check("TC-PROJ-03", "9 Date", "Invalid date (30 February)", "2027-02-30", () => date.fill("2027-02-30"), () => date.fill(iso(14)));
  await check("TC-PROJ-04", "5 Number", "Weeks = 0", "0", () => weeks.fill("0"), () => weeks.fill("12"));
  await check("TC-PROJ-05", "5 Number", "Weeks negative", "-5", () => weeks.fill("-5"), () => weeks.fill("12"));
  await check("TC-PROJ-06", "5 Number", "Headcount = 0", "0", () => head.fill("0"), () => head.fill("1"));
  await check("TC-PROJ-07", "1 Input", "Location numbers only", "123", () => loc.fill("123"), () => loc.fill("Chennai"));
  await tc(page, { id: "TC-PROJ-08", category: "5 Number / 12 Error message", screen: S, scenario: "Weeks above the maximum", data: "1000", expected: "Clear message: at most 260 weeks" }, async () => {
    await weeks.fill("1000"); await create.click({ timeout: 1500 }).catch(() => undefined);
    await page.waitForTimeout(800);
    const err = await alerts(page);
    await weeks.fill("12");
    return { pass: /260/.test(err) && !/Input should|less_than/.test(err), actual: err || "No message" };
  });
  await tc(page, { id: "TC-PROJ-09", category: "5 Number / 12 Error message", screen: S, scenario: "Headcount with a decimal", data: "2.5", expected: "Clear message: whole number" }, async () => {
    await head.fill("2.5"); await create.click({ timeout: 1500 }).catch(() => undefined);
    await page.waitForTimeout(800);
    const err = await alerts(page);
    const blocked = await invalid(head);
    await head.fill("1");
    return { pass: blocked || (/whole|integer/i.test(err) && !/Input should|fractional/.test(err)), actual: blocked ? "Blocked by the browser" : err || "No message" };
  });
  await tc(page, { id: "TC-PROJ-13", category: "12 Error message", screen: S, scenario: "Error disappears after correcting the field", data: "Weeks 1000 → 12", expected: "The weeks error goes away once corrected", severity: "Low" }, async () => {
    const err = await alerts(page);
    return { pass: !/260/.test(err), actual: err ? `Still shows: ${err}` : "Error gone" };
  });
  await page.goto("/manager/projects");
  await name.fill("QA project"); await date.fill(iso(14));
  await tc(page, { id: "TC-DATE-01", category: "9 Date", screen: S, scenario: "Future start with minimum project duration", data: "14 days ahead, one week", expected: "Valid start and duration, Create enabled" }, async () => {
    await weeks.fill("1");
    await expect(create).toBeEnabled();
    const valid = !(await invalid(date)) && !(await invalid(weeks)) && await weeks.inputValue() === "1";
    await weeks.fill("12");
    return { pass: valid, actual: valid ? "One week accepted for a future start" : "Invalid date or duration" };
  });
  await tc(page, { id: "TC-PROJ-10", category: "9 Date", screen: S, scenario: "Leap-year date", data: "2028-02-29", expected: "Accepted" }, async () => {
    await date.fill("2028-02-29");
    const err = await alerts(page);
    return { pass: !err && !(await create.isDisabled()), actual: err ? `Error: ${err}` : "Accepted" };
  });
  await tc(page, { id: "TC-PROJ-11", category: "7 Dropdown", screen: S, scenario: "Same technology twice", data: "Python L2 + Python L3", expected: "\"Each technology can appear only once\"; Create disabled" }, async () => {
    await page.getByRole("button", { name: "Add requirement" }).click();
    await page.getByLabel("Requirement 2 technology").selectOption({ index: 0 });
    await page.getByLabel("Requirement 2 technology").selectOption(await page.getByLabel("Requirement 1 technology").inputValue());
    const msg = await page.getByText("Each technology can appear only once").isVisible();
    const off = await create.isDisabled();
    await page.getByRole("button", { name: "Remove requirement 2" }).click();
    return { pass: msg && off, actual: `Message ${msg ? "shown" : "missing"}; Create ${off ? "disabled" : "enabled"}` };
  });
  await tc(page, { id: "TC-PROJ-12", category: "11 Form submission", screen: S, scenario: "Double-click Create", data: "valid form, two quick clicks", expected: "One project created" }, async () => {
    const pname = `QA double ${Date.now()}`;
    await name.fill(pname); await date.fill(iso(20));
    await create.dblclick();
    await page.waitForTimeout(2500);
    const token = await page.evaluate(() => localStorage.getItem("talentpath.token") ?? "");
    const ps = await (await page.request.get("/api/manager/projects", { headers: { Authorization: `Bearer ${token}` } })).json();
    const n = (Array.isArray(ps) ? ps : ps.items ?? []).filter((p: { name: string }) => p.name === pname).length;
    return { pass: n === 1, actual: `${n} project${n === 1 ? "" : "s"} named "${pname}" listed` };
  });
  save("07-projects");
});

test("Help & queries, messages, issue reports", async ({ page }) => {
  const S = "Help & queries";
  const dialogs: string[] = [];
  page.on("dialog", (d) => { dialogs.push(d.message()); void d.dismiss(); });
  await signIn(page, "Student");
  await page.goto("/queries");
  const subject = page.getByTestId("query-subject");
  const body = page.getByTestId("query-body");
  const send = page.getByTestId("send-query");
  const q = async (id: string, category: string, scenario: string, s: string, b: string, refuse: boolean) =>
    tc(page, { id, category, screen: S, scenario, data: `subject ${JSON.stringify(s)}, question ${JSON.stringify(b.length > 30 ? `${b.slice(0, 12)}… (${b.length} chars)` : b)}`, expected: refuse ? "Error under the field; Send disabled" : "Accepted" }, async () => {
      await subject.fill(s); await body.fill(b);
      const err = await alerts(page);
      const off = await send.isDisabled();
      return { pass: (!!err && off) === refuse, actual: err ? `Error: ${err}; Send ${off ? "disabled" : "enabled"}` : `No error; Send ${off ? "disabled" : "enabled"}` };
    });
  await q("TC-QUERY-01", "1 Input", "Subject only spaces", "     ", "The roadmap is empty", true);
  await q("TC-QUERY-02", "1 Input", "Subject too short", "ab", "The roadmap is empty", true);
  await q("TC-QUERY-03", "1 Input", "Question only spaces", "Roadmap empty", "      ", true);
  await tc(page, { id: "TC-QUERY-04", category: "1 Input", screen: S, scenario: "Question longer than 5000", data: "6000 characters", expected: "Stops at 5000" }, async () => {
    await body.fill("x".repeat(6000));
    const len = (await body.inputValue()).length;
    return { pass: len <= 5000, actual: `Holds ${len} characters` };
  });
  const xss = `<img src=x onerror=alert(1)> QA ${Date.now()}`;
  await tc(page, { id: "TC-QUERY-05", category: "18 Security", screen: S, scenario: "HTML / script in the subject", data: xss, expected: "Saved and shown as plain text; no script runs" }, async () => {
    await subject.fill(xss); await body.fill("Line one\nLine two 😀");
    await send.click();
    await expect(page.getByText(xss).first()).toBeVisible();
    return { pass: dialogs.length === 0, actual: `Shown as text; script dialogs: ${dialogs.length}` };
  });
  await tc(page, { id: "TC-QUERY-06", category: "1 Input", screen: S, scenario: "Line breaks and emoji kept", data: "\"Line one⏎Line two 😀\"", expected: "Both lines and the emoji shown" }, async () => {
    await page.getByText(xss).first().click();
    const ok = await page.getByText(/Line two 😀/).first().isVisible();
    const text = await page.locator("main").innerText();
    return { pass: ok && /Line one\s*\n\s*Line two/.test(text), actual: ok ? (/Line one\s*\n\s*Line two/.test(text) ? "Lines and emoji kept" : "Emoji kept; line break lost") : "Not shown" };
  });
  await tc(page, { id: "TC-QUERY-07", category: "1 Input", screen: S, scenario: "Reply with only spaces", data: "\"    \"", expected: "Error; Send disabled" }, async () => {
    await page.getByTestId("query-reply").fill("    ");
    const err = await alerts(page);
    const off = await page.getByTestId("send-reply").isDisabled();
    return { pass: !!err && off, actual: `${err || "No error"}; Send ${off ? "disabled" : "enabled"}` };
  });
  await tc(page, { id: "TC-QUERY-08", category: "11 Form submission", screen: S, scenario: "Double-click Send query", data: "valid query, two quick clicks", expected: "One query created" }, async () => {
    await page.goto("/queries");
    const subj = `QA double ${Date.now()}`;
    await subject.fill(subj); await body.fill("Checking double submission.");
    await send.dblclick();
    await page.waitForTimeout(2500);
    const token = await page.evaluate(() => localStorage.getItem("talentpath.token") ?? "");
    const qs = await (await page.request.get("/api/queries", { headers: { Authorization: `Bearer ${token}` } })).json();
    const n = (Array.isArray(qs) ? qs : qs.items ?? []).filter((q: { subject: string }) => q.subject === subj).length;
    return { pass: n === 1, actual: `${n} quer${n === 1 ? "y" : "ies"} created` };
  });
  await signOut(page);
  await signIn(page, "Mentor");
  await page.goto("/messages/send");
  await tc(page, { id: "TC-MSG-01", category: "11 Form submission", screen: "Send a message", scenario: "Empty message", data: "(empty)", expected: "Send disabled" }, async () => {
    const off = await page.getByTestId("send-message").isDisabled();
    return { pass: off, actual: off ? "Send disabled" : "Send enabled" };
  });
  await tc(page, { id: "TC-MSG-02", category: "1 Input", screen: "Send a message", scenario: "Subject over the limit", data: "200 characters", expected: "Stops at 150" }, async () => {
    await page.getByTestId("message-subject").fill("s".repeat(200));
    const len = (await page.getByTestId("message-subject").inputValue()).length;
    return { pass: len <= 150, actual: `Holds ${len} characters` };
  });
  save("08-queries");
});
