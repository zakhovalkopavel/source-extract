/** Decode JWT `exp` without verifying the signature (client UX only). */
export class AdminJwtExpiry {
  static readExpMs(token: string): number | null {
    try {
      const part = token.split('.')[1];
      if (!part) {
        return null;
      }
      const json = atob(part.replace(/-/g, '+').replace(/_/g, '/'));
      const payload = JSON.parse(json) as { exp?: number };
      return typeof payload.exp === 'number' ? payload.exp * 1000 : null;
    } catch {
      return null;
    }
  }

  static isFreshEnough(
    token: string,
    leadMs: number,
    nowMs: number = Date.now(),
  ): boolean {
    const expMs = AdminJwtExpiry.readExpMs(token);
    if (expMs == null) {
      return false;
    }
    return expMs - leadMs > nowMs;
  }
}
