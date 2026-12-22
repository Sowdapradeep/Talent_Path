import {test, expect} from "@playwright/test";

test("skill passport persists a private introduction and displays learning and security controls", async ({page})=>{
  await page.goto("/login");
  await page.getByTestId("demo-student").click();
  await page.getByTestId("my-profile").first().click();
  const tab = (name:string)=>page.getByRole("navigation",{name:"Profile sections"}).getByRole("button",{name,exact:true}).click();
  await tab("Professional details");
  await page.getByRole("button",{name:/^(Add|Edit) introduction/}).click();
  await page.getByLabel("Headline").fill("Software engineering student");
  await page.getByRole("button",{name:"Save introduction"}).click();
  await expect(page.getByRole("heading",{name:"Software engineering student"})).toBeVisible();
  await page.reload();
  await expect(page.getByRole("heading",{name:"Software engineering student"})).toBeVisible();
  await page.setViewportSize({width:390,height:844});
  await tab("Skills & learning");
  await page.getByRole("button",{name:"Generate learning summary"}).click();
  await expect(page.getByText("Learning record summary")).toBeVisible();
  await tab("Portfolio");
  await expect(page.getByRole("button",{name:"Add projects"})).toBeVisible();
  await tab("Documents");
  await expect(page.getByText("Private documents")).toBeVisible();
  await tab("Privacy & security");
  await expect(page.getByText("Active sessions",{exact:true})).toBeVisible();
  await expect(page.getByText("Portfolio visibility")).toHaveCount(0); // Preferences are for mentors only
  expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
});
