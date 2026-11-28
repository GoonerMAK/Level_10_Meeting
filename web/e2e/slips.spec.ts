import { expect, test, type Page } from "@playwright/test";

import { signedIn } from "./session";

const FOLLOWS_WITHIN = { timeout: 2_000 };

const scoreCell = (page: Page) => page.getByRole("button", { name: /^New deals closed, week of Nov 9: .*Edit score$/ });

test("a score typed by mistake can be cleared back to blank", async ({ browser }) => {
  const blake = await signedIn(browser, "Blake Brooks");
  const heading = blake.getByRole("heading", { name: "Scorecard" }).first();

  await scoreCell(blake).click();
  await blake.getByLabel("Score for New deals closed, week of Nov 9").fill("7");
  await heading.click();
  await expect(scoreCell(blake)).toHaveAccessibleName(/: 7, /);

  await scoreCell(blake).click();
  await blake.getByLabel("Score for New deals closed, week of Nov 9").fill("");
  await heading.click();
  await expect(scoreCell(blake)).toHaveAccessibleName(/: no score, Pending/);
});

test("Make it an Issue asks first", async ({ browser }) => {
  const blake = await signedIn(browser, "Blake Brooks");

  await blake.getByRole("button", { name: "Make it an Issue: New deals closed, week of Oct 5" }).click({ force: true });
  const confirm = blake.getByRole("dialog", { name: "Make it an Issue?" });
  await expect(confirm).toContainText("New deals closed, week of Oct 5");
  await confirm.getByRole("button", { name: "Cancel" }).click();
  await expect(confirm).toBeHidden();
  await expect(blake.getByText("Issue created")).toHaveCount(0);
});

test("a To-Do added by mistake can be corrected or deleted", async ({ browser }) => {
  const blake = await signedIn(browser, "Blake Brooks");

  await blake.getByRole("button", { name: "Edit Prep Q1 planning agenda" }).click();
  const edit = blake.getByRole("dialog", { name: "Edit To-Do" });
  await edit.getByLabel("Title").fill("Prep the Q1 planning agenda");
  await edit.getByRole("button", { name: "Save" }).click();
  await expect(blake.getByText("Prep the Q1 planning agenda", { exact: true })).toBeVisible();

  await blake.getByRole("button", { name: "Delete Send portal beta invites" }).click();
  await blake.getByRole("dialog", { name: "Delete this To-Do?" }).getByRole("button", { name: "Delete" }).click();
  await expect(blake.getByText("Send portal beta invites", { exact: true })).toHaveCount(0);
});

test("an Issue title typo can be fixed", async ({ browser }) => {
  const blake = await signedIn(browser, "Blake Brooks");

  await blake.getByText("Support coverage on weekends").first().click();
  await blake.getByRole("button", { name: "Rename this Issue" }).click();
  await blake.getByLabel("Issue title").fill("Support coverage at weekends");
  await blake.getByRole("button", { name: "Save" }).click();
  await expect(blake.getByRole("dialog").getByRole("heading", { name: "Support coverage at weekends" })).toBeVisible();
});

test("the facilitator can go back a section and the second browser follows", async ({ browser }) => {
  const dana = await signedIn(browser, "Dana Diaz");
  const harper = await signedIn(browser, "Harper Hill");
  await dana.goto("/teams/team_ops");
  await harper.goto("/teams/team_ops");

  await dana.getByRole("button", { name: "Start meeting" }).click();
  await dana.getByRole("dialog", { name: "Start the meeting for everyone?" }).getByRole("button", { name: "Start meeting" }).click();
  await dana.getByRole("heading", { level: 1, name: "Scorecard" }).waitFor();
  await harper.getByRole("link", { name: /Join meeting/ }).click(FOLLOWS_WITHIN);

  await dana.getByRole("button", { name: "Next: IDS" }).click();
  await expect(harper.getByRole("heading", { level: 1, name: "IDS" })).toBeVisible(FOLLOWS_WITHIN);
  await dana.getByRole("button", { name: "Back: Scorecard" }).click();
  await expect(harper.getByRole("heading", { level: 1, name: "Scorecard" })).toBeVisible(FOLLOWS_WITHIN);
  await expect(harper.getByRole("button", { name: /^Back:/ })).toHaveCount(0);

  await dana.getByRole("button", { name: "End meeting" }).click();
  await dana.getByRole("dialog").getByRole("button", { name: "End meeting" }).click();
  await expect(dana.getByRole("heading", { level: 1, name: "Meeting summary" })).toBeVisible();
});
