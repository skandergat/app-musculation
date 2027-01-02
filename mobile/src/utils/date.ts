/**
 * API timestamps created by the Flask service historically omit a timezone.
 * Render runs the service clock in UTC; interpret legacy naive ISO strings as
 * UTC before formatting them in the device's local timezone.
 */
export function parseApiDate(value: string): Date {
  const normalized = value.trim();
  const hasTimezone = /(?:Z|[+-]\d{2}:?\d{2})$/i.test(normalized);
  return new Date(hasTimezone ? normalized : \`\${normalized}Z\`);
}
