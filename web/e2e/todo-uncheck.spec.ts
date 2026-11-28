import { expect, test } from "@playwright/test";

import { signedIn } from "./session";

const DONE_ON_TIME_LAST_WEEK = "Call at-risk account A";

test("unchecking a To-Do done on time in a closed week asks first", async ({ browser }) => {
  const blake = await signedIn(browser, "Blake Brooks");
  const checkbox = blake.getByRole("checkbox", { name: DONE_ON_TIME_LAST_WEEK });
  const confirm = blake.getByRole("dialog", { name: "Uncheck a To-Do done on time?" });
  await expect(checkbox).toBeChecked();

  await checkbox.click();
  await expect(confirm).toBeVisible();
  await confirm.getByRole("button", { name: "Keep it done" }).click();
  await expect(confirm).toBeHidden();
  await expect(checkbox).toBeChecked();

  await checkbox.click();
  await confirm.getByRole("button", { name: "Uncheck" }).click();
  await expect(confirm).toBeHidden();
  await expect(checkbox).not.toBeChecked();

  await checkbox.click();
  await expect(confirm).toBeHidden();
  await expect(checkbox).toBeChecked();
});
