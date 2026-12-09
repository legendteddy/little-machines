// Lab only: strict ASCII DXF planar centreline subset, not a general CAD exporter.
const LIMIT = 2 * 1024 * 1024;
const fail = code => { throw new Error(code); };
const number = s => {
  if (!/^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$/.test(s ?? '')) fail('INVALID_NUMBER');
  const n = Number(s);
  if (!Number.isFinite(n) || Math.abs(n) > 1e9) fail('COORDINATE_LIMIT');
  return n;
};
const one = (pairs, code, fallback) => {
  const a = pairs.filter(p => p[0] === code);
  if (a.length > 1) fail('DUPLICATE_FIELD');
  if (!a.length) { if (fallback === undefined) fail('MISSING_FIELD'); return fallback; }
  return a[0][1];
};
const num = (pairs, code, fallback) => number(one(pairs, code, fallback === undefined ? undefined : String(fallback)));
function records(pairs) {
  const result = [];
  for (const pair of pairs) {
    if (pair[0] === 0) result.push({type:pair[1],fields:[]});
    else if (result.length) result.at(-1).fields.push(pair);
    else fail('INVALID_RECORD');
  }
  return result;
}
export function dxfToSvg(input, {readback = false} = {}) {
  if (!(input instanceof Uint8Array) || !input.length || input.length > (readback ? 4 * LIMIT : LIMIT)) fail('INPUT_SIZE');
  if (input.some(b => b === 0 || b > 127)) fail('ASCII_ONLY');
  const lines = new TextDecoder().decode(input).split(/\r?\n/);
  if (lines.at(-1) === '') lines.pop();
  if (lines.length % 2) fail('INVALID_GROUP_PAIRS');
  const pairs = [];
  for (let i=0;i<lines.length;i+=2) {
    const key=lines[i].trim();
    if (!/^\d{1,4}$/.test(key)) fail('INVALID_GROUP_CODE');
    pairs.push([Number(key),lines[i+1].trim()]);
  }
  const sections = new Map();
  let i=0;
  while (i<pairs.length && pairs[i][1]!=='EOF') {
    if (pairs[i][0]!==0 || pairs[i++][1]!=='SECTION' || pairs[i]?.[0]!==2) fail('INVALID_SECTION');
    const name=pairs[i++][1];
    if (sections.has(name)) fail('DUPLICATE_SECTION');
    const start=i;
    while (i<pairs.length && !(pairs[i][0]===0 && pairs[i][1]==='ENDSEC')) i++;
    if (i===pairs.length) fail('TRUNCATED_SECTION');
    sections.set(name,pairs.slice(start,i++));
  }
  if (i!==pairs.length-1 || pairs[i][0]!==0 || pairs[i][1]!=='EOF') fail('INVALID_EOF');
  const header=sections.get('HEADER')??[];
  const variable=(name,code)=>{const hits=header.map((p,i)=>p[0]===9&&p[1]===name?i:-1).filter(i=>i>=0);if(hits.length!==1||header[hits[0]+1]?.[0]!==code)fail('HEADER_REQUIRED');return header[hits[0]+1][1];};
  const version=variable('$ACADVER',1);
  if(!['AC1015','AC1018','AC1021','AC1024','AC1027','AC1032'].includes(version))fail('VERSION_UNSUPPORTED');
  const units=variable('$INSUNITS',70);
  if(!['1','4'].includes(units))fail('UNITS_UNSUPPORTED');
  const mm=units==='1'?25.4:1;
  const layers=new Map();
  for(const r of records(sections.get('TABLES')??[]))if(r.type==='LAYER') {
    const name=one(r.fields,2);
    if(layers.has(name))fail('DUPLICATE_LAYER');
    layers.set(name,{flags:num(r.fields,70,0),color:num(r.fields,62,7)});
  }
  const entities=records(sections.get('ENTITIES')??[]);
  if(!entities.length || entities.length>10000)fail('ENTITY_LIMIT');
  const elements=[], counts={};
  let minX=Infinity,minY=Infinity,maxX=-Infinity,maxY=-Infinity;
  const bound=(x,y)=>{minX=Math.min(minX,x);maxX=Math.max(maxX,x);minY=Math.min(minY,y);maxY=Math.max(maxY,y);};
  const p=(x,y)=>`${x} ${-y}`;
  for(const {type,fields:f} of entities){
    if(!['LINE','CIRCLE','ARC','LWPOLYLINE'].includes(type))fail('UNSUPPORTED_ENTITY:'+type);
    if(num(f,67,0)!==0||one(f,410,'Model')!=='Model')fail('PAPER_SPACE');
    const layer=layers.get(one(f,8,'0'));
    if(!layer||layer.color<0||(layer.flags&3)||num(f,60,0)!==0)fail('LAYER_VISIBILITY_UNSUPPORTED');
    if(num(f,39,0)!==0||num(f,210,0)!==0||num(f,220,0)!==0||num(f,230,1)!==1)fail('NONPLANAR_ENTITY');
    // No arbitrary metadata, labels, external references or source text enter SVG.
    if(type==='LINE'){
      const x=num(f,10),y=num(f,20),a=num(f,11),b=num(f,21);
      if(num(f,30,0)!==0||num(f,31,0)!==0)fail('NONPLANAR_ENTITY');
      if(x===a&&y===b)fail('DEGENERATE_LINE');
      bound(x,y);bound(a,b);elements.push(`<path d="M ${p(x,y)} L ${p(a,b)}"/>`);
    }else if(type==='CIRCLE'||type==='ARC'){
      const x=num(f,10),y=num(f,20),r=num(f,40);
      if(r<=0||num(f,30,0)!==0)fail('INVALID_CIRCLE_OR_ARC');
      if(type==='CIRCLE'){
        bound(x-r,y-r);bound(x+r,y+r);elements.push(`<circle cx="${x}" cy="${-y}" r="${r}"/>`);
      }else{
        const start=num(f,50),end=num(f,51);
        if(start<0||start>=360||end<0||end>=360)fail('ARC_ANGLE');
        const sweep=(end-start+360)%360;
        if(sweep===0)fail('DEGENERATE_ARC');
        const point=a=>[x+r*Math.cos(a*Math.PI/180),y+r*Math.sin(a*Math.PI/180)];
        const a=point(start),b=point(end);bound(...a);bound(...b);
        for(const t of [0,90,180,270])if((t-start+360)%360<=sweep)bound(...point(t));
        elements.push(`<path d="M ${p(...a)} A ${r} ${r} 0 ${sweep>180?1:0} 0 ${p(...b)}"/>`);
      }
    }else{
      if(num(f,38,0)!==0||num(f,43,0)!==0||f.some(([k,v])=>[40,41].includes(k)&&number(v)!==0))fail('POLYLINE_WIDTH_OR_ELEVATION');
      const flags=num(f,70,0);if(![0,1,128,129].includes(flags))fail('POLYLINE_FLAGS');
      const coords=f.filter(([k])=>[10,20,42].includes(k));
      const n=num(f,90);if(!Number.isInteger(n)||n<2||n>10000)fail('POLYLINE_COUNT');
      const pts=[];
      for(let j=0;j<coords.length;){
        if(coords[j]?.[0]!==10||coords[j+1]?.[0]!==20)fail('POLYLINE_COORDINATES');
        const x=number(coords[j++][1]),y=number(coords[j++][1]);
        const bulge=coords[j]?.[0]===42?number(coords[j++][1]):0;
        pts.push([x,y,bulge]);
      }
      if(pts.length!==n)fail('POLYLINE_COUNT');
      const closed=Boolean(flags&1);
      if(!closed&&pts.at(-1)[2]!==0)fail('UNUSED_BULGE');
      let d=`M ${p(...pts[0])}`;
      for(let j=0;j<(closed?n:n-1);j++){
        const [x,y,bulge]=pts[j], [a,b]=pts[(j+1)%n];
        const dx=a-x,dy=b-y,len=Math.hypot(dx,dy);
        if(len===0)fail('DEGENERATE_POLYLINE');
        bound(x,y);bound(a,b);
        if(bulge===0){d+=` L ${p(a,b)}`;continue;}
        // DXF bulge is tan(included angle/4); flip SVG sweep after Y inversion.
        const theta=4*Math.atan(bulge),offset=len*(1/bulge-bulge)/4;
        const cx=(x+a)/2-dy/len*offset,cy=(y+b)/2+dx/len*offset;
        const radius=len*(Math.abs(bulge)+1/Math.abs(bulge))/4;
        if(![cx,cy,radius].every(v=>Number.isFinite(v)&&Math.abs(v)<=1e9)||radius<=0)fail('ARC_LIMIT');
        const start=Math.atan2(y-cy,x-cx),tau=2*Math.PI;
        const mod=v=>(v%tau+tau)%tau;
        for(const t of [0,Math.PI/2,Math.PI,3*Math.PI/2]){
          if(mod(theta>0?t-start:start-t)<=Math.abs(theta))bound(cx+radius*Math.cos(t),cy+radius*Math.sin(t));
        }
        d+=` A ${radius} ${radius} 0 ${Math.abs(theta)>Math.PI?1:0} ${theta>0?0:1} ${p(a,b)}`;
      }
      elements.push(`<path d="${d}${closed?' Z':''}"/>`);
    }
    counts[type]=(counts[type]??0)+1;
  }
  // One-unit display padding on every side; original geometry remains unscaled.
  const pad=1/mm,w=maxX-minX+2*pad,h=maxY-minY+2*pad;
  const svg=`<svg xmlns="http://www.w3.org/2000/svg" width="${w*mm}mm" height="${h*mm}mm" viewBox="${minX-pad} ${-maxY-pad} ${w} ${h}"><g fill="none" stroke="black" stroke-width="${0.15/mm}">${elements.join('')}</g></svg>`;
  return {svg,report:{status:'unverified',version,units:units==='1'?'in':'mm',entityCounts:counts,bounds:[minX,minY,maxX,maxY],warnings:['Planar centreline geometry only; styling, layer structure, metadata and CAD editability are not preserved. SVG is not a CNC toolpath.']}};
}
