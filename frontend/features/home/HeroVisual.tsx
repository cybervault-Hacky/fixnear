import { ArrowUpRight, FileClock, House, ScanLine, Wrench } from 'lucide-react';

/** Original abstract brand artwork, not a dashboard or fabricated customer record. */
export function HeroVisual() {
  return (
    <aside
      aria-labelledby="hero-visual-title"
      className="hero-critical home-artwork relative mx-auto w-full max-w-[510px]"
    >
      <h2 id="hero-visual-title" className="sr-only">
        A clearer connection between your home, repair decisions and service records
      </h2>
      <div className="home-art-grid" aria-hidden="true" />
      <div className="home-orbit home-orbit-outer" aria-hidden="true" />
      <div className="home-orbit home-orbit-inner" aria-hidden="true" />
      <div className="home-house" aria-hidden="true">
        <House size={112} strokeWidth={1.1} />
        <span className="home-house-spark" />
      </div>
      <div className="home-art-label home-label-top">
        <span className="home-art-icon">
          <Wrench size={19} aria-hidden="true" />
        </span>
        <div>
          <p className="text-xs text-muted">A considered approach</p>
          <p className="mt-1 text-sm font-semibold">Repair with clarity</p>
        </div>
        <ArrowUpRight size={17} aria-hidden="true" />
      </div>
      <div className="home-art-label home-label-bottom">
        <span className="home-art-icon">
          <FileClock size={19} aria-hidden="true" />
        </span>
        <div>
          <p className="text-xs text-muted">Keep the bigger picture</p>
          <p className="mt-1 text-sm font-semibold">Your home. Its history.</p>
        </div>
      </div>
      <div className="absolute bottom-6 left-6 right-6 flex items-center justify-between border-t border-white/20 pt-4 text-xs text-white/80">
        <span>Less uncertainty. More understanding.</span>
        <ScanLine size={19} aria-hidden="true" />
      </div>
    </aside>
  );
}
