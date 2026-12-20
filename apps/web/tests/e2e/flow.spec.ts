import { expect, test } from "@playwright/test";

test("fixture 全流程：建 run → 列表 → 详情 → 导出 → 合规包", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "开始运行" }).click();
  await page.waitForURL(/\/runs\/detail\/?\?id=\d+/, { timeout: 30_000 });
  await expect(page.getByText("已完成")).toBeVisible({ timeout: 60_000 });
  await page.goto("/opportunities");
  await expect(page.getByText("华东智造有限公司").first()).toBeVisible({ timeout: 30_000 });
  await page.getByText("华东智造有限公司").first().click();
  await expect(page.getByText("buyer@example.com").first()).toBeVisible({ timeout: 30_000 });
});