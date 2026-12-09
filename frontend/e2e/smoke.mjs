import { chromium } from "playwright";
import { mkdir } from "node:fs/promises";

const browser = await chromium.launch({ headless: true });
await mkdir("artifacts", { recursive: true });
const context = await browser.newContext({ viewport: { width: 1440, height: 1000 }, recordVideo: { dir: "artifacts", size: { width: 1280, height: 800 } } });
try {
  const page = await context.newPage();
  await page.goto("http://localhost:5173", { waitUntil: "networkidle" });
  await page.getByLabel("Email address").fill("agent@northstar.demo");
  await page.getByLabel("Password").fill("northstar-demo");
  await page.getByRole("button", { name: "Open support workspace" }).click();
  await page.getByRole("heading", { name: "Overview" }).waitFor({ timeout: 15000 });
  await page.screenshot({ path: "artifacts/enterprise-workspace-desktop.png", fullPage: true });

  // Keyboard smoke: focus must move to a visible, named interactive element.
  for (let index = 0; index < 8; index += 1) {
    await page.keyboard.press("Tab");
    const focused = await page.evaluate(() => {
      const element = document.activeElement;
      if (!element || element === document.body) return null;
      const label = element.getAttribute("aria-label")
        || element.getAttribute("aria-labelledby")
        || element.textContent?.trim();
      return { label, visible: element.getClientRects().length > 0 };
    });
    if (!focused || !focused.visible || !focused.label) {
      throw new Error("Keyboard focus must reach visible controls with accessible names.");
    }
  }

  await page.getByRole("button", { name: "Conversations", exact: true }).click({ force: true });
  await page.getByLabel("Follow-up question").fill("How do I enable SSO for my workspace?");
  await page.getByRole("button", { name: "Send" }).click();
  await page.getByText("SOURCE EVIDENCE").waitFor({ timeout: 20000 });

  await page.getByRole("button", { name: "Knowledge base" }).click();
  await page.getByRole("heading", { name: "Knowledge management" }).waitFor();

  await page.setViewportSize({ width: 390, height: 844 });
  const mobileNavigation = page.getByRole("button", { name: "Conversations" });
  if (await mobileNavigation.count() !== 1) {
    throw new Error("Mobile navigation must retain accessible names.");
  }
  await mobileNavigation.click();
  await page.getByRole("heading", { name: "Support conversation" }).waitFor();
  await page.screenshot({ path: "artifacts/enterprise-workspace-mobile.png", fullPage: true });
  const dimensions = await page.evaluate(() => ({width: document.documentElement.clientWidth, scrollWidth: document.documentElement.scrollWidth}));
  if (dimensions.scrollWidth > dimensions.width) throw new Error("Mobile layout has horizontal overflow.");
  await page.setViewportSize({ width: 320, height: 720 });
  const narrowDimensions = await page.evaluate(() => ({
    width: document.documentElement.clientWidth,
    scrollWidth: document.documentElement.scrollWidth
  }));
  if (narrowDimensions.scrollWidth > narrowDimensions.width) {
    throw new Error("Narrow mobile layout has horizontal overflow.");
  }
  await page.setViewportSize({ width: 390, height: 844 });

  await page.getByRole("button", { name: "Sign out" }).click();
  await page.getByRole("heading", { name: "Welcome back" }).waitFor();
  await page.getByLabel("Email address").fill("agent@bluepeak.demo");
  await page.getByLabel("Password").fill("bluepeak-demo");
  await page.getByRole("button", { name: "Open support workspace" }).click();
  await page.getByRole("heading", { name: "Overview" }).waitFor({ timeout: 15000 });
  if (await page.getByText("How do I enable SSO for my workspace?", { exact: true }).count() !== 0) {
    throw new Error("Conversation content must be cleared between tenant sessions.");
  }
  if (await page.getByRole("button", { name: "Audit & access", exact: true }).count() !== 0) {
    throw new Error("Support agents must not see the tenant-admin audit navigation.");
  }
  await page.getByRole("button", { name: "Customers", exact: true }).click();
  await page.getByLabel("Customer reference").fill("customer-maya");
  await page.getByRole("button", { name: "Load customer" }).click();
  await page.getByRole("alert").filter({ hasText: "Customer not found" }).waitFor({ timeout: 10000 });

  console.log("Chromium workspace smoke test passed: login, citations, tenant isolation, logout cleanup, role-based navigation and mobile layout.");
} finally {
  await context.close();
  await browser.close();
}
