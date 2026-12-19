type Joint = [number, number, number];
type Segment = [Joint, Joint, number, number, number];

function sample(seed: number) {
  const x = Math.sin(seed * 71.6 + 2.3) * 13871;
  return x - Math.floor(x);
}

// Stable surface samples keep the symbols attached to the moving limbs.
const particles = Array.from({length: 1700}, (_, i) => ({
  f: sample(i), radial: Math.cos(i*2.4), depth: Math.sin(i*2.4),
  delay: sample(i+900)*0.35, opacity: 0.42+0.58*sample(i+172),
  x: (sample(i+4)-0.5)*850, y: (sample(i+5)-0.5)*580,
}));

function football(ctx: CanvasRenderingContext2D, spin: number) {
  const shade = ctx.createRadialGradient(-10,-14,0,0,0,31);
  shade.addColorStop(0,'white');
  shade.addColorStop(0.75,'#cde9e1');
  shade.addColorStop(1,'#568188');
  ctx.fillStyle = shade;
  ctx.beginPath();
  ctx.arc(0,0,31,0,Math.PI*2);
  ctx.fill();
  ctx.clip();
  ctx.rotate(spin);
  ctx.fillStyle = ctx.strokeStyle = '#07171b';
  for (let j=-1; j<5; j++) {
    const a = j*Math.PI*0.4;
    const r = j<0 ? 0 : 28;
    ctx.beginPath();
    for (let k=0; k<5; k++) {
      const b = k*Math.PI*0.4 + (j<0 ? 0 : Math.PI);
      ctx.lineTo(r*Math.cos(a)+10*Math.cos(b),r*Math.sin(a)+10*Math.sin(b));
    }
    ctx.fill();
    ctx.beginPath();
    ctx.moveTo(0,0);
    ctx.lineTo(r*Math.cos(a),r*Math.sin(a));
    ctx.stroke();
  }
}

export function equationKick(ctx: CanvasRenderingContext2D, t: number, width: number, height: number) {
  if (t <= 1.05 || t >= 3.33) return;
  const ramp = (start: number, duration: number) => {
    const u = Math.min(1,Math.max(0,(t-start)/duration));
    return u*u*(3-2*u);
  };
  const form = ramp(1.05,0.93);
  const kick = ramp(2.1,0.8);
  const flight = ramp(2.76,0.57);
  const opacity = ramp(1.05,0.33)*(1-ramp(3.12,0.21));
  const turn = 0.65*(1-form)-0.25*kick;
  const hip: Joint = [-56,6,0], neck: Joint = [-43-42*kick,-115,0];
  const angle = -1.35+2.59*kick;
  const knee: Joint = [-56+82*Math.sin(angle*0.72),6+82*Math.cos(angle*0.72),20];
  const foot: Joint = [knee[0]+79*Math.sin(angle),knee[1]+79*Math.cos(angle),20];
  const segments: Segment[] = [
    [hip,neck,24,36,310],[neck,[neck[0]+5,-151,0],11,12,50],
    [[neck[0]+8,-181,0],[neck[0]+10,-135,0],22,17,150],
    [hip,[-32,84,-17],22,14,120],[[-32,84,-17],[-51,162,-17],14,8,100],
    [[-51,162,-17],[-18,165,-17],10,7,40],
    [hip,knee,22,14,120],[knee,foot,15,8,110],[foot,[foot[0]+27,foot[1]+5,20],10,6,45],
    [neck,[-120-18*kick,-74,24],15,10,80],[[-120-18*kick,-74,24],[-174,-99+54*kick,25],10,6,70],
    [neck,[13,-75-40*kick,-20],14,10,80],[[13,-75-40*kick,-20],[59,-113-21*kick,-20],10,6,65],
  ];
  ctx.save();
  ctx.translate(width/2,height/2);
  const scale = Math.min(width/455,height/525,1.55);
  ctx.scale(scale,scale);
  const shadow = ctx.createRadialGradient(0,0,80,0,0,295);
  shadow.addColorStop(0,'#010a10ef');
  shadow.addColorStop(1,'#010a1000');
  ctx.globalAlpha = opacity;
  ctx.fillStyle = shadow;
  ctx.fillRect(-300,-300,600,600);
  ctx.textAlign = 'center';
  ctx.font = 'bold 10px monospace';
  let id = 0;
  for (const [p,q,r,s,count] of segments) {
    const d = Math.atan2(q[1]-p[1],q[0]-p[0]);
    for (let j=0;j<count;j++) {
      const particle = particles[id++];
      const {f, radial, depth, delay} = particle;
      const radius = (r+(s-r)*f)*(p[1]===-181 ? Math.sqrt(4*f*(1-f)) : 1);
      const z = p[2]+(q[2]-p[2])*f+radius*depth;
      const x = (p[0]+(q[0]-p[0])*f-radius*Math.sin(d)*radial)*Math.cos(turn)+z*Math.sin(turn);
      const y = p[1]+(q[1]-p[1])*f+radius*Math.cos(d)*radial;
      const h = Math.min(1,Math.max(0,(form-delay)/0.65));
      ctx.globalAlpha = opacity*particle.opacity*(1-flight)*(0.4+0.6*h);
      ctx.fillStyle = z<0 ? '#72f8ff' : id%3 ? '#ceff32' : 'white';
      ctx.fillText('πΣ01+×∆√∫'[id%9],x*h+particle.x*(1-h),y*h+particle.y*(1-h));
    }
  }
  ctx.globalAlpha = opacity*form*(1-flight);
  ctx.fillStyle = '#d6ffef';
  ctx.font = '13px monospace';
  ctx.fillText('v = Δx / Δt',100,-114);
  ctx.fillText('E = ½mv²',144,-86);
  ctx.globalAlpha = form;
  ctx.translate(111*(1-flight),(125-26*kick)*(1-flight)**2);
  const size = 1/(1-0.78*flight);
  ctx.scale(size,size);
  football(ctx,flight*5);
  ctx.restore();
}

