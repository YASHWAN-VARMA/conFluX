import { useEffect, useRef } from "react";

interface Dot { a: number; hx: number; hy: number; x: number; y: number; vx: number; vy: number; r: number; o: number }


/**
 * The search icon with a small ring of dots around it. The ring is still until
 * the cursor comes near: dots part and swirl around the pointer, then spring
 * back. The animation loop stops once they have settled, so nothing moves on
 * its own.
 */
export default function AnimatedSearchIcon({
  size = 22, dots: showDots = true, collapsed = false,
}: { size?: number; dots?: boolean; collapsed?: boolean }) {
  const R = size * 0.98 + 7;
  const big = size > 32;
  const REACH = big ? 120 : 64;   // how close the cursor must come before dots respond
  // the big home icon gets several rings that spread across the screen
  const RINGS: [number, number][] = [];
  if (big) {
    // tightly packed: a ring every 20px, a dot every ~10px, out past the screen edge
    for (let r = R; r <= 720; r += 20) RINGS.push([r, Math.round((2 * Math.PI * r) / 10)]);
  } else RINGS.push([R, 30]);
  const RMAX = RINGS[RINGS.length - 1][0] + 6;
  const BOX = Math.ceil((RMAX + REACH) * 2);   // canvas side, px; the ring sits in the middle
  const collapsedRef = useRef(collapsed);
  const wakeRef = useRef<() => void>(() => {});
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

    const dots: Dot[] = RINGS.flatMap(([rad, n], ri) =>
      Array.from({ length: n }, (_, i) => {
        const a = (i / n) * Math.PI * 2 + ri * 0.37;
        const j = ((i * 7 + ri * 3) % 5) * 1.6;
        const hx = BOX / 2 + Math.cos(a) * (rad + j);
        const hy = BOX / 2 + Math.sin(a) * (rad + j);
        const fade = big ? Math.max(0.35, 1 - ri * 0.02) : 1;
        return {
          a, hx, hy, x: hx, y: hy, vx: 0, vy: 0,
          r: big ? 0.7 + (i % 4) * 0.2 : 0.8 + (i % 4) * 0.22,
          o: (0.45 + (i % 5) * 0.11) * fade,
        };
      }),
    );

    const mouse = { x: -9999, y: -9999 };
    let fade = 1;
    let raf = 0;
    let running = false;

    const draw = (): boolean => {
      ctx.clearRect(0, 0, BOX, BOX);
      let busy = false;
      const gone = collapsedRef.current;
      if (gone) fade = still ? 0 : Math.max(0, fade - 0.035);
      else fade = 1;
      if (gone && fade > 0) busy = true;
      for (const p of dots) {
        const tx = gone ? BOX / 2 : p.hx;
        const ty = gone ? BOX / 2 : p.hy;
        let ax = (tx - p.x) * (gone ? 0.14 : 0.06);
        let ay = (ty - p.y) * (gone ? 0.14 : 0.06);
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
        if (Math.abs(p.vx) + Math.abs(p.vy) + Math.abs(tx - p.x) + Math.abs(ty - p.y) > 0.05) busy = true;
        ctx.fillStyle = `rgba(245,245,245,${(p.o * fade).toFixed(2)})`;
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
    wakeRef.current = wake;
    draw();
    window.addEventListener("mousemove", onMove);
    return () => {
      cancelAnimationFrame(raf);
      window.removeEventListener("mousemove", onMove);
    };
  }, [size, R, BOX]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    collapsedRef.current = collapsed;
    wakeRef.current();
  }, [collapsed]);

  return (
    <span ref={wrap} className="icon-cluster" style={{ width: size, height: size }}>
      <canvas ref={cv} hidden={!showDots} className="icon-cluster-dots" style={{ width: BOX, height: BOX }} aria-hidden="true" />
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
