/**
 * id.ts — client-side identifier generation.
 */

/**
 * Prefer the platform UUID generator; fall back for non-secure
 * origins (plain http on a LAN IP) where crypto.randomUUID is absent.
 */
export function uid(prefix = ''): string {
  let core: string
  const cryptoObj = globalThis.crypto as Crypto | undefined

  if (cryptoObj && typeof cryptoObj.randomUUID === 'function') {
    core = cryptoObj.randomUUID()
  } else if (cryptoObj && typeof cryptoObj.getRandomValues === 'function') {
    const bytes = new Uint8Array(16)
    cryptoObj.getRandomValues(bytes)
    core = Array.from(bytes, (b) => b.toString(16).padStart(2, '0')).join('')
  } else {
    core = `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`
  }

  return prefix ? `${prefix}_${core}` : core
}
