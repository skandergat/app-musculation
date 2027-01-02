const fs = require("node:fs");
const path = require("node:path");

const app = JSON.parse(fs.readFileSync(path.join(__dirname, "..", "app.json"), "utf8")).expo;
const android = app.android || {};
const blocked = new Set(android.blockedPermissions || []);
const explicit = new Set(android.permissions || []);
const forbidden = [
  "android.permission.RECORD_AUDIO",
  "android.permission.MODIFY_AUDIO_SETTINGS",
  "android.permission.FOREGROUND_SERVICE",
  "android.permission.FOREGROUND_SERVICE_MEDIA_PLAYBACK",
];
const plugins = (app.plugins || []).map((plugin) => Array.isArray(plugin) ? plugin[0] : plugin);
const failures = [];

for (const permission of forbidden) {
  if (!blocked.has(permission)) failures.push(`Missing blockedPermissions entry: ${permission}`);
  if (explicit.has(permission)) failures.push(`Forbidden explicit Android permission: ${permission}`);
}
if (plugins.includes("expo-audio")) failures.push("Unused expo-audio config plugin is enabled");
if (app.ios?.infoPlist?.NSMicrophoneUsageDescription) failures.push("Unexpected iOS microphone usage description");

if (failures.length) {
  console.error(failures.join("\n"));
  process.exit(1);
}
console.log("Android audio/microphone permissions are blocked; no microphone prompt is configured on iOS.");
