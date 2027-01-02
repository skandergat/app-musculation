const fs = require("node:fs");
const path = require("node:path");

const root = path.join(__dirname, "..");
const expo = JSON.parse(fs.readFileSync(path.join(root, "app.json"), "utf8")).expo;
const assets = [
  ["assets/images/icon.png", 1024, 1024],
  ["assets/images/android-icon-foreground.png", 432, 432],
  ["assets/images/android-icon-monochrome.png", 432, 432],
  ["assets/images/splash-icon.png", 512, 512],
  ["assets/images/favicon.png", 64, 64],
];
const failures = [];

for (const [relative, expectedWidth, expectedHeight] of assets) {
  const file = path.join(root, relative);
  if (!fs.existsSync(file)) {
    failures.push(`Missing brand asset: ${relative}`);
    continue;
  }
  const bytes = fs.readFileSync(file);
  if (bytes.length < 100 || bytes.toString("hex", 0, 8) !== "89504e470d0a1a0a") {
    failures.push(`Invalid PNG asset: ${relative}`);
    continue;
  }
  const width = bytes.readUInt32BE(16);
  const height = bytes.readUInt32BE(20);
  if (width !== expectedWidth || height !== expectedHeight) {
    failures.push(`Unexpected dimensions for ${relative}: ${width}x${height}`);
  }
}

if (expo.icon !== "./assets/images/icon.png") failures.push("App icon does not use the official green/white icon");
if (expo.web?.favicon !== "./assets/images/favicon.png") failures.push("Web favicon does not use the official green/white favicon");
const adaptive = expo.android?.adaptiveIcon || {};
if (adaptive.backgroundColor !== "#FFFFFF") failures.push("Android adaptive icon background must be white");
if (adaptive.backgroundImage) failures.push("Legacy adaptive icon background image is still configured");
if (adaptive.foregroundImage !== "./assets/images/android-icon-foreground.png") failures.push("Android adaptive foreground path is incorrect");
if (adaptive.monochromeImage !== "./assets/images/android-icon-monochrome.png") failures.push("Android monochrome icon path is incorrect");
const splash = (expo.plugins || []).find((plugin) => Array.isArray(plugin) && plugin[0] === "expo-splash-screen")?.[1] || {};
if (splash.image !== "./assets/images/splash-icon.png" || splash.backgroundColor !== "#FFFFFF") failures.push("Light splash screen is not configured with the green logo on white");
if (splash.dark?.image !== "./assets/images/splash-icon.png" || splash.dark?.backgroundColor !== "#000000") failures.push("Dark splash screen is not configured with the green logo on black");

if (failures.length) {
  console.error(failures.join("\n"));
  process.exit(1);
}
console.log("Brand assets and light/dark icon configuration are valid.");
