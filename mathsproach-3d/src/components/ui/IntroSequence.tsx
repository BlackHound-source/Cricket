import { equationKick, brandReveal } from './EquationKick';
import { useEffect, useRef } from 'react';
import { AnimatePresence, motion, useReducedMotion } from 'framer-motion';
import { useAppStore } from '../../store/useAppStore';

const tau = Math.PI * 2;
function ease(value: number) {
  const x = Math.min(1, Math.max(0, value));
  return x*x*(3-2*x);
}

function draw(ctx: CanvasRenderingContext2D, t: number, width: number, height: number) {
  const dive = ease((t-4.85)/0.95);
  const lights = ease(t/1.5);
  const portrait = width < height;
  const fit = portrait ? Math.min(width/465,height/690) : Math.min(width/690,height/465);
  const scale = fit * (0.88 + 0.14*lights) / (1 - 0.97*dive);
  const radius = Math.hypot(width,height)/scale;
  ctx.clearRect(0,0,width,height);
  if (t >= 5.80) return;
  ctx.save();
  ctx.translate(width/2,height/2);
  ctx.rotate((portrait ? Math.PI/2 : 0) + (0.32 - 0.14*t)*(1-dive));
  ctx.scale(scale,scale);
  ctx.fillStyle = '#030609';
  ctx.fillRect(-radius,-radius,2*radius,2*radius);

  // Concentric seating tiers with dark aisles between blocks.
  for (let row=0; row<30; row++) {
    const offset = row*2.9 + Math.floor(row/10)*6;
    ctx.beginPath();
    ctx.roundRect(-178-offset,-120-offset,356+2*offset,240+2*offset,50+offset);
    ctx.lineWidth = row%10 === 9 ? 1 : 1.8;
    ctx.setLineDash(row%10 === 9 ? [] : [1.6,1.4]);
    ctx.lineDashOffset = row%2;
    ctx.strokeStyle = row%10 === 9 ? '#558499' : '#4c7788';
    ctx.globalAlpha = (0.25 + lights*0.62)*(1-row/38);
    ctx.stroke();
  }
  ctx.setLineDash([]);
  ctx.globalAlpha = 1;
  for (const side of [-1,1]) {
    ctx.fillStyle = '#030609';
    for (let i=-3; i<=3; i++) ctx.fillRect(i*39-2,side*170-50,4,100);
    for (let i=-2; i<=2; i++) ctx.fillRect(side*230-50,i*32-2,100,4);
  }

  // Pitch markings in metres, rendered at three drawing units per metre.
  ctx.save();
  ctx.scale(3,3);
  ctx.globalAlpha = 0.22 + lights*0.78;
  for (let i=0; i<14; i++) {
    ctx.fillStyle = i%2 ? '#0a372a' : '#092f27';
    ctx.fillRect(-52.5+7.5*i,-34,7.55,68);
  }
  ctx.lineWidth = 0.38;
  ctx.strokeStyle = '#c4fce4';
  ctx.strokeRect(-52.5,-34,105,68);
  ctx.fillStyle = '#c4fce4';
  ctx.fillRect(-0.19,-34,0.38,68);
  for (const side of [-1,1]) {
    ctx.strokeRect(side*52.5,-20.16,-side*16.5,40.32);
    ctx.strokeRect(side*52.5,-9.16,-side*5.5,18.32);
    ctx.strokeRect(side*52.5,-3.66,side*2,7.32);
    ctx.fillRect(side*41.5-0.28,-0.28,0.56,0.56);
  }
  ctx.beginPath();
  ctx.arc(0,0,9.15,0,tau);
  ctx.stroke();
  ctx.restore();

  // Opposing banks of lights sweep from the corners to halfway.
  ctx.globalCompositeOperation = 'lighter';
  for (let i=0; i<10; i++) {
    const x = [-148,148,-74,74,0][Math.floor(i/2)];
    const y = i%2 ? 126 : -126;
    const age = t - i*0.13;
    if (age <= 0) continue;
    ctx.globalAlpha = ease(age/0.15)*(1-ease((t-3.1)/0.6));
    const glow = ctx.createRadialGradient(x,y,0,x,y,112);
    glow.addColorStop(0,'#ffffff');
    glow.addColorStop(0.06,'#aaffffac');
    glow.addColorStop(0.25,'#68eaff40');
    glow.addColorStop(1,'#00cdff00');
    ctx.fillStyle = glow;
    ctx.fillRect(x-112,y-112,224,224);
    ctx.fillStyle = '#efffff';
    for (let j=-4;j<=4;j++) ctx.fillRect(x+j*3-1,y-2,2,4);
    const beam = ctx.createLinearGradient(x,y,x,0);
    beam.addColorStop(0,'#dcffff55');
    beam.addColorStop(1,'#94ffce00');
    ctx.fillStyle = beam;
    ctx.beginPath();
    ctx.moveTo(x-12,y);
    ctx.lineTo(x+12,y);
    ctx.lineTo(x*0.7+56,0);
    ctx.lineTo(x*0.7-56,0);
    ctx.fill();
  }
  ctx.globalAlpha = 1;
  ctx.globalCompositeOperation = 'source-over';
  ctx.strokeStyle = '#c6ff00';
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.arc(0,0,27.45,-tau/4,tau*(ease((t-0.3)/2.82)-0.25));
  ctx.stroke();
  // Cut an actual window through the canvas onto the live homepage.
  const opening = ease((t-4.88)/0.92);
  if (opening > 0) {
    ctx.globalCompositeOperation = 'destination-out';
    ctx.beginPath();
    ctx.arc(0,0,26*opening + radius*opening**8,0,tau);
    ctx.fillStyle = '#000';
    ctx.fill();
  }
  ctx.restore();
  equationKick(ctx,t,width,height);
  brandReveal(ctx,t,width,height);
}

