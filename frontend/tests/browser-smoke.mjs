/** Read-only local UI checks using credentials from ignored configuration. */
import { chromium } from '@playwright/test';
import { readFile, mkdir } from 'node:fs/promises';
import assert from 'node:assert/strict';

const root = new URL('../../', import.meta.url);
const seed = JSON.parse(await readFile(new URL('private/bootstrap.json', root), 'utf8'));
const output = new URL('private/previews/', root);
await mkdir(output, { recursive: true });
const browser = await chromium.launch({
  executablePath: process.env.CHROME_PATH ?? (process.platform === 'darwin' ? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' : undefined),
  headless: true,
});
const baseURL = process.env.SMOKE_URL ?? 'http://127.0.0.1:5173';
try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  await page.goto(baseURL);
  await page.getByRole('heading', { name: /A little more/ }).waitFor();
  await page.screenshot({ path: new URL('landing.png', output).pathname, fullPage: true });
  await page.getByRole('button', { name: 'Log in', exact: true }).click();
  await page.getByLabel('Username', { exact: true }).fill(seed.users[0].username);
  await page.getByLabel('Password', { exact: true }).fill(seed.users[0].password);
  await page.getByRole('button', { name: 'Log in', exact: true }).click();
  await page.getByText('Available balance', { exact: true }).waitFor();
  await page.screenshot({ path: new URL('dashboard.png', output).pathname, fullPage: true });
  for (const name of ['Transactions', 'Documents', 'Profile', 'Scheduled payments']) {
    await page.getByRole('button', { name, exact: true }).click();
    await page.waitForTimeout(200);
    assert.equal(await page.getByRole('alert').count(), 0, `${name} shows an error`);
  }
  await page.getByRole('button', { name: 'Open chatbot', exact: true }).click();
  await page.getByLabel('Message Raksha').waitFor();
  await page.getByRole('button', { name: 'Close chatbot', exact: true }).first().click();
  await page.getByRole('button', { name: 'Log out', exact: true }).click();
  await page.getByRole('heading', { name: /A little more/ }).waitFor();
  await page.setViewportSize({ width: 390, height: 844 });
  await page.screenshot({ path: new URL('mobile.png', output).pathname, fullPage: true });
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth), 'Mobile landing overflows');
  console.log('Local browser smoke passed: landing, client login/account, banking tabs, chat panel, logout, and mobile layout. No money-moving actions ran.');
} finally {
  await browser.close();
}
