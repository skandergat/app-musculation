# EAS builds

The repository workflow `.github/workflows/eas-build.yml` creates an EAS build without requiring a local EAS CLI installation.

## One-time setup

1. In your Expo account, create an access token under **Account settings → Access Tokens**.
2. In GitHub, open **Settings → Secrets and variables → Actions**.
3. Add a repository secret named `EXPO_TOKEN`. Never paste the token into chat, source code, or a commit.

## Run a preview build

1. Open the repository's **Actions** tab.
2. Select **EAS build** and choose **Run workflow**.
3. Keep the defaults: profile `preview`, platform `android`.
4. Wait for the workflow to print the EAS build result and URL.

The preview profile points to the staging API. Use it for device QA before a production build.

## Production build

Select profile `production` only after preview QA. Set `confirm_production` to true. This workflow builds the app but does **not** submit it to Google Play or App Store Connect.

## Pre-build checks

The workflow installs the locked mobile dependencies and runs Expo install checks, Expo Doctor, Android permission validation, and brand asset validation before starting EAS.
