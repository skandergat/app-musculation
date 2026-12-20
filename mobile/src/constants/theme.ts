/**
 * LIFTELY brand palette.
 * Dark values are sampled from the approved website reference screenshot.
 * Light mode keeps the same green identity on a clean white canvas.
 */
import { Platform } from 'react-native';

export const Colors = {
  light: {
    text: '#172018',
    background: '#FFFFFF',
    backgroundElement: '#F2F7EC',
    backgroundSelected: '#E4F2D8',
    textSecondary: '#657064',
    primary: '#75B83C',
    onPrimary: '#14200E',
    border: '#DCE7D5',
    surface: '#F8FBF5',
    accent: '#75B83C',
  },
  dark: {
    text: '#F2F5F1',
    background: '#0B0D0C',
    backgroundElement: '#121614',
    backgroundSelected: '#202B1D',
    textSecondary: '#A0AAA2',
    primary: '#C2F870',
    onPrimary: '#10150C',
    border: '#252D28',
    surface: '#121614',
    accent: '#C2F870',
  },
} as const;

export type ThemeColor = keyof typeof Colors.light & keyof typeof Colors.dark;

export const Fonts = Platform.select({
  ios: {
    sans: 'system-ui',
    serif: 'ui-serif',
    rounded: 'ui-rounded',
    mono: 'ui-monospace',
  },
  default: {
    sans: 'normal',
    serif: 'serif',
    rounded: 'normal',
    mono: 'monospace',
  },
  web: {
    sans: 'var(--font-display)',
    serif: 'var(--font-serif)',
    rounded: 'var(--font-rounded)',
    mono: 'var(--font-mono)',
  },
});

export const Spacing = {
  half: 2,
  one: 4,
  two: 8,
  three: 16,
  four: 24,
  five: 32,
  six: 64,
} as const;

export const BottomTabInset = Platform.select({ ios: 50, android: 80 }) ?? 0;
export const MaxContentWidth = 800;