// Keep the burst in screen coordinates so the logo stays upright during the dive.
export function brandReveal(ctx: CanvasRenderingContext2D, t: number, width: number, height: number) {
  const age = t - 3.33;
  if (age < 0 || age >= 1.92) return;
  const progress = (start: number, duration: number) =>
    Math.min(1, Math.max(0, (age-start)/duration));
  const fade = 1-progress(1.54,0.38);
  ctx.save();
  ctx.globalAlpha = 0.91*progress(0,0.22)*fade;
  ctx.fillStyle = '#030609';
  ctx.fillRect(0,0,width,height);
  ctx.translate(width/2,height/2);
  ctx.textAlign = 'center';

  const burst = progress(0,0.95);
  if (burst < 1) {
    ctx.save();
    const scale = Math.min(width/455,height/525,1.55);
    ctx.scale(scale,scale);
    const travel = 1-(1-burst)**3;
    ctx.font = 'bold 15px monospace';
    for (let i=0;i<480;i++) {
      const a = i*2.4;
      const r = Math.sqrt(sample(i))*140 + travel*(160+sample(i+23)*440);
      const x = Math.cos(a)*r, y = Math.sin(a)*r+burst*burst*60;
      ctx.globalAlpha = (1-burst)*particles[i].opacity;
      ctx.fillStyle = i%4===0 ? '#ceff32' : i%3===0 ? '#72f8ff' : '#f1fff9';
      if (i%3===0) ctx.fillText('πΣ01+×∆√∫'[Math.floor(i/3)%9],x,y);
      else ctx.fillRect(x,y,3+sample(i)*5,3);
    }
    ctx.restore();
  }

  const pop = progress(0.22,0.46);
  const zoom = 1 + 2.7*(pop-1)**3 + 1.7*(pop-1)**2;
  ctx.globalAlpha = fade*progress(0.22,0.12);
  ctx.font = 'bold 100px "Space Grotesk", Arial, sans-serif';
  const left = ctx.measureText('MATHS').width;
  const total = left + ctx.measureText('PROACH').width;
  const fit = Math.min(width*0.8/total,height/340,1.15);
  ctx.save();
  const crestHeight = Math.min(width*0.34,height*0.32,235);
  const baseline = crestHeight*0.48;
  ctx.scale(zoom,zoom);
  ctx.save();
  ctx.translate(0,baseline-crestHeight/2-Math.max(30,100*fit));
  drawCrest(ctx,crestHeight);
  ctx.restore();
  ctx.translate(0,baseline);
  ctx.scale(fit,fit);
  ctx.textAlign = 'left';
  ctx.fillStyle = '#f4f6f8';
  ctx.fillText('MATHS',-total/2,12);
  ctx.fillStyle = '#c6ff00';
  ctx.fillText('PROACH',left-total/2,12);
  ctx.restore();

  const caption = progress(0.45,0.3);
  ctx.globalAlpha = fade*caption;
  ctx.fillStyle = '#effff8';
  ctx.font = '500 '+Math.max(14,26*fit)+'px "Space Grotesk", Arial, sans-serif';
  ctx.fillText('When Mathematics Meets Sport.',0,baseline+Math.max(30,72*fit)+12*(1-caption),width*0.88);
  ctx.restore();
}

