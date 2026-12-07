// The hero backdrop: one dot per speaker turn in the corpus, in three loose
// clusters drawn toward the middle. Drawn locally on a canvas (no images
// to load), so Glisse can read its pixels and bend them under the glass.
import { useEffect, useRef } from "react";

// Deterministic, so the page looks the same on every load.
function mulberry32(seed: number) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

const CLUSTERS = [
  // Right half and bottom edge: the part the hero card leaves open.
  { x: 0.7, y: 0.3, color: "--base" },
  { x: 0.9, y: 0.58, color: "--pos" },
  { x: 0.66, y: 0.86, color: "--ink-muted" },
];

export function Field({ count }: { count: number }) {
  const ref = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = ref.current;
    if (!canvas) return;
    const draw = () => {
      const dpr = window.devicePixelRatio || 1;
      const { width, height } = canvas.getBoundingClientRect();
      canvas.width = Math.round(width * dpr);
      canvas.height = Math.round(height * dpr);
      const ctx = canvas.getContext("2d");
      if (!ctx) return;
      ctx.scale(dpr, dpr);
      const css = getComputedStyle(document.documentElement);
      const tone = (name: string) => css.getPropertyValue(name).trim();
      ctx.fillStyle = tone("--surface");
      ctx.fillRect(0, 0, width, height);
      const rand = mulberry32(42);
      // Soft colour pools under the dots.
      for (const c of CLUSTERS) {
        const g = ctx.createRadialGradient(
          c.x * width, c.y * height, 0,
          c.x * width, c.y * height, Math.max(width, height) * 0.45,
        );
        g.addColorStop(0, `${tone(c.color)}55`);
        g.addColorStop(1, `${tone(c.color)}00`);
        ctx.fillStyle = g;
        ctx.fillRect(0, 0, width, height);
      }
      for (let i = 0; i < count; i += 1) {
        const c = CLUSTERS[i % CLUSTERS.length];
        // Gaussian-ish spread, pulled a little toward the centre.
        const spread = 0.16;
        const dx = (rand() + rand() + rand() - 1.5) * spread;
        const dy = (rand() + rand() + rand() - 1.5) * spread;
        const x = (c.x + (0.8 - c.x) * 0.25 + dx) * width;
        const y = (c.y + (0.55 - c.y) * 0.25 + dy) * height;
        ctx.beginPath();
        ctx.arc(x, y, 2 + rand() * 3.5, 0, Math.PI * 2);
        ctx.fillStyle = tone(c.color);
        ctx.globalAlpha = 0.35 + rand() * 0.5;
        ctx.fill();
      }
      ctx.globalAlpha = 1;
    };
    draw();
    const observer = new ResizeObserver(draw);
    observer.observe(canvas);
    return () => observer.disconnect();
  }, [count]);

  return <canvas ref={ref} className="field" data-glisse-backdrop="" aria-hidden="true" />;
}