export function IntroSequence() {
  const introComplete = useAppStore(s => s.introComplete);
  const finish = useAppStore(s => s.setIntroComplete);
  const reduced = useReducedMotion();
  const canvas = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const el = canvas.current;
    if (introComplete || !el) return;
    const ctx = el.getContext('2d');
    const start = performance.now();
    let frame = 0;
    let width = 0, height = 0;
    function paint(now: number) {
      const t = reduced ? 4.55 : Math.max(0, now-start)/1000;
      if (ctx && width && height) draw(ctx,t,width,height);
      if (t < 5.80) frame = requestAnimationFrame(paint);
    }
    const resize = () => {
      const ratio = Math.min(window.devicePixelRatio, 2);
      width = el.clientWidth;
      height = el.clientHeight;
      el.width = Math.round(width*ratio);
      el.height = Math.round(height*ratio);
      ctx?.setTransform(ratio,0,0,ratio,0,0);
      cancelAnimationFrame(frame);
      paint(performance.now());
    };
    resize();
    window.addEventListener('resize',resize);
    const timer = window.setTimeout(() => finish(true), reduced ? 1200 : 5850);
    return () => {
      window.removeEventListener('resize',resize);
      cancelAnimationFrame(frame);
      clearTimeout(timer);
    };
  }, [introComplete, finish, reduced]);

  return (
    <AnimatePresence>
      {!introComplete && (
        <motion.div data-lenis-prevent
          exit={{opacity:0}} transition={{duration:0.16}}
          className="fixed inset-0 z-[60] overflow-hidden text-white">
          <canvas ref={canvas} aria-hidden="true" className="absolute inset-0 w-full h-full" />
          <motion.div initial={false}
            animate={reduced ? {opacity:0} : {opacity:[1,1,0]}}
            transition={{duration:3.25,times:[0,0.88,1]}}
            className="absolute inset-x-0 top-[4dvh] text-center font-display font-bold tracking-tight text-xl">
            MATHS<span className="text-[#c6ff00]">PROACH</span>
          </motion.div>
          <button onClick={() => finish(true)}
            className="absolute bottom-[3dvh] right-[5vw] py-3 font-mono-tech text-xs tracking-widest uppercase hover:underline">
            Skip intro ↗ <span className="hidden sm:inline">[Esc]</span>
          </button>
        </motion.div>
      )}
    </AnimatePresence>
  );
}
