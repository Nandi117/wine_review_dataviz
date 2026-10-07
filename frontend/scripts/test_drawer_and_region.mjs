/**
 * frontend/scripts/test_drawer_and_region.mjs
 *
 * Targeted verification of:
 * 1. Searchable Region Selector filtering (React controlled input)
 * 2. WineDetailsDrawer full inspection & Sensory Twins / Budget Dupe calculation
 */

import { spawn } from 'node:child_process';
import fs from 'node:fs';

const CHROME_PATH = 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe';
const TARGET_URL = 'http://127.0.0.1:5173';
const CDP_PORT = 9222;

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

async function getCdpPageWebSocketUrl(port, targetUrl) {
  for (let i = 0; i < 30; i++) {
    try {
      const listRes = await fetch(`http://127.0.0.1:${port}/json/list`);
      if (listRes.ok) {
        const pages = await listRes.json();
        const page = pages.find((p) => p.type === 'page' && p.webSocketDebuggerUrl);
        if (page) return page.webSocketDebuggerUrl;
      }
    } catch {}
    await sleep(200);
  }
  throw new Error(`Failed to find page target on port ${port}`);
}

class CdpClient {
  constructor(wsUrl) {
    this.wsUrl = wsUrl;
    this.ws = null;
    this.id = 1;
    this.pending = new Map();
    this.consoleMessages = [];
  }

  async connect() {
    return new Promise((resolve, reject) => {
      this.ws = new WebSocket(this.wsUrl);
      this.ws.onopen = () => resolve();
      this.ws.onerror = (err) => reject(err);
      this.ws.onmessage = (msg) => {
        const data = JSON.parse(msg.data);
        if (data.id && this.pending.has(data.id)) {
          const { resolve, reject } = this.pending.get(data.id);
          this.pending.delete(data.id);
          if (data.error) reject(data.error);
          else resolve(data.result);
        }
      };
    });
  }

  send(method, params = {}) {
    return new Promise((resolve, reject) => {
      const id = this.id++;
      this.pending.set(id, { resolve, reject });
      this.ws.send(JSON.stringify({ id, method, params }));
    });
  }

  async evaluate(expression) {
    const res = await this.send('Runtime.evaluate', {
      expression,
      returnByValue: true,
      awaitPromise: true
    });
    if (res.exceptionDetails) {
      throw new Error(`CDP Evaluate Exception: ${res.exceptionDetails.text}`);
    }
    return res.result.value;
  }

  close() {
    if (this.ws) this.ws.close();
  }
}

