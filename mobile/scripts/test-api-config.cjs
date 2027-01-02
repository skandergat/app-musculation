const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const ts = require('typescript');

const configPath = path.join(__dirname, '..', 'src', 'config', 'api.ts');
const source = fs.readFileSync(configPath, 'utf8');
const compiled = ts.transpileModule(source, {
  compilerOptions: {
    module: ts.ModuleKind.CommonJS,
    target: ts.ScriptTarget.ES2020,
    esModuleInterop: true,
  },
}).outputText;

function loadConfig({
  apiUrl = '',
  appEnv = 'development',
  nodeEnv = 'development',
  hostUri = '',
} = {}) {
  const module = { exports: {} };
  const context = {
    module,
    exports: module.exports,
    URL,
    process: {
      env: {
        EXPO_PUBLIC_API_URL: apiUrl,
        EXPO_PUBLIC_APP_ENV: appEnv,
        NODE_ENV: nodeEnv,
      },
    },
    require(name) {
      assert.equal(name, 'expo-constants');
      return { __esModule: true, default: { expoConfig: { hostUri } } };
    },
  };
  vm.runInNewContext(compiled, context, { filename: configPath });
  return module.exports;
}

// EAS uses NODE_ENV=production for every build profile. A development build
// without an explicit API URL must still load and use its local fallback.
assert.equal(
  loadConfig({ appEnv: 'development', nodeEnv: 'production' }).API_URL,
  'http://127.0.0.1:5001',
  'EAS development must not be mistaken for an app production environment',
);
assert.equal(
  loadConfig({ hostUri: '192.168.1.25:8081', nodeEnv: 'production' }).API_URL,
  'http://192.168.1.25:5001',
  'Development should use the Expo LAN host for the local Flask API',
);
assert.equal(
  loadConfig({ hostUri: '[fe80::1]:8081', nodeEnv: 'production' }).API_URL,
  'http://[fe80::1]:5001',
  'Development should normalize bracketed IPv6 Expo hosts',
);
assert.equal(
  loadConfig({
    apiUrl: 'https://staging.example.test/api/',
    appEnv: 'preview',
    nodeEnv: 'production',
  }).API_URL,
  'https://staging.example.test/api',
  'Preview should accept a dedicated HTTPS staging URL and remove trailing slashes',
);
assert.equal(
  loadConfig({
    apiUrl: 'https://liftely-api.onrender.com',
    appEnv: 'production',
    nodeEnv: 'production',
  }).API_URL,
  'https://liftely-api.onrender.com',
  'Production should accept its configured HTTPS API URL',
);

assert.throws(
  () => loadConfig({ appEnv: 'preview', nodeEnv: 'production' }),
  /Preview builds require a dedicated staging EXPO_PUBLIC_API_URL/,
  'Preview must fail closed when no staging URL is configured',
);
assert.throws(
  () =>
    loadConfig({
      apiUrl: 'https://liftely-api.onrender.com',
      appEnv: 'preview',
      nodeEnv: 'production',
    }),
  /Preview builds cannot use the production LIFTELY API/,
  'Preview must never target the production API host',
);
assert.throws(
  () =>
    loadConfig({
      apiUrl: 'http://staging.example.test',
      appEnv: 'preview',
      nodeEnv: 'production',
    }),
  /Preview EXPO_PUBLIC_API_URL must be a valid absolute HTTPS URL/,
  'Preview must reject non-HTTPS API URLs',
);
assert.throws(
  () => loadConfig({ appEnv: 'production', nodeEnv: 'production' }),
  /EXPO_PUBLIC_API_URL must be configured for production/,
  'Production must fail when its API URL is missing',
);
assert.throws(
  () =>
    loadConfig({
      apiUrl: 'https://other.example.test',
      appEnv: 'production',
      nodeEnv: 'production',
    }),
  /Production builds must use the official LIFTELY production API/,
  'Production must reject an API host other than the official production backend',
);
assert.throws(
  () =>
    loadConfig({
      apiUrl: 'http://liftely-api.onrender.com',
      appEnv: 'production',
      nodeEnv: 'production',
    }),
  /Production EXPO_PUBLIC_API_URL must be a valid absolute HTTPS URL/,
  'Production must reject non-HTTPS API URLs',
);
assert.throws(
  () =>
    loadConfig({
      apiUrl: '/relative-api',
      appEnv: 'production',
      nodeEnv: 'production',
    }),
  /Production EXPO_PUBLIC_API_URL must be a valid absolute HTTPS URL/,
  'Production must reject relative API URLs',
);

console.log('API URL configuration runtime tests: OK');
