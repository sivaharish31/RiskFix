import { useEffect, useRef, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { Shield, ChevronRight, ChevronLeft } from "lucide-react";
import { CinematicScene } from "./CinematicScene";

interface LandingPageProps {
  onEnterDashboard: () => void;
}

const STAGES = [
  {
    eyebrow: "RISKFIX · AUDIT INTELLIGENCE",
    titleWhite: "Risk intelligence,",
    titleLavender: "at every scale.",
    sub: "AI-assisted audit analysis, persistent memory and explainable controls — built for modern compliance teams.",
    cta: null,
    scale: "GALAXY SCALE",
  },
  {
    eyebrow: "01 · DISCOVERY",
    titleWhite: "Every finding",
    titleLavender: "has a source.",
    sub: "RiskFix analyses documents, extracts findings and traces each risk back to its evidence.",
    cta: null,
    scale: "1.2 kpc",
  },
  {
    eyebrow: "02 · CONNECTIONS",
    titleWhite: "Controls, evidence",
    titleLavender: "and risk — in orbit.",
    sub: "See how risk findings, controls and evidence documents interconnect across your audit universe.",
    cta: null,
    scale: "5 AU",
  },
  {
    eyebrow: "03 · YOUR ENVIRONMENT",
    titleWhite: "Your organisation's",
    titleLavender: "risk environment.",
    sub: "Every risk, every control, every piece of evidence — mapped to your reality.",
    cta: null,
    scale: "12,700 km",
  },
  {
    eyebrow: null,
    titleWhite: "Make risk visible.",
    titleLavender: "Start now.",
    sub: "Open the RiskFix dashboard to begin auditing your documents and discovering risk.",
    cta: "Open Dashboard",
    scale: "YOU ARE HERE",
  },
] as const;

const textVariants = {
  hidden:  { opacity: 0, y: 22 },
  visible: { opacity: 1, y: 0,  transition: { duration: 0.5, ease: "easeOut" as const, staggerChildren: 0.08 } },
  exit:    { opacity: 0, y: -14, transition: { duration: 0.3, ease: "easeIn"  as const } },
};

const childVariants = {
  hidden:  { opacity: 0, y: 14 },
  visible: { opacity: 1, y: 0,  transition: { duration: 0.42, ease: "easeOut" as const } },
};

export function LandingPage({ onEnterDashboard }: LandingPageProps) {
  const scrollRef      = useRef(0);
  const [progress, setProgress] = useState(0);
  const [prefersReducedMotion] = useState(
    () => typeof window !== "undefined"
      ? window.matchMedia("(prefers-reduced-motion: reduce)").matches
      : false
  );

  const currentStage = progress >= 0.80 ? 4
    : progress >= 0.60 ? 3
    : progress >= 0.40 ? 2
    : progress >= 0.20 ? 1
    : 0;

  // Reset scroll on mount
  useEffect(() => {
    window.scrollTo({ top: 0 });
  }, []);

  // Track scroll progress
  useEffect(() => {
    const handle = () => {
      const max = document.documentElement.scrollHeight - window.innerHeight;
      const p   = max > 0 ? Math.min(window.scrollY / max, 1) : 0;
      scrollRef.current = p;
      setProgress(p);
    };
    window.addEventListener("scroll", handle, { passive: true });
    return () => window.removeEventListener("scroll", handle);
  }, []);

  const scrollToStage = (stage: number) => {
    const max = document.documentElement.scrollHeight - window.innerHeight;
    const target = ((stage + 0.5) / 5) * max;
    window.scrollTo({ top: target, behavior: prefersReducedMotion ? "auto" : "smooth" });
  };

  const stage = STAGES[currentStage];

  return (
    <>
      {/* ── Full-screen 3D cinematic scene (position: fixed) ──── */}
      <CinematicScene scrollRef={scrollRef} prefersReducedMotion={prefersReducedMotion} />

      {/* ── Top nav (always visible) ───────────────────────────── */}
      <nav className="landing-nav">
        <div className="landing-brand">
          <div className="landing-brand-mark"><Shield size={18} /></div>
          <span className="landing-brand-name">riskfix<span>.</span></span>
        </div>
        <button className="landing-enter-btn" onClick={onEnterDashboard}>
          Open Dashboard <ChevronRight size={14} />
        </button>
      </nav>

      {/* ── Fixed UI overlay: text, dots, scale, cue ──────────── */}
      <div className="landing-ui-overlay">

        {/* Stage text */}
        <div className="landing-text-layer">
          <AnimatePresence mode="wait">
            <motion.div
              key={currentStage}
              className={`landing-stage ${currentStage === 4 ? "landing-stage--center" : ""}`}
              variants={textVariants}
              initial="hidden"
              animate="visible"
              exit="exit"
            >
              {stage.eyebrow && (
                <motion.div variants={childVariants} className="landing-eyebrow">
                  <span className="landing-eyebrow-rule" />
                  {stage.eyebrow}
                </motion.div>
              )}

              <motion.h1 variants={childVariants} className="landing-title">
                {stage.titleWhite}
                <br />
                <span className="landing-title-accent">{stage.titleLavender}</span>
              </motion.h1>

              <motion.p variants={childVariants} className="landing-sub">
                {stage.sub}
              </motion.p>

              {stage.cta && (
                <motion.div variants={childVariants}>
                  <button className="landing-cta-btn" onClick={onEnterDashboard}>
                    {stage.cta} <ChevronRight size={16} />
                  </button>
                </motion.div>
              )}
            </motion.div>
          </AnimatePresence>
        </div>

        {/* Scale indicator (bottom-right, Northstar touch) */}
        <AnimatePresence mode="wait">
          <motion.div
            key={`scale-${currentStage}`}
            className="landing-scale"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.4 }}
          >
            <span className="landing-scale-tick" />
            {stage.scale}
          </motion.div>
        </AnimatePresence>

        {/* Stage navigation dots */}
        <div className="landing-dots" role="navigation" aria-label="Stage navigation">
          {STAGES.map((_, i) => (
            <button
              key={i}
              className={`landing-dot ${i === currentStage ? "landing-dot--active" : ""}`}
              onClick={() => scrollToStage(i)}
              aria-label={`Go to stage ${i + 1}`}
            />
          ))}
        </div>

        {/* Reduced-motion: prev/next controls */}
        {prefersReducedMotion && (
          <div className="landing-stage-nav">
            <button
              className="landing-stage-arrow"
              onClick={() => scrollToStage(Math.max(0, currentStage - 1))}
              disabled={currentStage === 0}
              aria-label="Previous stage"
            >
              <ChevronLeft size={18} />
            </button>
            <span className="landing-stage-index">{currentStage + 1} / {STAGES.length}</span>
            <button
              className="landing-stage-arrow"
              onClick={() => scrollToStage(Math.min(STAGES.length - 1, currentStage + 1))}
              disabled={currentStage === STAGES.length - 1}
              aria-label="Next stage"
            >
              <ChevronRight size={18} />
            </button>
          </div>
        )}

        {/* Scroll cue — stage 0 only */}
        {currentStage === 0 && (
          <motion.div
            className="landing-scroll-cue"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ delay: 1.2, duration: 0.6 }}
          >
            <ChevronRight size={11} className="landing-scroll-chevron" />
            SCROLL TO FALL INWARD
          </motion.div>
        )}
      </div>

      {/* ── Invisible scroll spacer: provides 500 vh scroll travel */}
      <div className="landing-scroll-spacer" aria-hidden="true" />
    </>
  );
}
