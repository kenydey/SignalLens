import { expect, test } from "@playwright/test";

test("设置中心：保存模型/密钥掩码/持久化/恢复默认", async ({ page }) => {
  page.on("dialog", (dialog) => void dialog.accept());
  await page.goto("/settings");
  await expect(page.getByRole("heading", { name: "设置" })).toBeVisible({ timeout: 30000 });
  const model = page.locator("#ds-model");
  await expect(model).toHaveValue("deepseek-chat");

  // 修改非密钥字段 → 保存 → 刷新后仍保留
  await model.fill("e2e-model");
  await page.getByRole("button", { name: "保存设置" }).click();
  await expect(page.getByText("已保存，下一轮运行生效")).toBeVisible({ timeout: 15000 });
  await page.reload();
  await expect(page.locator("#ds-model")).toHaveValue("e2e-model");

  // 设置密钥 → 保存 → 只显示掩码；接口响应不含明文
  const secret = "sk-e2e-1234567890";
  await page.getByLabel("DeepSeek API Key").fill(secret);
  await page.getByRole("button", { name: "保存设置" }).click();
  await expect(page.getByText("已保存，下一轮运行生效")).toBeVisible({ timeout: 15000 });
  await page.reload();
  await expect(page.locator("#ds-model")).toHaveValue("e2e-model");
  const keyInput = page.getByLabel("DeepSeek API Key");
  await expect(keyInput).toHaveValue("");
  await expect(keyInput).toHaveAttribute("placeholder", /…7890/);
  const raw = await page.evaluate(async () => (await (await fetch("/api/v1/settings")).text()));
  expect(raw).not.toContain(secret);
  const parsed = JSON.parse(raw);
  expect(parsed.secrets.deepseek_api_key.configured).toBe(true);
  expect(parsed.secrets.deepseek_api_key.hint).toBe("…7890");

  // 恢复默认 → 回到初始值
  await page.getByRole("button", { name: "恢复默认" }).click();
  await expect(page.getByText("已恢复默认")).toBeVisible({ timeout: 15000 });
  await page.reload();
  await expect(page.locator("#ds-model")).toHaveValue("deepseek-chat");
  await expect(page.getByLabel("DeepSeek API Key")).toHaveAttribute("placeholder", /未配置/);
});
