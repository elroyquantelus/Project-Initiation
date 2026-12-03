#!/usr/bin/env node
// validate-in-shell: opens the test shell, pastes the four boxes into Single Click Mount,
// clicks Mount and reports what the shell shows. Called by validate_params.py.
//
// Usage: node validate-in-shell.js boxes.json [--headless] [--close] [--shell http://localhost:3003]
//   boxes.json = { "bootstrap": "<json text>", "initialize": "<json text>", "display": "\"edit\"", "instance": "\"simple\"" }
//   By default the browser stays open so you can look around. Close the window to finish (or use --close).

const { chromium } = require('playwright-core');
const fs = require('fs');

const args = process.argv.slice(2);
const shellFlagAt = args.indexOf('--shell');
const capFlagAt = args.indexOf('--capture');
const file = args.find((a, i) => !a.startsWith('--') && (shellFlagAt === -1 || i !== shellFlagAt + 1) && (capFlagAt === -1 || i !== capFlagAt + 1));
const headless = args.includes('--headless');
const autoClose = args.includes('--close');
const shellUrl = (args.includes('--shell') ? args[args.indexOf('--shell') + 1] : null) || 'http://localhost:3003';
if (!file) { console.error('Usage: node validate-in-shell.js boxes.json [--headless] [--close]'); process.exit(2); }
const captureAt = args.indexOf('--capture');
const capturePath = captureAt === -1 ? null : args[captureAt + 1]; // save the exact request the MFE sends to the BFF
const boxes = JSON.parse(fs.readFileSync(file, 'utf8'));

(async () => {
  const browser = await chromium.launch({ channel: 'chrome', headless });
  const page = await (await browser.newContext({ viewport: null })).newPage();
  const bff = [];
  let finishing = false; // set when this script is closing the browser itself
  // If the tab is closed before the run finishes, stop right away instead of hanging.
  page.on('close', () => { if (finishing) return; browser.close().catch(() => {}).finally(() => process.exit(0)); });
  page.on('response', async (res) => {
    if (/proxyApi\/(getEligibleRatePlans|getCatalogData)/.test(res.url())) {
      let body = ''; try { body = await res.text(); } catch (e) { /* ignore */ }
      bff.push({ call: res.url().split('/proxyApi/')[1].split('?')[0], status: res.status(), body });
    }
  });
  page.on('request', (req) => {
    if (capturePath && /proxyApi\/getEligibleRatePlans/.test(req.url())) {
      const keep = {};
      for (const [k, v] of Object.entries(req.headers())) if (/^(x-mfe-|env$|target$|content-type$|x-correlation)/i.test(k)) keep[k] = v;
      fs.writeFileSync(capturePath, JSON.stringify({ method: req.method(), url: req.url(), headers: keep, body: req.postData() ? JSON.parse(req.postData()) : null }, null, 2));
    }
  });
  let dialog = null;
  page.on('dialog', async (d) => { dialog = d.message(); await d.dismiss(); });

  try {
    await page.goto(shellUrl, { waitUntil: 'domcontentloaded' });
    // The Single Click Mount tab only shows when a saved scenario exists, so seed an empty one.
    await page.evaluate(() => localStorage.setItem('oneClickMount-Rate Plan Selection',
      JSON.stringify({ 'paste-target': { bootstrapParams: {}, initializeParams: {}, instanceMode: 'simple', displayMode: 'edit' } })));
    await page.reload();
    await page.getByText('Single Click Mount', { exact: true }).waitFor({ timeout: 30000 });

    const inputs = page.locator('input[type=text]');
    await inputs.nth(0).fill(boxes.bootstrap);
    await inputs.nth(1).fill(boxes.initialize);
    await inputs.nth(2).fill(boxes.display);
    await inputs.nth(3).fill(boxes.instance);
    console.log('Pasted the four boxes into the shell. Clicking Mount...');
    await page.getByText('Mount', { exact: true }).first().click();

    // Wait until the MFE either shows its error text or has had time to load its plans.
    const failedText = page.getByText("couldn't load");
    await Promise.race([
      failedText.first().waitFor({ timeout: 60000 }).catch(() => {}),
      page.waitForResponse((r) => /proxyApi\/getEligibleRatePlans/.test(r.url()), { timeout: 60000 }).then(() => page.waitForTimeout(4000)).catch(() => {}),
    ]);
    await page.waitForTimeout(500);

    const body = await page.evaluate(() => document.body.innerText);
    const eligible = bff.find((r) => r.call === 'getEligibleRatePlans');
    let plans = null;
    try { plans = JSON.parse(eligible.body).data; } catch (e) { /* no reply */ }
    const couldNotLoad = /couldn't load/i.test(body);

    if (dialog) console.log(`\nSHELL REJECTED THE BOXES: ${dialog}`);
    if (couldNotLoad) {
      console.log('\nRESULT: DID NOT MOUNT (the MFE says "this part of the page couldn\'t load")');
    } else if (Array.isArray(plans) && plans.length > 0) {
      console.log(`\nRESULT: MOUNTED OK (${plans.length} rate plan(s) loaded)`);
    } else if (Array.isArray(plans)) {
      console.log('\nRESULT: MOUNTED, BUT NO ELIGIBLE RATE PLANS');
    } else {
      console.log('\nRESULT: UNCLEAR (no rate plan reply from the BFF and no error text on the page)');
    }

    // What the BFF said, including the downstream reason when plans come back empty.
    for (const r of bff) {
      let d; try { d = JSON.parse(r.body); } catch (e) { d = null; }
      console.log(`  BFF ${r.call}: HTTP ${r.status}`);
      if (!d) continue;
      (d.bffAlerts || []).forEach((a) => console.log(`    alert: ${a.code} - ${a.message}`));
      if (d.bffError) console.log(`    bffError: ${d.bffError.code} - ${d.bffError.message}`);
      (d.downstreams || []).filter((x) => x.status >= 400).forEach((x) => {
        const e = x.criticalErrorData?.remoteResponse?.data?.errors?.[0];
        console.log(`    downstream ${x.httpMethod} ${x.status} ${x.url.slice(0, 90)}`);
        if (e) console.log(`      ${e.code}: ${e.reason || e.message}`);
      });
    }
  } catch (e) {
    console.log(`\nCould not run in the shell: ${e.message}`);
    console.log(`Is the MFE running at ${shellUrl}?`);
    finishing = true;
    await browser.close();
    process.exit(2);
  }

  if (autoClose || headless) { finishing = true; await browser.close(); return; }
  console.log('\nBrowser left open. Close the tab to finish.');
  // Closing the tab (or the window) shuts the whole browser and ends this process.
  await new Promise((resolve) => {
    browser.on('disconnected', resolve);
    page.on('close', resolve);
  });
  finishing = true;
  await browser.close().catch(() => {});
  process.exit(0);
})();
