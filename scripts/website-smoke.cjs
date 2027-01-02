const assert = require("node:assert/strict");
const { chromium } = require("playwright");

(async () => {
  const browser = await chromium.launch({ headless: true });
  const pageErrors = [];
  const consoleErrors = [];
  const warnings = [];
  try {
    const page = await browser.newPage({ viewport: { width: 1280, height: 900 } });
    page.setDefaultTimeout(8000);
    page.on("pageerror", (error) => pageErrors.push(error.message));
    page.on("console", (message) => {
      if (message.type() === "error") consoleErrors.push(message.text());
    });

    await page.goto("http://127.0.0.1:8000/", { waitUntil: "domcontentloaded" });
    await page.waitForSelector(".screen-shot img");

    // Desktop navigation and high-resolution vector assets.
    assert.equal(await page.locator(".navlinks a").count(), 5);
    assert.equal(await page.locator("#mobile-nav-toggle").isVisible(), false);
    const images = page.locator(".screen-shot img");
    assert.equal(await images.count(), 3);
    for (let i = 0; i < 3; i += 1) {
      const dimensions = await images.nth(i).evaluate(async (img) => {
        await img.decode();
        return { width: img.naturalWidth, height: img.naturalHeight, complete: img.complete };
      });
      assert.deepEqual(dimensions, { width: 1080, height: 1920, complete: true });
    }

    // Open each lightbox and exercise all three close paths.
    const galleryButtons = page.locator("button[data-lightbox-src]");
    assert.equal(await galleryButtons.count(), 3);
    for (let i = 0; i < 3; i += 1) {
      await galleryButtons.nth(i).click();
      const dialog = page.locator("#screen-lightbox");
      await page.waitForFunction(() => document.querySelector("#screen-lightbox")?.open === true);
      const expected = await galleryButtons.nth(i).getAttribute("data-lightbox-src");
      assert.equal(await page.locator("#screen-lightbox-image").getAttribute("src"), expected);
      assert.ok((await galleryButtons.nth(i).getAttribute("aria-label") || "").length > 5);
      if (i === 0) {
        await page.locator("#screen-lightbox-close").click();
      } else if (i === 1) {
        await page.keyboard.press("Escape");
      } else {
        await page.mouse.click(8, 8);
      }
      await page.waitForFunction(() => document.querySelector("#screen-lightbox")?.open === false);
    }

    // Mobile navigation at a real phone viewport.
    await page.setViewportSize({ width: 390, height: 844 });
    const toggle = page.locator("#mobile-nav-toggle");
    await toggle.waitFor({ state: "visible" });
    assert.equal(await page.locator(".navlinks").isVisible(), false);
    await toggle.click();
    const mobileMenu = page.locator("#mobile-nav");
    await mobileMenu.waitFor({ state: "visible" });
    assert.equal(await toggle.getAttribute("aria-expanded"), "true");
    await mobileMenu.locator('a[href="#features"]').click();
    await page.waitForFunction(() => location.hash === "#features");
    assert.equal(await mobileMenu.isVisible(), false);
    assert.equal(await toggle.getAttribute("aria-expanded"), "false");

    // Roadmap filters and details.
    await page.setViewportSize({ width: 1280, height: 900 });
    await page.locator('[data-roadmap-filter="all"]').click();
    assert.equal(await page.locator(".road-card:visible").count(), 4);
    await page.locator('[data-roadmap-filter="current"]').click();
    assert.equal(await page.locator(".road-card:visible").count(), 1);
    await page.locator('[data-roadmap-filter="upcoming"]').click();
    assert.equal(await page.locator(".road-card:visible").count(), 3);
    await page.locator(".road-card[data-roadmap-stage='upcoming'] details summary").first().click();
    assert.equal(await page.locator(".road-card[data-roadmap-stage='upcoming'] details").first().evaluate((el) => el.open), true);

    // Hero video configuration and best-effort playback check.
    const video = page.locator("video").first();
    const videoConfig = await video.evaluate((el) => ({
      autoplay: el.autoplay,
      muted: el.muted,
      loop: el.loop,
      playsInline: el.playsInline,
      controls: el.controls,
      source: el.querySelector("source")?.src || "",
    }));
    assert.deepEqual(
      { autoplay: videoConfig.autoplay, muted: videoConfig.muted, loop: videoConfig.loop, playsInline: videoConfig.playsInline, controls: videoConfig.controls },
      { autoplay: true, muted: true, loop: true, playsInline: true, controls: true }
    );
    await page.waitForTimeout(4000);
    let playback = await video.evaluate((el) => ({ currentTime: el.currentTime, readyState: el.readyState, error: el.error?.message || null }));
    if (playback.currentTime <= 0 && !playback.error) {
      try {
        await video.evaluate((el) => el.play());
        await page.waitForTimeout(2500);
        playback = await video.evaluate((el) => ({ currentTime: el.currentTime, readyState: el.readyState, error: el.error?.message || null }));
      } catch (error) {
        warnings.push("Video playback could not be started in headless CI: " + error.message);
      }
    }
    if (playback.currentTime <= 0) warnings.push("Video playback did not advance in CI; inspect the Cloudinary response manually.");

    // Legal destinations exist; do not submit the deletion form.
    assert.match(await page.locator('footer a:has-text("Confidentialité")').getAttribute("href"), /\/privacy$/);
    assert.match(await page.locator('footer a:has-text("Suppression de compte")').getAttribute("href"), /\/account-deletion$/);

    if (pageErrors.length) {
      throw new Error("Browser page errors:\n" + pageErrors.join("\n"));
    }
    console.log(JSON.stringify({
      status: "passed",
      galleryImages: 3,
      lightboxClosePaths: ["close button", "Escape", "backdrop"],
      mobileViewport: "390x844",
      roadmap: "all/current/upcoming and details passed",
      video: { ...videoConfig, ...playback },
      warnings,
      consoleErrors
    }, null, 2));
  } finally {
    await browser.close();
  }
})().catch((error) => {
  console.error(error);
  process.exit(1);
});
