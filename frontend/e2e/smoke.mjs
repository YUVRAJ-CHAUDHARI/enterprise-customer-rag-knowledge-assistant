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

  await page.getByRole("button", { name: "Conversations", exact: true }).click();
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
  console.log("Chromium workspace smoke test passed: login, chat citations, knowledge view, mobile navigation.");
} finally {
  await context.close();
  await browser.close();
}
