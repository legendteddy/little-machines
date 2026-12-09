// Lab: bounded, inert XML subset; no DOM insertion, network, or arbitrary SVG execution.
const LIMIT=2*1024*1024, MAX=1e9;
const fail=code=>{throw new Error(code)};
const numeric=/^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$/;
function num(s){if(typeof s!=='string'||!numeric.test(s))fail('NUMBER');const n=Number(s);if(!Number.isFinite(n)||Math.abs(n)>MAX)fail('NUMBER_LIMIT');return n;}
function list(s){if(typeof s!=='string'||!s.trim())fail('MISSING_VALUE');return s.trim().split(/\s+/).map(num);}
function physical(s){const m=/^([+-]?(?:\d+(?:\.\d*)?|\.\d+))(mm|in)$/.exec(s??'');if(!m)fail('PHYSICAL_UNITS_REQUIRED');const n=num(m[1])*(m[2]==='in'?25.4:1);if(n<=0||n>MAX)fail('VIEWPORT_LIMIT');return n;}
const eq=(a,b)=>a[0]===b[0]&&a[1]===b[1];
function tokens(source){
  const re=/<(\/?)([A-Za-z][A-Za-z0-9]*)([^<>]*?)>/gy;
  const attr=/\s+([A-Za-z][A-Za-z0-9-]*)\s*=\s*(?:"([^"<>]*)"|'([^'<>]*)')/gy;
  const out=[];let pos=0;
  while(pos<source.length){
    while(/\s/.test(source[pos]??''))pos++;
    if(pos===source.length)break;
    re.lastIndex=pos;const m=re.exec(source);if(!m)fail('XML_SUBSET');pos=re.lastIndex;
    let rest=m[3].trimEnd();const close=m[1]==='/',empty=rest.endsWith('/');if(empty)rest=rest.slice(0,-1).trimEnd();
    const a=Object.create(null);let i=0;
    while(i<rest.length){attr.lastIndex=i;const q=attr.exec(rest);if(!q||Object.hasOwn(a,q[1]))fail('ATTRIBUTE_SYNTAX');a[q[1]]=q[2]??q[3];i=attr.lastIndex;}
    if(close&&(empty||i))fail('CLOSING_TAG');
    out.push({name:m[2],a,close,empty});if(out.length>20004)fail('TOKEN_LIMIT');
  }return out;
}
function pathVertices(d){
  if(typeof d!=='string')fail('PATH_REQUIRED');
  const t=d.trim().split(/\s+/);let i=0;const take=()=>num(t[i++]);
  if(t[i++]!=='M')fail('PATH_MOVE');const pts=[[take(),take(),0]];let closed=false;
  while(i<t.length){
    const cmd=t[i++],p=pts.at(-1);
    if(cmd==='Z'){if(i!==t.length)fail('PATH_AFTER_CLOSE');closed=true;break;}
    if(cmd==='L')pts.push([take(),take(),0]);
    else if(cmd==='A'){
      const rx=take(),ry=take(),rotation=take(),large=take(),sweep=take(),q=[take(),take(),0];
      if(rx<=0||rx!==ry||rotation!==0||![0,1].includes(large)||![0,1].includes(sweep))fail('ARC_SUBSET');
      const chord=Math.hypot(q[0]-p[0],q[1]-p[1]);if(chord===0)fail('DEGENERATE_ARC');
      const ratio=chord/(2*rx);if(ratio>1+1e-12)fail('ARC_RADIUS_RESCALE');
      let angle=2*Math.asin(Math.min(1,ratio));if(large)angle=2*Math.PI-angle;
      p[2]=Math.tan(angle/4)*(sweep?-1:1); // SVG Y down -> DXF Y up.
      if(!Number.isFinite(p[2])||Math.abs(p[2])>MAX)fail('ARC_LIMIT');pts.push(q);
    }else fail('PATH_COMMAND');
    if(pts.length>10000)fail('VERTEX_LIMIT');
  }
  if(closed&&eq(pts[0],pts.at(-1)))pts.pop();
  return {pts,closed};
}
export function svgToDxf(input){
  if(!(input instanceof Uint8Array)||!input.length||input.length>LIMIT)fail('INPUT_SIZE');
  if(input.some(b=>b===0||b>127))fail('ASCII_ONLY');
  const source=new TextDecoder().decode(input);if(source.includes('&'))fail('ENTITY_REFERENCE');
  const tags=tokens(source);const root=tags.shift();if(!root||root.name!=='svg'||root.close||root.empty)fail('SVG_ROOT');
  const presentation=['fill','stroke','stroke-width'];
  const allowed=(a,keys)=>{if(Object.keys(a).some(k=>!keys.includes(k)))fail('UNSUPPORTED_ATTRIBUTE');};
  function style(a,parent){const fill=a.fill??parent.fill,stroke=a.stroke??parent.stroke,width=a['stroke-width']??parent.width;
    if(fill!=='none'||!(/^(black|#[0-9a-fA-F]{3}|#[0-9a-fA-F]{6})$/.test(stroke??''))||num(width)<=0)fail('CENTRELINE_STYLE');return {fill,stroke,width};}
  allowed(root.a,['xmlns','width','height','viewBox',...presentation]);
  if(root.a.xmlns!=='http://www.w3.org/2000/svg')fail('SVG_NAMESPACE');
  const w=physical(root.a.width),h=physical(root.a.height),vb=list(root.a.viewBox);
  if(vb.length!==4||vb[2]<=0||vb[3]<=0)fail('VIEWBOX');const scale=w/vb[2];
  if(!Number.isFinite(scale)||scale<=0||Math.abs(scale-h/vb[3])>scale*1e-12)fail('NONUNIFORM_SCALE');
  const map=p=>{const q=[(p[0]-vb[0])*scale,h-(p[1]-vb[1])*scale];if(q.some(x=>!Number.isFinite(x)||Math.abs(x)>MAX))fail('COORDINATE_LIMIT');if(q[0]<-1e-8||q[0]>w+1e-8||q[1]<-1e-8||q[1]>h+1e-8)fail('VIEWPORT_CLIPPING');return q;};
  const entities=[];const stack=[{name:'svg',style:{fill:root.a.fill??'black',stroke:root.a.stroke??'none',width:root.a['stroke-width']??'1'}}];
  const contained=(x,y,r)=>{map([x-r,y-r]);map([x+r,y+r]);};
  function poly(pts,closed){
    if(pts.length<2||pts.length>10000)fail('VERTEX_LIMIT');
    const mapped=pts.map(p=>[...map(p),p[2]??0]);
    for(let j=0;j<(closed?pts.length:pts.length-1);j++){
      const p=pts[j],q=pts[(j+1)%pts.length];if(eq(p,q)||eq(mapped[j],mapped[(j+1)%pts.length]))fail('DEGENERATE_SEGMENT');
      if(p[2]){const dx=q[0]-p[0],dy=q[1]-p[1],len=Math.hypot(dx,dy),b=-p[2]; // source SVG coordinates
        const theta=4*Math.atan(b),offset=len*(1/b-b)/4,cx=(p[0]+q[0])/2-dy/len*offset,cy=(p[1]+q[1])/2+dx/len*offset,r=len*(Math.abs(b)+1/Math.abs(b))/4;
        if(![cx,cy,r].every(n=>Number.isFinite(n)&&Math.abs(n)<=MAX))fail('ARC_LIMIT');
        const start=Math.atan2(p[1]-cy,p[0]-cx),tau=2*Math.PI,mod=x=>(x%tau+tau)%tau;
        for(const a of [0,Math.PI/2,Math.PI,3*Math.PI/2])if(mod(theta>0?a-start:start-a)<=Math.abs(theta))map([cx+r*Math.cos(a),cy+r*Math.sin(a)]);
      }
    }
    entities.push({type:'LWPOLYLINE',pts:mapped,closed});
  }
  for(const tag of tags){
    if(tag.close){if(stack.at(-1)?.name!==tag.name)fail('TAG_MISMATCH');stack.pop();continue;}
    if(!stack.length||stack.length>8)fail('NESTING_LIMIT');
    const {name,a}=tag, parent=stack.at(-1).style;
    if(name==='g'){allowed(a,presentation);const st=style(a,parent);if(!tag.empty)stack.push({name,style:st});continue;}
    if(!tag.empty)fail('EMPTY_SHAPE_REQUIRED');style(a,parent);
    if(name==='circle'){allowed(a,['cx','cy','r',...presentation]);const x=num(a.cx),y=num(a.cy),r=num(a.r);if(r<=0)fail('CIRCLE_RADIUS');contained(x,y,r);const radius=r*scale;if(!Number.isFinite(radius)||radius<=0)fail('CIRCLE_RADIUS');entities.push({type:'CIRCLE',p:map([x,y]),r:radius});}
    else if(name==='line'){allowed(a,['x1','y1','x2','y2',...presentation]);const p=map([num(a.x1),num(a.y1)]),q=map([num(a.x2),num(a.y2)]);if(eq(p,q))fail('DEGENERATE_SEGMENT');entities.push({type:'LINE',p,q});}
    else if(name==='rect'){allowed(a,['x','y','width','height',...presentation]);const x=num(a.x),y=num(a.y),a1=num(a.width),b1=num(a.height);if(a1<=0||b1<=0)fail('RECT_SIZE');poly([[x,y,0],[x+a1,y,0],[x+a1,y+b1,0],[x,y+b1,0]],true);}
    else if(name==='polygon'||name==='polyline'){allowed(a,['points',...presentation]);const v=list(a.points);if(v.length%2)fail('POINTS');const p=[];for(let i=0;i<v.length;i+=2)p.push([v[i],v[i+1],0]);poly(p,name==='polygon');}
    else if(name==='path'){allowed(a,['d',...presentation]);const {pts,closed}=pathVertices(a.d);poly(pts,closed);}
    else fail('UNSUPPORTED_ELEMENT');
    if(entities.length>10000)fail('ENTITY_LIMIT');
  }
  if(stack.length||!entities.length)fail('INCOMPLETE_SVG');
  const out=[];const tag=(...values)=>out.push(...values.map(String));
  tag(0,'SECTION',2,'HEADER',9,'$ACADVER',1,'AC1015',9,'$INSUNITS',70,4,9,'$HANDSEED',5,'10000',0,'ENDSEC',0,'SECTION',2,'TABLES',0,'TABLE',2,'LAYER',5,'10',330,'0',100,'AcDbSymbolTable',70,1,0,'LAYER',5,'11',330,'10',100,'AcDbSymbolTableRecord',100,'AcDbLayerTableRecord',2,'0',70,0,62,7,6,'CONTINUOUS',0,'ENDTAB',0,'ENDSEC',0,'SECTION',2,'ENTITIES');
  for(const [i,e] of entities.entries()){
    tag(0,e.type,5,(32+i).toString(16).toUpperCase(),100,'AcDbEntity',8,'0');
    if(e.type==='CIRCLE')tag(100,'AcDbCircle',10,e.p[0],20,e.p[1],30,0,40,e.r);
    else if(e.type==='LINE')tag(100,'AcDbLine',10,e.p[0],20,e.p[1],30,0,11,e.q[0],21,e.q[1],31,0);
    else {tag(100,'AcDbPolyline',90,e.pts.length,70,e.closed?1:0);for(const [x,y,b] of e.pts)tag(10,x,20,y,42,b);}
  }
  tag(0,'ENDSEC',0,'EOF');const dxf=out.join('\n')+'\n';if(dxf.length>8*LIMIT)fail('OUTPUT_LIMIT');
  return {dxf,report:{status:'unverified',units:'mm',viewportMm:[w,h],entityCount:entities.length,warnings:['Centreline geometry only. Original CAD origin, layers, styling and metadata are not restored. Coordinates are relative to the lower-left SVG viewport.']}};
}
