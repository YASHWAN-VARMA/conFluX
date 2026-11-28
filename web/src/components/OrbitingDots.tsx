import { useEffect, useRef } from "react";

interface Dot {
  a: number;
  speed: number;
  r: number;
  tilt: number;
  size: number;
  hue: number;
  wobble: number;
  phase: number;
}

const COUNT = 22;

/**
 * Dots drifting independently around the centre — information from many sources,
 * unconnected. When `converge` is true they ease into a flat ellipse hugging the
 * search bar: the moment everything lines up into one answer.
 */
export default function OrbitingDots({
  converge,
  barWidth,
}: {
  converge: boolean;
  barWidth: number;
}) {
  const ref = useRef<HTMLCanvasElement>(null);
  const state = useRef({ converge, barWidth, k: 0 });
  state.current.converge = converge;
  state.current.barWidth = barWidth;

  useEffect(() => {
    const canvas = ref.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    const dots: Dot[] = Array.from({ length: COUNT }, (_, i) => ({
      a: Math.random() * Math.PI * 2,
      speed: (0.12 + Math.random() * 0.34) * (Math.random() > 0.35 ? 1 : -1),
      r: 70 + Math.random() * 190,
      tilt: 0.45 + Math.random() * 0.5,
      size: 1 + Math.random() * 1.6,
      hue: i / COUNT,
      wobble: 4 + Math.random() * 14,
      phase: Math.random() * 6.28,
    }));

    let w = 0;
    let h = 0;
    const resize = () => {
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      w = canvas.clientWidth;
      h = canvas.clientHeight;
      canvas.width = w * dpr;
      canvas.height = h * dpr;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    };
    resize();
    const ro = new ResizeObserver(resize);
    ro.observe(canvas);

    let raf = 0;
    let last = performance.now();
    const draw = (now: number) => {
      const dt = Math.min((now - last) / 1000, 0.05);
      last = now;
      const s = state.current;
      s.k += ((s.converge ? 1 : 0) - s.k) * Math.min(1, dt * 2.2);
      const cx = w / 2;
      const cy = h / 2;
      ctx.clearRect(0, 0, w, h);
      const half = Math.max(80, s.barWidth / 2);

      for (const d of dots) {
        if (!reduce) d.a += d.speed * dt * (1 + s.k * 0.6);
        const t = now / 1000;
        const free = d.r + Math.sin(t * 0.6 + d.phase) * d.wobble;
        const rxFree = free;
        const ryFree = free * d.tilt;
        const rxConv = half * (0.35 + 0.75 * d.hue);
        const ryConv = 16 + 26 * ((d.hue * 7) % 1);
        const rx = rxFree + (rxConv - rxFree) * s.k;
        const ry = ryFree + (ryConv - ryFree) * s.k;
        const x = cx + Math.cos(d.a) * rx;
        const y = cy + Math.sin(d.a) * ry;
        const alpha = 0.3 + 0.5 * Math.abs(Math.sin(t * 0.5 + d.phase)) * (1 - s.k * 0.4);
        ctx.beginPath();
        ctx.fillStyle = `rgba(150,162,255,${alpha.toFixed(3)})`;
        ctx.arc(x, y, d.size, 0, Math.PI * 2);
        ctx.fill();
      }
      if (!reduce) raf = requestAnimationFrame(draw);
    };
    raf = requestAnimationFrame(draw);
    return () => {
      cancelAnimationFrame(raf);
      ro.disconnect();
    };
  }, []);

  return <canvas ref={ref} className="orbit-canvas" aria-hidden="true" />;
}
