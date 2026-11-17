#!/usr/bin/env node
// capture-defaults: runs the shell with its own default values, uses the shell's Save Scenario
// button, and writes what it stored to ../bank/shell-defaults.json. Needs the MFE running.
// Usage: node capture-defaults.js [--shell http://localhost:3003]

const { chromium } = require('playwright-core');
const fs = require('fs');
const path = require('path');

const args = process.argv.slice(2);
const shellUrl = (args.includes('--shell') ? args[args.indexOf('--shell') + 1] : null) || 'http://localhost:3003';
const KEY = 'oneClickMount-Rate Plan Selection';

(async () => {
  const browser = await chromium.launch({ channel: 'chrome', headless: true });
  const page = await (await browser.newContext()).newPage();
  await page.goto(shellUrl);
  await page.getByText('Bootstrap MFE', { exact: true }).waitFor({ timeout: 30000 });

  // proxy-hub only works on the deployed hub
  const row = page.locator("xpath=(//*[contains(normalize-space(text()),'(mfeProxyUrl)')])[1]/ancestor::div[.//input[@type='text']][1]");
  await row.locator('input[type=text]').last().fill('/proxyApi');
  await page.getByText('Bootstrap MFE', { exact: true }).click();
  await page.getByText('Continue to UI', { exact: true }).click({ timeout: 30000 });
  await page.getByText('Initialize', { exact: true }).last().waitFor({ timeout: 30000 });
  await page.getByText('Initialize', { exact: true }).last().click();
  await page.getByText('Save Scenario', { exact: true }).first().waitFor({ timeout: 60000 });

  // name box sits next to the Save Scenario button
  const nameBox = page.locator("xpath=//*[normalize-space(text())='Save Scenario']/preceding::input[@type='text'][1]");
  await nameBox.fill('shell-defaults');
  await page.getByText('Save Scenario', { exact: true }).first().click();
  await page.waitForTimeout(500);

  const raw = await page.evaluate((k) => localStorage.getItem(k), KEY);
  await browser.close();
  if (!raw) { console.error('Nothing was saved by the shell. Is the page in Initialized state?'); process.exit(1); }
  const saved = JSON.parse(raw)['shell-defaults'];
  const out = path.join(__dirname, '..', 'bank', 'shell-defaults.json');
  fs.mkdirSync(path.dirname(out), { recursive: true });
  fs.writeFileSync(out, JSON.stringify(saved, null, 2));
  console.log(`Wrote ${out}`);
  console.log('bootstrap keys :', Object.keys(saved.bootstrapParams).join(', '));
  console.log('initialize keys:', Object.keys(saved.initializeParams).length);
})();
