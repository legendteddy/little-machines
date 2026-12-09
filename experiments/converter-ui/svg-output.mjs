// Exact generated-only subset; same inert parser in Node, workers and UI.
// No DOM or source SVG execution. Structural/numeric evidence, not fidelity.
const numeric=/^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$/;
const fail=()=>{throw new Error('SVG_STRUCTURE');};
const n=s=>{if(!numeric.test(s??''))fail();const v=Number(s);if(!Number.isFinite(v)||Math.abs(v)>1e12)fail();return v;};
const near=(a,b)=>Math.abs(a-b)<=64*Number.EPSILON*Math.max(1,Math.abs(a),Math.abs(b));
export function checkDrawing(bytes, entityCount, {bounds, units}={}) {
  if (!(bytes instanceof Uint8Array)||!bytes.length||bytes.length>8*1024*1024||
      !Number.isInteger(entityCount)||entityCount<1||entityCount>10000||
      bytes.some(b=>b>127||b===0)) fail();
  const text=new TextDecoder().decode(bytes);
  const root=/^<svg xmlns="http:\/\/www\.w3\.org\/2000\/svg" width="([^"]+)mm" height="([^"]+)mm" viewBox="([^"]+)"><g fill="none" stroke="black" stroke-width="([^"]+)">/.exec(text);
  if(!root||!text.endsWith('</g></svg>'))fail();
  const w=n(root[1]),h=n(root[2]),vb=root[3].split(' ').map(n),stroke=n(root[4]);
  if(vb.length!==4||w<=0||h<=0||vb[2]<=0||vb[3]<=0||stroke<=0)fail();
  const scale=w/vb[2];
  if(![1,25.4].some(s=>near(s,scale))||!near(scale,h/vb[3])||!near(stroke*scale,0.15))fail();
  if(bounds!==undefined){
    if(!Array.isArray(bounds)||bounds.length!==4||!bounds.every(Number.isFinite)||!['mm','in'].includes(units))fail();
    const [x,y,a,b]=bounds,mm=units==='in'?25.4:1,pad=1/mm;
    const expected=[x-pad,-b-pad,a-x+2*pad,b-y+2*pad];
    if(x>a||y>b||!near(scale,mm)||!vb.every((v,i)=>near(v,expected[i])))fail();
  }
  const actual=[Infinity,Infinity,-Infinity,-Infinity];
  let hasArc=false;
  const within=(x,y)=>{
    actual[0]=Math.min(actual[0],x);actual[1]=Math.min(actual[1],y);
    actual[2]=Math.max(actual[2],x);actual[3]=Math.max(actual[3],y);
    if(x<vb[0]&&!near(x,vb[0])||x>vb[0]+vb[2]&&!near(x,vb[0]+vb[2])||
       y<vb[1]&&!near(y,vb[1])||y>vb[1]+vb[3]&&!near(y,vb[1]+vb[3]))fail();
  };
  const shape=/<(?:circle cx="([^"]+)" cy="([^"]+)" r="([^"]+)"|path d="([^"]+)")\/>/gy;
  let pos=root[0].length,count=0;
  const end=text.length-'</g></svg>'.length;
  while(pos<end){
    shape.lastIndex=pos;const m=shape.exec(text);if(!m||++count>entityCount)fail();pos=shape.lastIndex;
    if(m[4]===undefined){
      const x=n(m[1]),y=n(m[2]),r=n(m[3]);if(r<=0)fail();within(x-r,y-r);within(x+r,y+r);continue;
    }
    const t=m[4].split(' ');let j=0;
    const take=()=>n(t[j++]);
    if(t[j++]!=='M')fail();
    let x=take(),y=take(),segments=0;within(x,y);
    while(j<t.length){
      const cmd=t[j++];
      if(cmd==='Z'){if(j!==t.length||!segments)fail();break;}
      if(++segments>10000)fail();
      let a,b;
      if(cmd==='L'){a=take();b=take();}
      else if(cmd==='A'){
        hasArc=true;
        const r=take(),ry=take(),rot=t[j++],large=t[j++],sweep=t[j++];
        a=take();b=take();
        const dx=a-x,dy=b-y,chord=Math.hypot(dx,dy);
        if(r<=0||r!==ry||rot!=='0'||!['0','1'].includes(large)||!['0','1'].includes(sweep)||chord===0||chord>2*r&&!near(chord,2*r))fail();
        const half=chord/2,off=Math.sqrt(Math.max(0,(r-half)*(r+half)));
        const sign=large===sweep?-1:1;
        const cx=x+dx/2-sign*dy/chord*off,cy=y+dy/2+sign*dx/chord*off;
        const start=Math.atan2(y-cy,x-cx),stop=Math.atan2(b-cy,a-cx),tau=2*Math.PI;
        const mod=v=>(v%tau+tau)%tau,forward=sweep==='1';
        const span=mod(forward?stop-start:start-stop);
        for(const angle of [0,Math.PI/2,Math.PI,3*Math.PI/2])if(mod(forward?angle-start:start-angle)<=span)within(cx+r*Math.cos(angle),cy+r*Math.sin(angle));
      }else fail();
      if(a===x&&b===y)fail();within(a,b);x=a;y=b;
    }
    if(!segments)fail();
  }
  if(pos!==end||count!==entityCount)fail();
  // Non-arc extrema can be recomputed without ill-conditioned arc-centre recovery.
  if(bounds!==undefined&&!hasArc&&!actual.every((v,i)=>near(v,[bounds[0],-bounds[3],bounds[2],-bounds[1]][i])))fail();
  return {shapeCount:count,viewBox:vb,scaleMm:scale,nonArcExtentsChecked:bounds!==undefined&&!hasArc};
}
