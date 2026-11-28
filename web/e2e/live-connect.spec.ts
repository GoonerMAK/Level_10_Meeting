import { expect, test, type Page } from "@playwright/test";

import { signedIn } from "./session";

const TODO = "Publish hiring ad";

test("a change made while the live connection is opening shows up once it opens", async ({ browser }) => {
  let openEllisConnection = () => {};
  const ellisConnectionAllowed = new Promise<void>((resolve) => {
    openEllisConnection = resolve;
  });
  const holdLiveConnection = (page: Page) =>
    page.routeWebSocket(/\/api\/live/, async (socket) => {
      await ellisConnectionAllowed;
      socket.connectToServer();
    });

  const ellis = await signedIn(browser, "Ellis Evans", holdLiveConnection);
  await expect(ellis.getByText(TODO, { exact: true })).not.toHaveClass(/line-through/);

  const blake = await signedIn(browser, "Blake Brooks");
  await blake.getByRole("checkbox", { name: TODO }).click();
  await expect(blake.getByText(TODO, { exact: true })).toHaveClass(/line-through/);

  openEllisConnection();
  await expect(ellis.getByText(TODO, { exact: true })).toHaveClass(/line-through/, { timeout: 5_000 });
});
