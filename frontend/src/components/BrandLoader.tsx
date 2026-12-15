// Full-screen TalentPath loading screen: the hummingbird flies an oval path around the wordmark.
// The styles live in public/loader.css (linked from index.html), so the same screen also shows
// before the app's JavaScript has loaded.

export function BrandLoader({ message = "Preparing your learning path" }: { message?: string }) {
  return (
    <div className="tp-loader" role="status" aria-live="polite" data-testid="brand-loader">
      <div className="tp-loader-stage" aria-hidden>
        <svg className="tp-loader-track" viewBox="0 0 460 220">
          <path d="M 15 110 A 215 58 0 1 0 445 110 A 215 58 0 1 0 15 110" />
        </svg>
        <p className="tp-loader-word">TalentPath</p>
        <div className="tp-loader-bird"><img src="/logo-mark.png" alt="" /></div>
      </div>
      <p className="tp-loader-text">{message}</p>
    </div>
  );
}
