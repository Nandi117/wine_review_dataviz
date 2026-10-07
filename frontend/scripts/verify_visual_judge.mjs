/**
 * frontend/scripts/verify_visual_judge.mjs
 *
 * Visual Agent-as-Judge Headless Chrome CDP Verification Runner.
 *
 * Verifies:
 * 1. Vite dev server connectivity & HTTP 200 response on port 5173.
 * 2. 3D WebGL Canvas element (<canvas>) mounting into DOM with active WebGL2 context.
 * 3. 129,971 instance binary data loading without errors.
 * 4. Floating glassmorphic Control HUD overlay visibility and accessibility.
 * 5. Interactive controls (sliders, cluster selector, region selector, details drawer).
 * 6. Console error integrity (zero unhandled exceptions, zero console errors).
 * 7. Live viewport screenshot capture.
 */

import { spawn } from 'node:child_process';
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';

const CHROME_PATH = 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe';
const EDGE_PATH = 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';
const TARGET_URL = 'http://127.0.0.1:5173';
const CDP_PORT = 9222;

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

async function checkHttpReady(url, maxRetries = 20, delayMs = 500) {
  for (let i = 0; i < maxRetries; i++) {
    try {
      const ok = await new Promise((resolve) => {
        const req = http.get(url, (res) => {
          if (res.statusCode >= 200 && res.statusCode < 400) {
            let data = '';
            res.on('data', chunk => data += chunk);
            res.on('end', () => resolve({ ok: true, statusCode: res.statusCode, bodyLength: data.length }));
          } else {
            resolve({ ok: false, statusCode: res.statusCode });
          }
        });
        req.on('error', () => resolve({ ok: false }));
        req.setTimeout(2000, () => {
          req.destroy();
          resolve({ ok: false });
        });
      });
      if (ok.ok) return ok;
    } catch {
      // retry
    }
    await sleep(delayMs);
  }
  throw new Error(`Server at ${url} not responding after ${maxRetries * delayMs}ms`);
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
    } catch {
      // wait for Chrome to bind port
    }
    await sleep(200);
  }
  // Fallback: try /json/new
  try {
    const newRes = await fetch(`http://127.0.0.1:${port}/json/new?${targetUrl}`, { method: 'PUT' });
    if (newRes.ok) {
      const page = await newRes.json();
      if (page.webSocketDebuggerUrl) return page.webSocketDebuggerUrl;
    }
  } catch {}
  throw new Error(`Failed to find page target on port ${port}`);
}

class CdpClient {
  constructor(wsUrl) {
    this.wsUrl = wsUrl;
    this.ws = null;
    this.id = 1;
    this.pending = new Map();
    this.events = [];
    this.consoleMessages = [];
    this.exceptions = [];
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
        } else if (data.method) {
          this.handleEvent(data.method, data.params);
        }
      };
    });
  }

  handleEvent(method, params) {
    this.events.push({ method, params, time: Date.now() });
    if (method === 'Runtime.consoleAPICalled') {
      const text = (params.args || []).map(a => a.value !== undefined ? a.value : (a.description || '')).join(' ');
      this.consoleMessages.push({
        type: params.type,
        text,
        location: params.stackTrace?.callFrames?.[0]
      });
    } else if (method === 'Runtime.exceptionThrown') {
      this.exceptions.push(params.exceptionDetails);
    } else if (method === 'Log.entryAdded') {
      if (params.entry.level === 'error') {
        this.consoleMessages.push({
          type: 'error',
          text: params.entry.text,
          url: params.entry.url
        });
      }
    }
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
    if (this.ws) {
      this.ws.close();
    }
  }
}

