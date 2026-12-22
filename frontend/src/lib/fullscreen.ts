// Full screen for proctored tests. Kept outside the Proctor component so pages can enter and leave full screen
// without importing the component, and so the app can tell its own exits from the learner's.

export const fullscreenSupported = () => typeof document !== "undefined" && !!document.fullscreenEnabled;
export const isFullscreen = () => !!document.fullscreenElement;

/** Set while the app itself leaves full screen (the test is over, or a leave was detected), so it is not reported. */
let expectedExit = false;

/** True once for an exit the app asked for; the next exit counts again. */
export function consumeExpectedExit(): boolean {
  const was = expectedExit;
  expectedExit = false;
  return was;
}

/** Leave full screen once the proctored part (assessment and viva) is over. */
export function exitFullscreen(): void {
  if (!isFullscreen()) return;
  expectedExit = true;
  void document.exitFullscreen().catch(() => {
    expectedExit = false;
  });
}

/** Call from a click handler (a user gesture) so the browser allows full screen. */
export function enterFullscreen(): Promise<void> {
  if (!fullscreenSupported() || isFullscreen()) return Promise.resolve();
  return document.documentElement.requestFullscreen().catch(() => undefined);
}
