#!/usr/bin/env node
// mount-wizard: mounts init params in a test shell that has no Single Click Mount (add-ons, promotion).
// Steps (the same ones you click by hand): proxy-local, Bootstrap MFE, Continue to UI, fill the Initialize form,
// Initialize, Mount. Then it reports the Initialize result and what the MFE's call returned.
//
// Usage: node mount-wizard.js params.json [--shell http://localhost:3021] [--call getAvailableAddOns] [--headless] [--close]
//   params.json = the init params object. The form boxes are filled in the order the MFE contract lists them.

const { chromium } = require('playwright-core');
const fs = require('fs');

const args = process.argv.slice(2);
const val = (flag, dflt) => (args.includes(flag) ? args[args.indexOf(flag) + 1] : dflt);
const file = args.find((a, i) => !a.startsWith('--') && (i === 0 || !['--shell', '--call'].includes(args[i - 1])));
const shellUrl = val('--shell', 'http://localhost:3021');
const call = val('--call', 'getAvailableAddOns');
const headless = args.includes('--headless');
const autoClose = args.includes('--close');
if (!file) { console.error('Usage: node mount-wizard.js params.json [--shell url] [--call name] [--headless] [--close]'); process.exit(2); }
const params = JSON.parse(fs.readFileSync(file, 'utf8'));

// Order of the text boxes in the Initialize form (add-ons contract). The check below stops a run if the form changes.
const ORDER = ['quoteId', 'enableSingleClickNavigation', 'operationMode', 'channelId', 'customerId', 'productFamilyName',
  'salesChannel', 'accountLevelDetails', 'subscribers', 'selectedOptionalAddOns', 'transactionType', 'allowSubscriberSelection',
  'showSingleSubscriber', 'hideRatePlanBanner', 'hideAddOnCategories', 'standaloneKoodoChoiceAddonsFlowInd', 'hideKoodoChoiceAddonsInd',
  'tmfVersionName', 'mfeSnapshotID', 'mfeBrand', 'mfeTheme', 'mfeLang', 'mfeContentfulConfig', 'mfeUnleashOverrideConfig'];
const text = (v) => (v === undefined || v === null ? '' : typeof v === 'object' ? JSON.stringify(v) : String(v));
const finish = async (browser, code) => { await browser.close().catch(() => {}); process.exit(code); };

(async () => {
  const browser = await chromium.launch({ channel: 'chrome', headless });
  const page = await (await browser.newContext({ viewport: { width: 1100, height: 900 } })).newPage();
  const seen = [];
  page.on('request', (rq) => { if (process.env.DUMP_REQ && rq.url().includes('/proxyApi/' + call)) fs.writeFileSync(process.env.DUMP_REQ, rq.postData() || ''); });
  page.on('response', async (res) => {
    if (res.url().includes('/proxyApi/' + call)) {
      let body = ''; try { body = await res.text(); } catch (e) { /* ignore */ }
      seen.push({ status: res.status(), body });
    }
  });
  try {
    await page.goto(shellUrl, { waitUntil: 'domcontentloaded' });
    await page.getByText('Bootstrap MFE', { exact: true }).waitFor({ timeout: 30000 });
    await page.locator('select', { has: page.locator('option', { hasText: 'proxy-local' }) }).selectOption({ label: 'proxy-local' });
    await page.getByText('Bootstrap MFE', { exact: true }).click();
    await page.getByText('Continue to UI', { exact: true }).click();
    await page.getByText('Initialize', { exact: true }).last().waitFor({ timeout: 30000 });

    const inputs = page.locator('input[type=text]');
    const n = await inputs.count();
    if (n !== ORDER.length) throw new Error(`The Initialize form has ${n} text boxes, expected ${ORDER.length}. The MFE contract changed; update ORDER in mount-wizard.js.`);
    for (let i = 0; i < ORDER.length; i++) {
      const k = ORDER[i];
      let v = params[k];
      if (k === 'selectedOptionalAddOns' && v === undefined) v = []; // the shell has no sample for this one
      if (k === 'mfeContentfulConfig' && v === undefined) v = {};
      if (k === 'mfeUnleashOverrideConfig' && v === undefined) v = {};
      await inputs.nth(i).fill(text(v));
    }
    console.log('Filled the Initialize form. Clicking Initialize...');
    await page.getByText('Initialize', { exact: true }).last().click();
    await page.getByText('Initialization Validation Result').waitFor({ timeout: 120000 });
    const body0 = await page.evaluate(() => document.body.innerText);
    const ok = /"successInd":\s*bool\s*true/.test(body0.replace(/\n/g, ''));
    const code = (body0.replace(/\n/g, '').match(/"errorCode":\s*string\s*"([^"]+)"/) || [])[1];
    if (!ok) {
      const last = seen[seen.length - 1];
      let d = {}; try { d = JSON.parse(last.body); } catch (e) { /* ignore */ }
      console.log(`\nRESULT: DID NOT INITIALIZE (${code || 'successInd false'}${d.bffError ? ': ' + d.bffError.message : ''})`);
      return finish(browser, 0);
    }
    await page.getByText('Mount', { exact: true }).last().click();
    await page.waitForTimeout(4000);
    const last = seen[seen.length - 1];
    let n2 = null; try { n2 = JSON.parse(last.body).data.addOns.length; } catch (e) { /* no reply */ }
    const page2 = await page.evaluate(() => document.body.innerText);
    if (n2 > 0) console.log(`\nRESULT: MOUNTED OK (${n2} add-on(s) loaded)`);
    else if (n2 === 0) console.log('\nRESULT: MOUNTED, BUT NO ADD-ONS');
    else console.log(`\nRESULT: UNCLEAR (no ${call} reply)`);
    if (last) console.log(`  BFF ${call}: HTTP ${last.status}`);
    if (!headless && !autoClose) { console.log('\nBrowser left open. Close the tab to finish.'); await new Promise((r) => browser.on('disconnected', r)); }
  } catch (e) {
    console.log(`\nCould not run in the shell: ${e.message}`);
    console.log(`Is the MFE running at ${shellUrl}?`);
    return finish(browser, 2);
  }
  await finish(browser, 0);
})();
