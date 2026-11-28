import { useEffect, useRef } from "react";

interface Dot { a: number; hx: number; hy: number; x: number; y: number; vx: number; vy: number; r: number; o: number }

const BOX = 132;       // canvas side, px; the ring sits in the middle
const REACH = 64;      // how close the cursor must come before dots respond

/**
 * The search icon with a small ring of dots around it. The ring is still until
 * the cursor comes near: dots part and swirl around the pointer, then spring
 * back. The animation loop stops once they have settled, so nothing moves on
 * its own.
 */
export default function AnimatedSearchIcon({ size = 22 }: { size?: number }) {
  const wrap = useRef<HTMLSpanElement>(null);
  const cv = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = cv.current;
    const host = wrap.current;
    const ctx = canvas?.getContext("2d");
    if (!canvas || !host || !ctx) return;
    const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const d = Math.min(window.devicePixelRatio || 1, 2);
    canvas.width = BOX * d;
    canvas.height = BOX * d;
    ctx.setTransform(d, 0, 0, d, 0, 0);

    const R = size * 0.98 + 7;
    const N = 30;
    const dots: Dot[] = Array.from({ length: N }, (_, i) => {
      const a = (i / N) * Math.PI * 2;
      const j = (i % 3) * 1.2;
      const hx = BOX / 2 + Math.cos(a) * (R + j);
      const hy = BOX / 2 + Math.sin(a) * (R + j);
      return { a, hx, hy, x: hx, y: hy, vx: 0, vy: 0, r: 0.8 + (i % 4) * 0.22, o: 0.45 + (i % 5) * 0.11 };
    });

    const mouse = { x: -9999, y: -9999 };
    let raf = 0;
    let running = false;

    const draw = (): boolean => {
      ctx.clearRect(0, 0, BOX, BOX);
      let busy = false;
      for (const p of dots) {
        let ax = (p.hx - p.x) * 0.06;
        let ay = (p.hy - p.y) * 0.06;
        const dx = p.x - mouse.x;
        const dy = p.y - mouse.y;
        const dist = Math.hypot(dx, dy) || 1;
        if (dist < REACH) {
          const f = 1 - dist / REACH;
          ax += (dx / dist) * f * f * 1.1 - (dy / dist) * f * 0.45;
          ay += (dy / dist) * f * f * 1.1 + (dx / dist) * f * 0.45;
        }
        p.vx = (p.vx + ax) * 0.82;
        p.vy = (p.vy + ay) * 0.82;
        p.x += p.vx;
        p.y += p.vy;
        if (Math.abs(p.vx) + Math.abs(p.vy) + Math.abs(p.hx - p.x) + Math.abs(p.hy - p.y) > 0.05) busy = true;
        ctx.fillStyle = `rgba(230,230,230,${p.o.toFixed(2)})`;
        ctx.beginPath();
        ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2);
        ctx.fill();
      }
      return busy;
    };
    const loop = () => {
      if (draw()) raf = requestAnimationFrame(loop);
      else running = false;
    };
    const wake = () => {
      if (still || running) return;
      running = true;
      raf = requestAnimationFrame(loop);
    };
    const onMove = (e: MouseEvent) => {
      const r = host.getBoundingClientRect();
      const cx = r.left + r.width / 2;
      const cy = r.top + r.height / 2;
      const lx = e.clientX - cx + BOX / 2;
      const ly = e.clientY - cy + BOX / 2;
      const near = Math.hypot(lx - BOX / 2, ly - BOX / 2) < BOX / 2 + REACH;
      if (near) {
        mouse.x = lx; mouse.y = ly;
        wake();
      } else if (mouse.x > -999) {
        mouse.x = -9999; mouse.y = -9999;
        wake();
      }
    };
    draw();
    window.addEventListener("mousemove", onMove);
    return () => {
      cancelAnimationFrame(raf);
      window.removeEventListener("mousemove", onMove);
    };
  }, [size]);

  return (
    <span ref={wrap} className="icon-cluster" style={{ width: size, height: size }}>
      <canvas ref={cv} className="icon-cluster-dots" style={{ width: BOX, height: BOX }} aria-hidden="true" />
      <svg
        className="search-icon" width={size} height={size} viewBox="0 0 24 24" fill="none"
        stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" aria-hidden="true"
      >
        <circle cx="10.5" cy="10.5" r="6.5" />
        <path d="M15.5 15.5 21 21" />
      </svg>
    </span>
  );
}
