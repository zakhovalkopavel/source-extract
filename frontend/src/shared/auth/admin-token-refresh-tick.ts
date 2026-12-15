/** Periodic callback used to rotate the admin access token before it expires. */
export class AdminTokenRefreshTick {
  static start(
    onTick: () => void | Promise<void>,
    intervalMs: number,
  ): () => void {
    void onTick();
    const id = window.setInterval(() => {
      void onTick();
    }, intervalMs);
    return () => {
      window.clearInterval(id);
    };
  }
}