// Vector trace of the supplied crown, lion and growth chart in sketch coordinates.
function drawCrest(ctx: CanvasRenderingContext2D, height: number) {
  ctx.save();
  ctx.scale(height/900,height/900);
  ctx.translate(-625,-475);
  const white = '#f4f6f8', lime = '#c6ff00';
  const fill = (path: string, color = white) => {
    ctx.fillStyle = color;
    ctx.fill(new Path2D(path),'evenodd');
  };
  ctx.strokeStyle = white;
  ctx.lineWidth = 18;
  ctx.beginPath();
  ctx.arc(625,523,393,-1.23,4.29);
  ctx.stroke();
  fill('M509 248 Q598 176 734 201 Q649 165 509 248 M519 222 C427 135 577 63 625 126 C565 89 474 157 534 212 Q612 166 714 182 C782 89 710 80 645 125 C717 42 812 105 725 198 Q608 180 519 232Z M569 199 Q519 147 587 115 Q544 156 569 199 M693 171 Q736 122 690 101 Q716 130 693 171 M633 154 L603 75 L639 27 L667 72 Z M634 104 L620 75 L638 51 L651 73 Z',lime);
  fill('M327 903 Q348 732 475 657 L506 598 L450 633 L450 607 L408 642 L420 596 Q394 570 397 537 L388 522 L402 490 Q390 469 421 458 L423 443 Q370 424 433 381 Q400 355 350 414 Q376 352 426 363 Q406 331 421 296 L436 341 Q433 302 464 269 L454 316 L500 256 L477 320 Q557 210 694 222 L650 243 Q734 232 806 294 Q700 240 593 286 L643 248 Q537 277 444 390 L410 419 L454 420 Q492 389 547 381 L518 404 L541 397 Q507 438 473 435 L459 424 L433 461 L409 478 L414 490 L401 516 Q431 488 488 529 Q407 499 406 545 L432 602 L445 578 Q557 541 494 477 L518 489 Q674 391 529 358 L612 328 L584 359 Q640 348 702 382 Q650 371 621 393 Q662 442 548 498 L579 533 L548 517 Q564 548 484 674 Q363 752 327 903Z M475 421 Q496 403 512 405 Q496 428 475 421Z');
  fill('M430 476 Q442 448 458 461Z M446 813 Q456 643 630 538 L596 587 L699 523 L625 486 Q719 472 778 554 Q794 441 704 409 Q774 402 844 472 Q818 351 688 318 Q819 317 899 403 Q836 357 783 354 Q853 404 864 515 L809 469 Q795 542 820 656 Q726 485 531 684 Q596 582 748 554 L705 516 L561 623 Q471 697 446 813Z M467 890 Q553 620 739 598 Q640 625 575 731 L673 676 Q532 781 467 890Z');
  fill('M695 843 L700 785 L743 763 L738 820Z M767 813 L772 739 L816 717 L811 791Z M840 784 L844 694 L888 670 L883 758Z M911 746 L916 635 L957 610 L953 720Z M634 788 Q886 639 945 525 L910 540 L983 484 L971 568 L960 536 Q886 663 634 788Z',lime);
  ctx.restore();
}
