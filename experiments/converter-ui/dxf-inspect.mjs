// Bounded ASCII envelope/metadata inspection, not a semantic CAD audit.
export const VERSIONS = Object.freeze(['AC1015','AC1018','AC1021','AC1024','AC1027','AC1032']);
export const PLANAR_TYPES = Object.freeze(['LINE','CIRCLE','ARC','LWPOLYLINE']);
const fail = code => { throw new Error(code); };
export function inspectDxf(bytes, {readback = false} = {}) {
  if (!(bytes instanceof Uint8Array) || !bytes.length || bytes.length > (readback ? 8 : 2)*1024*1024) fail('INPUT_SIZE');
  let newlines=0;
  for(const b of bytes){
    if(b>127||b===0||(b<32&&b!==9&&b!==10&&b!==13))fail('ASCII_ONLY');
    if(b===10&&++newlines>400000)fail('GROUP_LIMIT');
  }
  const lines = new TextDecoder().decode(bytes).split(/\r?\n/);
  if (lines.at(-1) === '') lines.pop();
  if (lines.length % 2) fail('INVALID_GROUP_PAIRS');
  if (lines.length > 400000) fail('GROUP_LIMIT');
  const pairs = [];
  for (let i=0;i<lines.length;i+=2) {
    if (!/^\d{1,4}$/.test(lines[i].trim()) || Number(lines[i]) > 1071) fail('INVALID_GROUP_CODE');
    pairs.push([Number(lines[i]),lines[i+1].trim()]);
  }
  const sections = new Map();
  let i=0;
  while (i < pairs.length && !(pairs[i][0]===0 && pairs[i][1]==='EOF')) {
    if (pairs[i][0]!==0 || pairs[i++][1]!=='SECTION' || pairs[i]?.[0]!==2) fail('INVALID_SECTION');
    const name=pairs[i++][1];
    if (!/^[A-Z][A-Z0-9_]{0,63}$/.test(name) || sections.has(name)) fail('INVALID_SECTION');
    const start=i;
    while (i<pairs.length && !(pairs[i][0]===0 && pairs[i][1]==='ENDSEC')) {
      if (pairs[i][0]===0 && ['SECTION','EOF'].includes(pairs[i][1])) fail('TRUNCATED_SECTION');
      i++;
    }
    if (i===pairs.length) fail('TRUNCATED_SECTION');
    if(sections.size>=64)fail('SECTION_LIMIT');
    sections.set(name,pairs.slice(start,i++));
  }
  if (i!==pairs.length-1 || pairs[i]?.[0]!==0 || pairs[i]?.[1]!=='EOF') fail('INVALID_EOF');
  if (!sections.has('ENTITIES')) fail('ENTITIES_REQUIRED');
  const header=sections.get('HEADER') ?? [];
  const variable=(name,code)=>{
    const hits=header.flatMap((p,j)=>p[0]===9&&p[1]===name?[j]:[]);
    if (!hits.length) return null;
    if (hits.length!==1 || header[hits[0]+1]?.[0]!==code) fail('INVALID_HEADER');
    return header[hits[0]+1][1];
  };
  const version=variable('$ACADVER',1);
  if (version!==null && !/^AC\d{4}$/.test(version)) fail('INVALID_HEADER');
  if (version!==null && !VERSIONS.includes(version)) fail('VERSION_UNSUPPORTED');
  const rawUnits=variable('$INSUNITS',70);
  if (rawUnits!==null && !/^\d{1,5}$/.test(rawUnits)) fail('INVALID_HEADER');
  const unitCode=rawUnits===null?null:Number(rawUnits);
  const units=unitCode===1?'in':unitCode===4?'mm':null;
  const counts=Object.create(null);
  let entityCount=0, current=null;
  for (const [code,value] of sections.get('ENTITIES')) {
    if (code===0) {
      if (!/^[A-Z][A-Z0-9_]{0,63}$/.test(value) || ['ENDSEC','ENDTAB','SECTION','EOF'].includes(value)) fail('INVALID_ENTITY_RECORD');
      if (++entityCount>10000) fail('ENTITY_LIMIT');
      current=value;
      counts[value]=(counts[value]??0)+1;
    } else if (current===null) fail('INVALID_ENTITY_RECORD');
  }
  const unknownTypes=Object.keys(counts).filter(t=>!PLANAR_TYPES.includes(t)).sort();
  const unknownSections=[...sections.keys()].filter(s=>!['HEADER','CLASSES','TABLES','BLOCKS','ENTITIES','OBJECTS','THUMBNAILIMAGE','ACDSDATA'].includes(s));
  const warnings=['Metadata and top-level ENTITIES records only; no block expansion, layout classification, geometry, object graph, visibility or semantic audit. Counts include sequence/control records if present.'];
  if (version===null) warnings.push('DXF revision missing; revision compatibility unknown.');
  if (units===null) warnings.push('Units missing, unitless or outside mm/in; physical scale unknown.');
  if (unknownTypes.length) warnings.push('Entity types outside the planar conversion subset are present; geometry not inspected.');
  if (unknownSections.length) warnings.push('Unrecognised sections present; contents not inspected.');
  return {schemaVersion:1,status:'unverified',version,versionProfile:version===null?'unknown':'listed-ascii-revision',
    units,unitCode,sections:[...sections.keys()],unknownSections,entityCount,entityCounts:counts,unknownTypes,warnings};
}