async function main() {
  const browserProcess = spawn(CHROME_PATH, [
    '--headless=new',
    `--remote-debugging-port=${CDP_PORT}`,
    '--disable-gpu=false',
    '--enable-webgl',
    '--window-size=1600,1000',
    '--no-sandbox',
    TARGET_URL
  ]);

  try {
    const wsUrl = await getCdpPageWebSocketUrl(CDP_PORT, TARGET_URL);
    const client = new CdpClient(wsUrl);
    await client.connect();

    await client.send('Page.enable');
    await client.send('Runtime.enable');

    console.log('Waiting for dataset ready...');
    for (let i = 0; i < 30; i++) {
      const ready = await client.evaluate(`(() => {
        return !!document.querySelector('canvas') && !document.body.innerText.includes('Downloading 4-byte');
      })()`);
      if (ready) break;
      await sleep(500);
    }

    // Part 1: Test Region Selector with React native value setter
    console.log('\n--- Part 1: Testing Searchable Region Selector with Napa Query ---');
    // 1. Open Region Selector
    const openRes = await client.evaluate(`(() => {
      const browseBtn = Array.from(document.querySelectorAll('button')).find(b => b.innerText.includes('Search 1,614'));
      if (!browseBtn) return { success: false, reason: 'Browse button not found' };
      browseBtn.click();
      return { success: true };
    })()`);
    console.log('Opened region dropdown:', openRes);
    await sleep(400);

    const regionSearch = await client.evaluate(`(() => {
      const input = document.querySelector('input[placeholder*="Filter by appellation"]');
      if (!input) return { success: false, reason: 'Input not found' };

      const nativeSetter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value').set;
      nativeSetter.call(input, 'Napa');
      input.dispatchEvent(new Event('input', { bubbles: true }));

      return { success: true, inputPresent: true };
    })()`);
    console.log('Typed Napa into region search:', regionSearch);
    await sleep(400);

    const regionSearchResults = await client.evaluate(`(() => {
      const listButtons = Array.from(document.querySelectorAll('button')).filter(b => b.innerText.includes('Napa'));
      const sample = listButtons.slice(0, 5).map(b => b.innerText.trim());

      // Click the first Napa button
      if (listButtons.length > 0) {
        listButtons[0].click();
      }

      return {
        matchingCount: listButtons.length,
        sample
      };
    })()`);
    console.log('Region Search Results:', regionSearchResults);

    await sleep(400);
    const countAfterRegion = await client.evaluate(`(() => {
      const text = document.body.innerText;
      const match = text.match(/([0-9,]+)\\s*\\/\\s*([0-9,]+)\\s*Wines/);
      return match ? { matching: match[1], total: match[2] } : null;
    })()`);
    console.log('Wines matching selected Napa region:', countAfterRegion);

    // Reset filters
    await client.evaluate(`(() => {
      const resetBtn = Array.from(document.querySelectorAll('button')).find(b => b.innerText.includes('Reset'));
      if (resetBtn) resetBtn.click();
    })()`);
    await sleep(300);

    // Part 2: Test Wine Details Drawer by triggering wine selection
    console.log('\n--- Part 2: Testing Wine Details Drawer & Sensory Twins ---');
    const drawerOpen = await client.evaluate(`(() => {
      // We can find internal fiber or call setSelectedWineId via React tree
      const elements = [document.querySelector('#root'), ...document.querySelectorAll('#root *')];
      let appFiber = null;
      for (const el of elements) {
        const k = Object.keys(el).find(k => k.startsWith('__reactFiber'));
        if (k && el[k]) {
          let cur = el[k];
          while (cur) {
            if (cur.elementType?.name === 'App' || cur.type?.name === 'App') {
              appFiber = cur;
              break;
            }
            cur = cur.return;
          }
          if (appFiber) break;
        }
      }
      if (!appFiber) return { success: false, reason: 'App fiber not found' };

      let hook = appFiber.memoizedState;
      let hookIdx = 0;
      let foundHook = false;
      const hookDump = [];
      while (hook) {
        hookIdx++;
        hookDump.push({
          idx: hookIdx,
          hasDispatch: typeof hook.queue?.dispatch === 'function',
          val: typeof hook.memoizedState === 'object' ? (hook.memoizedState ? 'obj' : 'null') : hook.memoizedState
        });
        // Hook 16 is selectedWineId!
        if (hookIdx === 16 && typeof hook.queue?.dispatch === 'function') {
          hook.queue.dispatch(42);
          foundHook = true;
        }
        hook = hook.next;
      }
      return { success: foundHook, hookIdx, hookDump };
    })()`);
    console.log('Wine selection dispatch result:', drawerOpen);
    await sleep(500);

    const drawerInspection = await client.evaluate(`(() => {
      const drawer = document.querySelector('aside');
      if (!drawer) return { drawerMounted: false };

      const title = drawer.querySelector('h2')?.innerText;
      const winery = drawer.querySelector('h2')?.previousElementSibling?.innerText;
      const variety = drawer.querySelector('h2')?.nextElementSibling?.innerText;
      const score = drawer.querySelector('.text-xl.font-bold')?.innerText;
      const tastingNote = drawer.querySelector('blockquote')?.innerText;
      const aromaTags = Array.from(drawer.querySelectorAll('span[class*="rounded-lg"]')).map(t => t.innerText.trim());
      const twins = Array.from(drawer.querySelectorAll('aside .cursor-pointer')).map(t => {
        return {
          header: t.querySelector('h4')?.innerText,
          points: t.querySelector('.text-xs.font-bold')?.innerText,
          price: t.querySelector('.text-xs.font-semibold')?.innerText,
          badge: t.querySelector('span[class*="rounded"]')?.innerText
        };
      });

      return {
        drawerMounted: true,
        title,
        winery,
        variety,
        score,
        tastingNote: tastingNote ? tastingNote.slice(0, 80) + '...' : null,
        aromaTags,
        twinsCount: twins.length,
        twins
      };
    })()`);
    console.log('Wine Details Drawer Inspection:', JSON.stringify(drawerInspection, null, 2));

    client.close();
  } finally {
    browserProcess.kill('SIGTERM');
  }
}

main().catch(err => {
  console.error('Test error:', err);
  process.exit(1);
});
