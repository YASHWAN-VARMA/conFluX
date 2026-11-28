import { useRef, useEffect } from "react";

/* StarfieldOCluster: full-screen canvas at z-0 (pointer-events-none; cursor tracked on window).
   Closed state: glowing "O" ring of ~220 stars + ambient micro-stars, with cursor repel/swirl physics.
   isExpanded false->true: Star Blast (radial burst, streaks, shockwave) then the ring stars fade out
   while flying toward the screen edges and stop rendering; ambient micro-stars stay as the backdrop.
   true->false: the ring reforms. Props: isExpanded, dim.
   CLEAR_NEARBY_AMBIENT / CLEAR_ALL_AMBIENT (both false) optionally clear ambient stars on blast. */
export default function StarfieldOCluster({isExpanded=false,dim=false}){
  const ref=useRef(null),exp=useRef(isExpanded),dm=useRef(dim),redraw=useRef(null);
  useEffect(()=>{exp.current=isExpanded;if(redraw.current)redraw.current()},[isExpanded]);
  useEffect(()=>{dm.current=dim},[dim]);
  useEffect(()=>{
    const cv=ref.current,cx=cv.getContext("2d");
    const still=window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const CLEAR_ALL_AMBIENT=false,CLEAR_NEARBY_AMBIENT=false,INFL=150,WAVE=750,FADE=650;
    let w=0,h=0,raf=0,last=0,anchor=null,first=true,prevExp=exp.current,blast=null,bt=-1e9,ringAlive=220;
    const mouse={x:-9999,y:-9999,tx:-9999,ty:-9999};
    const geo={cx:0,cy:0,rx:0,ry:0};
    const star=o=>Object.assign({al:1,ht:-1,a0:1,bd:0,hit:true,vx:0,vy:0},o);
    const ambient=Array.from({length:130},()=>star({x:Math.random(),y:Math.random(),r:Math.random()*1.2+.2,s:Math.random()*.00004+.00001,p:Math.random()*6.28,t:Math.random()*.002+.0008,ox:0,oy:0,clr:false}));
    const N=220;
    const ring=Array.from({length:N},(_,i)=>star({a:(i/N)*6.2832+(Math.random()-.5)*.05,ro:(Math.random()+Math.random()-1)*22,r:Math.random()*1.2+.5,cyan:Math.random()<.35,tw:Math.random()*.003+.001,ph:Math.random()*6.28,x:0,y:0,snap:false}));
    // radial impulse away from the blast origin, plus a small tangential part so stars curl
    const kick=(s,px,py,imp,tang)=>{const dx=px-blast.ox,dy=py-blast.oy,d=Math.hypot(dx,dy)||1,ux=dx/d,uy=dy/d;s.vx+=ux*imp-uy*imp*tang;s.vy+=uy*imp+ux*imp*tang};
    const streak=(x,y,vx,vy,r,rgb,o)=>{
      cx.lineCap="round";
      cx.strokeStyle="rgba("+rgb+","+o*.25+")";cx.lineWidth=r*3.5;
      cx.beginPath();cx.moveTo(x-vx*3,y-vy*3);cx.lineTo(x,y);cx.stroke();
      cx.strokeStyle="rgba("+rgb+","+o+")";cx.lineWidth=r*1.2;
      cx.beginPath();cx.moveTo(x-vx*3,y-vy*3);cx.lineTo(x,y);cx.stroke();
    };
    const frame=t=>{
      const dt=Math.min(t-last||16.7,40);last=t;const k=dt/16.67;
      // fade a star out after it is hit by the blast, or back in after a reset
      const fade=s=>{if(s.ht>=0)s.al=s.a0*Math.pow(Math.max(0,1-(t-s.ht)/FADE),1.5);else if(s.al<1)s.al=Math.min(1,s.al+dt/900)};
      if(!anchor||!anchor.isConnected)anchor=document.querySelector("[data-ring-anchor]");
      const R0=Math.max(90,Math.min(220,Math.min(w,h)*.24));
      let tcx=w/2,tcy=h/2;
      if(anchor){const r=anchor.getBoundingClientRect();tcx=r.left+r.width/2;tcy=r.top+r.height/2}
      const e=exp.current;
      if(first){geo.cx=tcx;geo.cy=tcy;geo.rx=geo.ry=R0;if(e)for(const s of ring)s.al=0}
      const ease=1-Math.pow(.92,k);
      geo.cx+=(tcx-geo.cx)*ease;geo.cy+=(tcy-geo.cy)*ease;geo.rx+=(R0-geo.rx)*ease;geo.ry+=(R0-geo.ry)*ease;
      if(mouse.tx<-999||mouse.x<-999){mouse.x=mouse.tx;mouse.y=mouse.ty}
      else{const m=1-Math.pow(.8,k);mouse.x+=(mouse.tx-mouse.x)*m;mouse.y+=(mouse.ty-mouse.y)*m}
      if(!still&&!first){
        if(e&&!prevExp){ // search bar opened: Star Blast from the button's center
          blast={t0:t,ox:tcx,oy:tcy,maxR:Math.hypot(w,h)*.55};bt=t;ringAlive=N;
          const clearR=CLEAR_ALL_AMBIENT?1e9:CLEAR_NEARBY_AMBIENT?R0*2.6:0;
          for(const s of ring){s.bd=Math.hypot(s.x-tcx,s.y-tcy);s.hit=false;s.ht=-1;s.al=Math.max(0,s.al)}
          for(const a of ambient){a.bd=Math.hypot(a.x*w+a.ox-tcx,a.y*h+a.oy-tcy);a.hit=false;a.clr=a.bd<clearR;a.ht=-1;a.al=Math.max(0,a.al)}
        }else if(!e&&prevExp){ // closed / reset: the O reforms from a wider spread
          blast=null;bt=-1e9;ringAlive=N;geo.rx=geo.ry=R0*1.6;
          for(const s of ring){s.ht=-1;s.al=-Math.random()*.35;s.vx=s.vy=0;s.snap=true}
          for(const a of ambient)if(a.clr){a.clr=false;a.ht=-1;a.al=-Math.random()*.35;a.ox=a.oy=a.vx=a.vy=0}
        }
      }
      prevExp=e;
      let p=1,wr=0;
      if(blast){p=Math.min(1,(t-blast.t0)/WAVE);wr=blast.maxR*(1-Math.pow(1-p,3))}
      cx.fillStyle="#050816";cx.fillRect(0,0,w,h);
      const dampA=Math.pow(.93,k);
      for(const a of ambient){
        if(!still){a.y-=a.s*16*k;a.x+=a.s*5*k;if(a.y<0)a.y=1;if(a.x>1)a.x=0}
        const px=a.x*w+a.ox,py=a.y*h+a.oy;
        if(blast&&!a.hit&&wr>=a.bd){a.hit=true;if(a.clr){a.ht=t;a.a0=Math.max(0,a.al)}kick(a,px,py,4+26*Math.max(0,1-a.bd/blast.maxR),.25)}
        a.vx=(a.vx-a.ox*.006*k)*dampA;a.vy=(a.vy-a.oy*.006*k)*dampA;a.ox+=a.vx*k;a.oy+=a.vy*k;
        if(!still)fade(a);
        const al=Math.max(0,Math.min(1,a.al));if(al<.003)continue;
        const sp=Math.hypot(a.vx,a.vy),o=(.3+.6*Math.abs(Math.sin(a.p+t*a.t)))*al;
        if(sp>2.5)streak(px,py,a.vx,a.vy,a.r,"200,230,255",Math.min(.8,sp/14)*al);
        cx.fillStyle="rgba(255,255,255,"+o+")";cx.beginPath();cx.arc(px,py,a.r*(.35+.65*al),0,6.2832);cx.fill();
      }
      if(!(e&&!blast&&ringAlive===0&&!still)){ // once the blast has cleared the ring, stop updating/rendering it
        const rot=still?0:t*.00003,damp=Math.pow(.88,k),dimK=dm.current?.45:1;
        const sprK=.014*(.2+.8*Math.min(1,(t-bt)/1000));
        let alive=0;
        for(const s of ring){
          const co=Math.cos(s.a+rot),si=Math.sin(s.a+rot);
          const tx=geo.cx+co*(geo.rx+s.ro),ty=geo.cy+si*(geo.ry+s.ro);
          if(first||s.snap){s.x=tx;s.y=ty;s.snap=false}
          let ax=(tx-s.x)*sprK,ay=(ty-s.y)*sprK;
          if(!still){
            if(blast&&!s.hit&&wr>=s.bd){s.hit=true;s.ht=t;s.a0=Math.max(0,s.al);kick(s,s.x,s.y,28+34*Math.max(0,1-s.bd/blast.maxR),.3)}
            if(!e){const dx=s.x-mouse.x,dy=s.y-mouse.y,d=Math.hypot(dx,dy)||1;
              if(d<INFL){const f=(1-d/INFL),f2=f*f,ux=dx/d,uy=dy/d;ax+=ux*f2*.7-uy*f*.5;ay+=uy*f2*.7+ux*f*.5}}
            s.vx=(s.vx+ax*k)*damp;s.vy=(s.vy+ay*k)*damp;s.x+=s.vx*k;s.y+=s.vy*k;
            fade(s);
          }else{s.x=tx;s.y=ty;s.al=e?0:1}
          const al=Math.max(0,Math.min(1,s.al));if(al<.003)continue;
          alive++;
          const spd=Math.hypot(s.vx,s.vy),sp=Math.min(1,spd/6);
          const o=Math.min(1,.4+.6*Math.abs(Math.sin(s.ph+t*s.tw))+sp*.4)*dimK*al,rr=s.r*(.35+.65*al);
          if(spd>2.5)streak(s.x,s.y,s.vx,s.vy,s.r,s.cyan?"140,225,255":"255,255,255",Math.min(.9,spd/12)*dimK*al);
          if(s.cyan){cx.fillStyle="rgba(125,211,252,"+o*.14+")";cx.beginPath();cx.arc(s.x,s.y,rr*3.2,0,6.2832);cx.fill();cx.fillStyle="rgba(160,228,255,"+o+")"}
          else cx.fillStyle="rgba(255,255,255,"+o+")";
          cx.beginPath();cx.arc(s.x,s.y,rr,0,6.2832);cx.fill();
        }
        ringAlive=alive;
      }
      if(blast){
        const q=1-p;
        cx.globalCompositeOperation="lighter";
        if(p<.35){const fr=120+300*p,g=cx.createRadialGradient(blast.ox,blast.oy,0,blast.ox,blast.oy,fr);
          g.addColorStop(0,"rgba(190,235,255,"+.45*(1-p/.35)+")");g.addColorStop(1,"rgba(125,211,252,0)");
          cx.fillStyle=g;cx.beginPath();cx.arc(blast.ox,blast.oy,fr,0,6.2832);cx.fill()}
        cx.lineWidth=3+12*q;cx.strokeStyle="rgba(125,211,252,"+.16*Math.pow(q,1.2)+")";
        cx.beginPath();cx.arc(blast.ox,blast.oy,wr,0,6.2832);cx.stroke();
        cx.lineWidth=1.5;cx.strokeStyle="rgba(225,245,255,"+.6*Math.pow(q,1.4)+")";
        cx.beginPath();cx.arc(blast.ox,blast.oy,wr,0,6.2832);cx.stroke();
        cx.globalCompositeOperation="source-over";
        if(p>=1)blast=null;
      }
      first=false;
    };
    const size=()=>{const d=Math.min(window.devicePixelRatio||1,2);w=window.innerWidth;h=window.innerHeight;cv.width=w*d;cv.height=h*d;cx.setTransform(d,0,0,d,0,0);if(still){first=true;frame(16)}};
    redraw.current=()=>{if(still){first=true;frame(16)}};
    const loop=t=>{frame(t);raf=requestAnimationFrame(loop)};
    const onMove=ev=>{mouse.tx=ev.clientX;mouse.ty=ev.clientY};
    const onTouch=ev=>{const q=ev.touches[0];if(q){mouse.tx=q.clientX;mouse.ty=q.clientY}};
    const onLeave=()=>{mouse.tx=-9999;mouse.ty=-9999};
    size();
    window.addEventListener("resize",size);
    window.addEventListener("mousemove",onMove);
    window.addEventListener("touchmove",onTouch,{passive:true});
    window.addEventListener("touchend",onLeave);
    document.addEventListener("mouseleave",onLeave);
    if(!still)raf=requestAnimationFrame(loop);
    return()=>{
      cancelAnimationFrame(raf);redraw.current=null;
      window.removeEventListener("resize",size);
      window.removeEventListener("mousemove",onMove);
      window.removeEventListener("touchmove",onTouch);
      window.removeEventListener("touchend",onLeave);
      document.removeEventListener("mouseleave",onLeave);
    };
  },[]);
  return <canvas ref={ref} className="fixed inset-0 w-full h-full z-0 pointer-events-none" aria-hidden="true"/>;
}