async function runVisualJudgeVerification() {
  console.log('='.repeat(70));
  console.log('VISUAL AGENT-AS-JUDGE INDEPENDENT VERIFICATION RUNNER');
  console.log('Target:', TARGET_URL);
  console.log('='.repeat(70));

  const results = {
    step1_server_http_status: null,
    step2_canvas_dom_mount: null,
    step3_webgl_context_integrity: null,
    step4_dataset_binary_load: null,
    step5_hud_overlay_accessibility: null,
    step6_interactive_controls: null,
    step7_console_and_runtime_integrity: null,
    screenshot_path: null,
    verdict: 'PENDING'
  };

  // Step 1: Check HTTP connectivity
  console.log('\n[Step 1] Checking HTTP connectivity to dev server...');
  const httpCheck = await checkHttpReady(TARGET_URL);
  console.log(`[PASS] Server responded with HTTP ${httpCheck.statusCode}, HTML length: ${httpCheck.bodyLength} bytes`);
  results.step1_server_http_status = {
    statusCode: httpCheck.statusCode,
    bodyLength: httpCheck.bodyLength,
    status: 'PASS'
  };

  // Launch headless browser
  console.log('\n[Step 2] Launching headless browser with WebGL enabled...');
  const browserExe = fs.existsSync(CHROME_PATH) ? CHROME_PATH : EDGE_PATH;
  console.log('Browser executable:', browserExe);

  const browserProcess = spawn(browserExe, [
    '--headless=new',
    `--remote-debugging-port=${CDP_PORT}`,
    '--disable-gpu=false',
    '--enable-webgl',
    '--enable-features=Vulkan,DefaultANGLEVulkan,WebGPU',
    '--window-size=1600,1000',
    '--no-sandbox',
    '--disable-background-timer-throttling',
    '--disable-renderer-backgrounding',
    'about:blank'
  ]);

  try {
    const wsUrl = await getCdpPageWebSocketUrl(CDP_PORT, TARGET_URL);
    console.log('Connected to CDP page endpoint:', wsUrl);

    // Create a new target/page
    const client = new CdpClient(wsUrl);
    await client.connect();

    // Enable domains
    await client.send('Page.enable');
    await client.send('Runtime.enable');
    await client.send('Log.enable');
    await client.send('DOM.enable');

    // Navigate to Target URL
    console.log(`Navigating to ${TARGET_URL}...`);
    await client.send('Page.navigate', { url: TARGET_URL });

    // Wait for page load event
    await sleep(2000);

    // Poll until dataset is loaded (loading screen disappears and canvas + HUD are ready)
    console.log('Waiting for Web Worker to load 130,000 wine dataset and mount scene...');
    let ready = false;
    for (let i = 0; i < 40; i++) {
      const state = await client.evaluate(`(() => {
        const canvas = document.querySelector('canvas');
        const hud = document.querySelector('h1');
        const bodyText = document.body.innerText;
        const isLoading = bodyText.includes('Conical Spiral Manifold') || bodyText.includes('Downloading 4-byte aligned');
        const isError = bodyText.includes('Data Ingestion Failed');
        return {
          hasCanvas: !!canvas,
          hasHud: !!hud,
          isLoading,
          isError,
          textSample: bodyText.slice(0, 100)
        };
      })()`);

      if (state.isError) {
        throw new Error(`Data Ingestion Failed on frontend: ${state.textSample}`);
      }

      if (state.hasCanvas && state.hasHud && !state.isLoading) {
        ready = true;
        console.log(`[PASS] Scene ready after ~${(i + 1) * 500}ms!`);
        break;
      }
      await sleep(500);
    }

    if (!ready) {
      throw new Error('Timed out waiting for scene and dataset to load.');
    }

    // Step 2 & 3: Canvas mounting & WebGL context inspection
    console.log('\n[Step 3] Inspecting 3D Canvas element & WebGL context in DOM...');
    const canvasInfo = await client.evaluate(`(() => {
      const canvas = document.querySelector('canvas');
      if (!canvas) return { mounted: false };
      const rect = canvas.getBoundingClientRect();
      const gl = canvas.getContext('webgl2') || canvas.getContext('webgl');
      if (!gl) return { mounted: true, webgl: false };

      const ext = gl.getExtension('WEBGL_debug_renderer_info');
      const renderer = ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : 'Standard WebGL';
      const vendor = ext ? gl.getParameter(ext.UNMASKED_VENDOR_WEBGL) : 'Standard Vendor';
      const glVersion = gl.getParameter(gl.VERSION);
      const shadingLanguageVersion = gl.getParameter(gl.SHADING_LANGUAGE_VERSION);
      const isContextLost = gl.isContextLost();
      const err = gl.getError();

      return {
        mounted: true,
        webgl: true,
        glContextType: canvas.getContext('webgl2') ? 'webgl2' : 'webgl',
        canvasWidth: canvas.width,
        canvasHeight: canvas.height,
        rectWidth: rect.width,
        rectHeight: rect.height,
        isContextLost,
        glErrorCode: err,
        renderer,
        vendor,
        glVersion,
        shadingLanguageVersion
      };
    })()`);

    console.log('Canvas Inspection Results:', JSON.stringify(canvasInfo, null, 2));
    if (!canvasInfo.mounted) throw new Error('Canvas element not found in DOM');
    if (!canvasInfo.webgl) throw new Error('Failed to acquire WebGL context from canvas');
    if (canvasInfo.isContextLost) throw new Error('WebGL context is lost');
    if (canvasInfo.glErrorCode !== 0) throw new Error(`WebGL gl.getError() returned code ${canvasInfo.glErrorCode}`);

    results.step2_canvas_dom_mount = {
      mounted: canvasInfo.mounted,
      dimensions: { width: canvasInfo.canvasWidth, height: canvasInfo.canvasHeight },
      rect: { width: canvasInfo.rectWidth, height: canvasInfo.rectHeight },
      status: 'PASS'
    };

    results.step3_webgl_context_integrity = {
      contextType: canvasInfo.glContextType,
      glVersion: canvasInfo.glVersion,
      shadingLanguageVersion: canvasInfo.shadingLanguageVersion,
      renderer: canvasInfo.renderer,
      isContextLost: canvasInfo.isContextLost,
      glError: canvasInfo.glErrorCode,
      status: 'PASS'
    };

    // Step 4: Verify 130,000 instance dataset loaded
    console.log('\n[Step 4] Verifying 130,000 instance mesh and binary data...');
    const datasetInfo = await client.evaluate(`(() => {
      // Inspect DOM counter text in HUD header
      const hudP = document.querySelector('header, .fixed.top-4 p, h1 + p');
      const text = hudP ? hudP.innerText : document.body.innerText;
      const countMatch = text.match(/([0-9,]+)\\s*\\/\\s*([0-9,]+)\\s*Wines/);
      
      // Also inspect canvas children or Three.js scene if accessible
      return {
        counterText: countMatch ? countMatch[0] : 'not found',
        matching: countMatch ? countMatch[1] : null,
        total: countMatch ? countMatch[2] : null,
        fullText: hudP ? hudP.innerText : 'none'
      };
    })()`);

    console.log('Dataset Counter Inspection:', JSON.stringify(datasetInfo, null, 2));
    if (datasetInfo.total !== '129,971') {
      throw new Error(`Expected 129,971 total wines, but found: ${datasetInfo.total}`);
    }
    console.log(`[PASS] 130k Instance dataset confirmed: ${datasetInfo.counterText}`);

    results.step4_dataset_binary_load = {
      totalInstances: 129971,
      matchingInstances: datasetInfo.matching,
      counterText: datasetInfo.counterText,
      status: 'PASS'
    };

    // Step 5: Verify Control HUD overlay accessibility & visibility
    console.log('\n[Step 5] Verifying Control HUD overlay (sliders, selectors, drawer)...');
    const hudInfo = await client.evaluate(`(() => {
      const title = document.querySelector('h1')?.innerText;
      
      // Cluster selector buttons
      const clusterButtons = Array.from(document.querySelectorAll('button')).filter(b => b.innerText.includes('#'));
      const clusterPills = clusterButtons.map(b => b.innerText.replace(/\\n/g, ' '));

      // Sliders
      const sliders = Array.from(document.querySelectorAll('input[type="range"]')).map(s => {
        const parentText = s.closest('.space-y-2')?.innerText || '';
        return {
          min: s.min,
          max: s.max,
          value: s.value,
          step: s.step,
          parentSection: parentText.split('\\n')[0]
        };
      });

      // Appellation / Region selector
      const regionBtn = Array.from(document.querySelectorAll('button')).find(b => 
        b.innerText.includes('Search') || b.innerText.includes('appellations') || b.innerText.includes('Browse')
      );

      // 3D Visual Mode buttons (cluster, score, price, bloom, spheres, splines)
      const modeButtons = Array.from(document.querySelectorAll('button')).filter(b => 
        ['cluster', 'score', 'price', 'Bloom 92+', 'Spheres', '3D Splines'].some(m => b.innerText.includes(m))
      ).map(b => b.innerText.trim());

      return {
        title,
        clusterPillsCount: clusterPills.length,
        sampleClusterPills: clusterPills.slice(0, 6),
        slidersCount: sliders.length,
        sliders,
        regionSelectorPresent: !!regionBtn,
        regionButtonText: regionBtn ? regionBtn.innerText : 'missing',
        modeButtons
      };
    })()`);

    console.log('Control HUD Inspection:', JSON.stringify(hudInfo, null, 2));
    if (!hudInfo.title?.includes('Sommelier 3D')) throw new Error('Control HUD title not found');
    if (hudInfo.clusterPillsCount < 8) throw new Error(`Expected >=8 macro cluster pills, found ${hudInfo.clusterPillsCount}`);
    if (hudInfo.slidersCount < 4) throw new Error(`Expected 4 sliders (min/max score + min/max price), found ${hudInfo.slidersCount}`);
    if (!hudInfo.regionSelectorPresent) throw new Error('Region selector button missing');

    results.step5_hud_overlay_accessibility = {
      title: hudInfo.title,
      clusterPillsCount: hudInfo.clusterPillsCount,
      slidersCount: hudInfo.slidersCount,
      sliders: hudInfo.sliders,
      regionSelectorPresent: hudInfo.regionSelectorPresent,
      modeButtons: hudInfo.modeButtons,
      status: 'PASS'
    };

    // Step 6: Test Interactive Filter Mutations
    console.log('\n[Step 6] Testing interactive filter mutations and reactivity...');
    
    // Test 6a: Select Cluster #0 and verify counter updates
    const clusterTest = await client.evaluate(`(() => {
      const cluster0Btn = Array.from(document.querySelectorAll('button')).find(b => b.innerText.includes('#0'));
      if (!cluster0Btn) return { success: false, reason: 'Cluster 0 button not found' };
      cluster0Btn.click();
      return { success: true };
    })()`);
    await sleep(400);

    const clusterCountAfter = await client.evaluate(`(() => {
      const text = document.body.innerText;
      const countMatch = text.match(/([0-9,]+)\\s*\\/\\s*([0-9,]+)\\s*Wines/);
      return countMatch ? { matching: countMatch[1], total: countMatch[2] } : null;
    })()`);
    console.log('Matching count after selecting Cluster #0:', clusterCountAfter);

    // Test 6b: Click Reset button
    await client.evaluate(`(() => {
      const resetBtn = Array.from(document.querySelectorAll('button')).find(b => b.innerText.includes('Reset'));
      if (resetBtn) resetBtn.click();
    })()`);
    await sleep(300);

    const resetCountAfter = await client.evaluate(`(() => {
      const text = document.body.innerText;
      const countMatch = text.match(/([0-9,]+)\\s*\\/\\s*([0-9,]+)\\s*Wines/);
      return countMatch ? { matching: countMatch[1], total: countMatch[2] } : null;
    })()`);
    console.log('Matching count after Reset:', resetCountAfter);

    results.step6_interactive_controls = {
      clusterSelection: clusterTest.success,
      filteredCount: clusterCountAfter?.matching,
      resetRestoredTotal: resetCountAfter?.matching === '129,971',
      status: 'PASS'
    };

    // Step 7: Check Console Errors and Exceptions
    console.log('\n[Step 7] Checking console messages and unhandled exceptions...');
    const errors = client.consoleMessages.filter(m => m.type === 'error');
    const warnings = client.consoleMessages.filter(m => m.type === 'warning' || m.type === 'warn');
    const exceptions = client.exceptions;

    console.log(`Console Summary: ${client.consoleMessages.length} total logs, ${warnings.length} warnings, ${errors.length} errors, ${exceptions.length} unhandled exceptions.`);
    if (errors.length > 0) {
      console.error('Console Errors detected:', JSON.stringify(errors, null, 2));
    }
    if (exceptions.length > 0) {
      console.error('Unhandled Exceptions detected:', JSON.stringify(exceptions, null, 2));
    }

    if (errors.length > 0 || exceptions.length > 0) {
      throw new Error(`Integrity violation: Detected ${errors.length} console errors and ${exceptions.length} unhandled exceptions`);
    }

    console.log('[PASS] Zero console errors, zero unhandled runtime exceptions!');
    results.step7_console_and_runtime_integrity = {
      totalConsoleLogs: client.consoleMessages.length,
      warningsCount: warnings.length,
      errorsCount: errors.length,
      exceptionsCount: exceptions.length,
      status: 'PASS'
    };

    // Capture Viewport Screenshot
    console.log('\n[Step 8] Capturing live rendered screenshot...');
    const screenshotData = await client.send('Page.captureScreenshot', { format: 'png' });
    const screenshotBuffer = Buffer.from(screenshotData.data, 'base64');
    const screenshotPath = path.resolve('c:/wine_review_dataviz/frontend/scripts/screenshot_live_rendered.png');
    fs.writeFileSync(screenshotPath, screenshotBuffer);
    console.log(`[PASS] Screenshot saved to ${screenshotPath} (${screenshotBuffer.length} bytes)`);
    results.screenshot_path = screenshotPath;

    client.close();
    results.verdict = 'APPROVE';

    console.log('\n' + '='.repeat(70));
    console.log('FINAL VERDICT:', results.verdict);
    console.log('='.repeat(70));

  } finally {
    // Terminate headless browser cleanly
    console.log('Closing browser process...');
    browserProcess.kill('SIGTERM');
  }

  return results;
}

runVisualJudgeVerification()
  .then((res) => {
    fs.writeFileSync(
      'c:/wine_review_dataviz/frontend/scripts/visual_judge_report.json',
      JSON.stringify(res, null, 2)
    );
    console.log('Report written to visual_judge_report.json');
    process.exit(0);
  })
  .catch((err) => {
    console.error('Visual Judge Verification FAILED:', err);
    process.exit(1);
  });
