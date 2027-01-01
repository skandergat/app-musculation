import Constants from 'expo-constants';

const configuredApiUrl =
  (process.env.EXPO_PUBLIC_API_URL?.trim() || '').replace(/\\/+$/, '');

const appEnvironment =
  process.env.EXPO_PUBLIC_APP_ENV?.trim() || 'development';

const expoHostUri = Constants.expoConfig?.hostUri?.trim() || '';
const expoHost = expoHostUri
  ? expoHostUri.startsWith('[')
    ? expoHostUri.slice(1, expoHostUri.indexOf(']'))
    : expoHostUri.replace(/:\\d+$/, '')
  : '';
const localApiHost = expoHost.includes(':') ? `[${expoHost}]` : expoHost;

const localApiUrl = localApiHost
  ? `http://${localApiHost}:5001`
  : 'http://127.0.0.1:5001';

const isProductionBuild = appEnvironment === 'production';
const isPreviewBuild = appEnvironment === 'preview';
const productionApiHost = 'liftely-api.onrender.com';

function parseSecureApiUrl(value: string, environmentName: string): URL {
  let parsedUrl: URL;

  try {
    parsedUrl = new URL(value);
  } catch {
    throw new Error(
      `${environmentName} EXPO_PUBLIC_API_URL must be a valid absolute HTTPS URL.`,
    );
  }

  if (
    parsedUrl.protocol !== 'https:' ||
    !parsedUrl.hostname ||
    parsedUrl.username ||
    parsedUrl.password
  ) {
    throw new Error(
      `${environmentName} EXPO_PUBLIC_API_URL must be a valid absolute HTTPS URL.`,
    );
  }

  return parsedUrl;
}

// EAS sets NODE_ENV=production while bundling development, preview and
// production builds. Use the explicit app environment instead.
if (isProductionBuild) {
  if (!configuredApiUrl) {
    throw new Error(
      'EXPO_PUBLIC_API_URL must be configured for production.',
    );
  }

  const productionUrl = parseSecureApiUrl(
    configuredApiUrl,
    'Production',
  );

  if (productionUrl.hostname.toLowerCase() !== productionApiHost) {
    throw new Error(
      'Production builds must use the official LIFTELY production API.',
    );
  }
}

// Preview builds must use a dedicated HTTPS staging backend and fail closed.
if (isPreviewBuild) {
  if (!configuredApiUrl) {
    throw new Error(
      'Preview builds require a dedicated staging EXPO_PUBLIC_API_URL.',
    );
  }

  const previewUrl = parseSecureApiUrl(configuredApiUrl, 'Preview');

  if (previewUrl.hostname.toLowerCase() === productionApiHost) {
    throw new Error(
      'Preview builds cannot use the production LIFTELY API. Configure a dedicated staging backend.',
    );
  }
}

export const API_URL = configuredApiUrl || localApiUrl;

const DEFAULT_TIMEOUT_MS = 8000;

export async function apiFetch(
  input: RequestInfo | URL,
  init: RequestInit = {},
  timeoutMs = DEFAULT_TIMEOUT_MS,
): Promise<Response> {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), timeoutMs);

  try {
    return await fetch(input, {
      ...init,
      signal: controller.signal,
    });
  } catch (error: any) {
    if (error?.name === 'AbortError') {
      throw new Error(
        'Connexion au serveur impossible après ' +
          timeoutMs / 1000 +
          "s. Vérifiez que Flask est lancé et que l'adresse API est correcte.",
      );
    }

    throw error;
  } finally {
    clearTimeout(timeout);
  }
}
