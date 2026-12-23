import {test, expect} from "@playwright/test";

test("skill passport persists a private introduction and displays learning and security controls", async ({page})=>{
  await page.goto("/login");
  await page.getByTestId("demo-student").click();
  await page.getByTestId("my-profile").first().click();
  const tab = (name:string)=>page.getByRole("navigation",{name:"Profile sections"}).getByRole("button",{name,exact:true}).click();
  await tab("Professional details");
  await page.getByRole("button",{name:/^(Add|Edit) introduction/}).click();
  await expect(page.getByLabel("Headline")).toHaveCount(0); // the banner shows the role and the person's name instead
  // Country: type to search, then pick a suggestion; free text that is not a country is refused
  await page.getByLabel("Country",{exact:true}).fill("Indiaa");
  await expect(page.getByText("Choose a country from the suggestions")).toBeVisible();
  await expect(page.getByRole("button",{name:"Save introduction"})).toBeDisabled();
  await page.getByLabel("Country",{exact:true}).fill("Ind");
  await page.getByTestId("country-option").filter({hasText:/^India$/}).click();
  await expect(page.getByLabel("Country",{exact:true})).toHaveValue("India");
  // Mobile number: the country code follows the country; the box keeps digits only and checks the length
  await expect(page.getByTestId("phone-country")).toHaveValue("IN");
  await page.getByLabel("Mobile number").fill("98765abc432");
  await expect(page.getByLabel("Mobile number")).toHaveValue("98765432");
  await expect(page.getByText(/has 10 digits after \+91/)).toBeVisible();
  await page.getByLabel("Mobile number").fill("9876543210");
  await expect(page.getByLabel("Time zone")).toHaveCount(0); // removed for every role, like Preferred language
  await expect(page.getByLabel("Preferred language")).toHaveCount(0);
  await page.getByLabel("About me").fill("Final year student, 3 projects in web development.");
  await page.getByRole("button",{name:"Save introduction"}).click();
  await expect(page.getByText("Final year student, 3 projects in web development.")).toBeVisible();
  await page.reload();
  await expect(page.getByText("Final year student, 3 projects in web development.")).toBeVisible();
  await expect(page.getByTestId("passport-name")).toHaveText(/\S/);
  await page.setViewportSize({width:390,height:844});
  await tab("Skills & learning");
  await page.getByRole("button",{name:"Generate learning summary"}).click();
  await expect(page.getByText("Learning record summary")).toBeVisible();
  await tab("Portfolio");
  await expect(page.getByRole("button",{name:"Add projects"})).toBeVisible();
  await tab("Documents");
  await expect(page.getByText("Private documents")).toBeVisible();
  await tab("Privacy & security");
  await expect(page.getByText("Account security",{exact:true})).toBeVisible();
  await expect(page.getByText("Active sessions",{exact:true})).toHaveCount(0); // administrators only
  await expect(page.getByText("Portfolio visibility")).toHaveCount(0); // Preferences are for mentors only
  expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
});
