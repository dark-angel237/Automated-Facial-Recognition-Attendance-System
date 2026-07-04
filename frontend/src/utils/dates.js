/**
 * Parse an ISO date string returned by the backend.
 * The backend stores datetimes as UTC-naive strings (no 'Z' suffix).
 * Without the 'Z', browsers interpret the string as LOCAL time, causing
 * a timezone offset error (e.g. UTC+1 users see times 1 hour behind).
 * Appending 'Z' tells the browser to treat the value as UTC and convert
 * correctly to local time.
 */
export function parseApiDate(str) {
  if (!str) return null
  const hasZone = /[Zz]$|[+-]\d{2}:?\d{2}$/.test(str)
  return new Date(hasZone ? str : str + 'Z')
}
