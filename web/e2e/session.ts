import type { Browser, Page } from "@playwright/test";

export const TEAM_PAGE = "/teams/team_lead";

export async function signedIn(
  browser: Browser,
  name: string,
  beforeSignIn: (page: Page) => Promise<void> = async () => {},
): Promise<Page> {
  const context = await browser.newContext();
  const page = await context.newPage();
  await beforeSignIn(page);
  await page.goto("/sign-in");
  await page.getByRole("button", { name }).click();
  await page.waitForURL(/\/teams\//);
  await page.goto(TEAM_PAGE);
  return page;
}
