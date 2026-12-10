// SPDX-License-Identifier: GPL-3.0-or-later
import {BOOK_LIMITS,openBookArchive,safePart} from './xlsx-archive.mjs';
const SS='http://schemas.openxmlformats.org/spreadsheetml/2006/main';
const R='http://schemas.openxmlformats.org/officeDocument/2006/relationships';
const P='http://schemas.openxmlformats.org/package/2006/relationships';
const C='http://schemas.openxmlformats.org/package/2006/content-types';
const workbookType='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml';
const badChars=/[^\u0009\u000a\u000d\u0020-\ud7ff\ue000-\ufffd\u{10000}-\u{10ffff}]/u;
const error=message=>{throw Error(message);};
const wbError=()=>error('Invalid or unsupported XLSX workbook structure.');
const xmlError=()=>error('Malformed or unsupported XLSX XML.');
function entities(s){
  return s.replace(/&(?:amp;|lt;|gt;|apos;|quot;|#[0-9]{1,8};|#x[0-9a-fA-F]{1,8};)?/g,m=>{
    switch(m){
      case '&amp;':return '&';case '&lt;':return '<';case '&gt;':return '>';case '&apos;':return "'";case '&quot;':return '"';
      default:{
        if(m==='&')xmlError();
        const n=m[2]==='x'?Number.parseInt(m.slice(3,-1),16):Number(m.slice(2,-1));
        if(n>0x10ffff)xmlError();
        const c=String.fromCodePoint(n);
        if(badChars.test(c))xmlError();
        return c;
      }
    }
  });
}
// Narrow UTF-8 XML grammar for OPC, with namespace-aware core elements.
// DTDs, entities other than built-ins/numeric references, CDATA and PIs are not enabled.
function parseXML(bytes,rootName,namespace){
  let src;
  try{src=new TextDecoder('utf-8',{fatal:true}).decode(bytes).replace(/\r\n?/g,'\n');}
  catch{xmlError();}
  if(badChars.test(src))xmlError();
  src=src.replace(/^<\?xml[ \t\n]+version=(?:"1\.0"|'1\.0')(?:[ \t\n]+encoding=(?:"UTF-8"|'UTF-8'|"utf-8"|'utf-8'))?(?:[ \t\n]+standalone=(?:"(?:yes|no)"|'(?:yes|no)'))?[ \t\n]*\?>/,'');
  const tokens=/[^<]+|<!--[\s\S]*?-->|<\/?[A-Za-z_][A-Za-z0-9_.:-]*(?:[^<>"']|"[^"<]*"|'[^'<]*')*>/gy;
  const attribute=/[ \t\n]+([A-Za-z_][A-Za-z0-9_.:-]*)[ \t\n]*=[ \t\n]*(?:"([^"]*)"|'([^']*)')/gy;
  const qname=/^(?:([A-Za-z_][\w.-]*):)?([A-Za-z_][\w.-]*)$/;
  const stack=[];
  const base=Object.assign(Object.create(null),{xml:'http://www.w3.org/XML/1998/namespace','':''});
  let root=null,count=0,i=0;
  while(i<src.length){
    const token=tokens.exec(src)?.[0];
    if(!token||++count>BOOK_LIMITS.nodes)xmlError();
    i=tokens.lastIndex;
    const parent=stack.at(-1);
    if(token[0]!=='<'){
      if(token.includes(']]>'))xmlError();
      if(parent){
        // Bound both representations: a legal 32,767-character cell can
        // occupy more than 128 KiB of XML after entity escaping.
        if(token.length>512*1024)xmlError();
        const value=entities(token);
        if(parent.text.length+value.length>65536)xmlError();
        parent.text+=value;
      }
      else if(!/^[ \t\n]*$/.test(token))xmlError();
      continue;
    }
    if(token.startsWith('<!--')){if(token.slice(4,-3).includes('--'))xmlError();continue;}
    if(token.startsWith('</')){
      if(!parent||token.slice(2,-1).trimEnd()!==parent.q)xmlError();
      stack.pop();continue;
    }
    const selfClosing=token.endsWith('/>');
    const tag=token.slice(1,selfClosing?-2:-1);
    const q=/^[A-Za-z_][A-Za-z0-9_.:-]*/.exec(tag)[0];
    const match=qname.exec(q);
    if(!match||stack.length>=BOOK_LIMITS.depth)xmlError();
    const raw=Object.create(null), ns=Object.create(parent?.ns??base);
    attribute.lastIndex=q.length;
    let pos=q.length,n=0;
    while(pos<tag.length){
      const attr=attribute.exec(tag);
      if(!attr){if(!/^[ \t\n]*$/.test(tag.slice(pos)))xmlError();break;}
      pos=attribute.lastIndex;
      const [,key,d,s]=attr;
      const value=entities((d??s).replace(/[\t\n]/g,' '));
      const parts=qname.exec(key);
      if(++n>96||!parts||Object.hasOwn(raw,key)||value.length>65536)xmlError();
      raw[key]=value;
      if(key==='xmlns')ns['']=value;
      if(parts[1]==='xmlns')ns[parts[2]]=value;
    }
    const uri=ns[match[1]??''];
    if(uri===undefined)xmlError();
    const attrs=Object.create(null);
    for(const [key,value] of Object.entries(raw)){
      if(key==='xmlns'||key.startsWith('xmlns:'))continue;
      const [,prefix,local]=qname.exec(key);
      if(prefix&&!ns[prefix])xmlError();
      const expanded=prefix?ns[prefix]+' '+local:local;
      if(Object.hasOwn(attrs,expanded))xmlError();
      attrs[expanded]=value;
    }
    const node={q,name:match[2],uri,attrs,children:[],text:'',ns};
    if(parent)parent.children.push(node);
    else{if(root)xmlError();root=node;}
    if(!selfClosing)stack.push(node);
  }
  if(stack.length||root?.name!==rootName||root?.uri!==namespace)xmlError();
  return root;
}
const children=(node,name,uri=node.uri)=>node.children.filter(x=>x.name===name&&x.uri===uri);
function only(node,name,required=false){
  const candidates=children(node,name);
  if(candidates.length>1||required&&!candidates.length)wbError();
  return candidates[0];
}
const int=s=>/^(0|[1-9]\d{0,8})$/.test(s??'')?Number(s):wbError();
const positive=s=>int(s)||wbError();
const lexical=n=>{if(n.children.length)wbError();return n.text;};
function literal(node){
  const pieces=[];
  for(const child of node.children){
    if(child.uri!==SS)wbError();
    if(child.name==='t')pieces.push(lexical(child));
    else if(child.name==='r'){
      if(child.children.some(c=>c.uri!==SS||!['rPr','t'].includes(c.name)))wbError();
      pieces.push(lexical(only(child,'t',true)));
    }else if(!['rPh','phoneticPr'].includes(child.name))wbError();
  }
  if(!/^[ \t\n\r]*$/.test(node.text))wbError();
  const text=pieces.join('').replace(/_x([0-9a-f]{4})_/gi,(_,hex)=>String.fromCharCode(parseInt(hex,16)));
  if(text.length>32767||badChars.test(text))error('Unsupported workbook cell text or character.');
  return text;
}
function relationshipTarget(relFile,target){
  if(!target||target.startsWith('//'))wbError();
  if(target[0]==='/')target=target.slice(1);
  else {
    const base=relFile==='_rels/.rels'?'':relFile.slice(0,relFile.lastIndexOf('/_rels/')+1);
    const path=base.split('/').filter(Boolean);
    for(const item of target.split('/')){
      if(item==='..'){if(!path.length)wbError();path.pop();}
      else if(!safePart(item)||item.includes('/'))wbError();
      else path.push(item);
    }
    target=path.join('/');
  }
  if(!safePart(target))wbError();
  return target;
}
function relationships(root,file,names){
  const result=new Map();
  for(const rel of root.children){
    if(rel.name!=='Relationship'||rel.uri!==P)wbError();
    const a=rel.attrs;
    if(a.TargetMode&&a.TargetMode!=='Internal')error('External XLSX relationships are not supported.');
    if(!a.Id||result.has(a.Id)||!a.Type||!a.Target)wbError();
    const target=relationshipTarget(file,a.Target);
    if(!names.has(target))wbError();
    result.set(a.Id,{type:a.Type,target});
  }
  return result;
}
function cellValue(cell,shared,counters){
  if(cell.children.some(c=>c.uri!==SS||!['v','is','f'].includes(c.name)))wbError();
  if(only(cell,'f'))error('This worksheet contains formulas. Save a values-only copy in Excel and retry. Cached formula values are not used.');
  if(cell.attrs.cm||cell.attrs.vm)error('Unsupported cell metadata.');
  const t=cell.attrs.t??'n', v=only(cell,'v'), inline=only(cell,'is');
  if(t==='inlineStr'){
    if(v)wbError();
    return inline?literal(inline):'';
  }
  if(inline)wbError();
  if(!v&&t==='n')return '';
  if(!v)wbError();
  const value=lexical(v);
  if(t==='s'){
    const index=int(value);
    if(index>=shared.length)wbError();
    return shared[index];
  }
  if(t==='n'){
    if(value==='')return '';
    if(!/^[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?$/.test(value)||value.length>128)wbError();
    counters.numeric++;return value;
  }
  if(t==='b'&&(value==='0'||value==='1')){counters.booleans++;return value==='1'?'TRUE':'FALSE';}
  if(t==='d'&&/^\d{4}-\d{2}-\d{2}(?:T\d{2}:\d{2}:\d{2}(?:\.\d{1,9})?(?:Z|[+-]\d{2}:\d{2})?)?$/.test(value)){
    const [y,m,d]=value.slice(0,10).split('-').map(Number),time=value.slice(11,19).split(':').map(Number);
    const days=[31,(y%4===0&&(y%100!==0||y%400===0))?29:28,31,30,31,30,31,31,30,31,30,31];
    if(m<1||m>12||d<1||d>days[m-1]||time.length>1&&(time[0]>23||time[1]>59||time[2]>59)||
      /[+-](?:2[4-9]|[3-9]\d):|[+-]\d{2}:[6-9]\d$/.test(value))wbError();
    counters.isoDates++;return value;
  }
  error('Unsupported XLSX cell type or spreadsheet error. Save a values-only worksheet without errors and retry.');
}
const enabled=v=>{
  if(v===undefined||v==='0'||v==='false')return false;
  if(v==='1'||v==='true')return true;
  return wbError();
};
const coordinate=s=>{
  const m=/^([A-Z]{1,3})([1-9]\d{0,6})$/.exec(s??'');
  if(!m)wbError();
  return [Number(m[2]),[...m[1]].reduce((a,c)=>a*26+c.charCodeAt(0)-64,0)];
};
function extract(sheet,shared){
  if(only(sheet,'mergeCells'))error('Merged cells are not supported. Unmerge the selected worksheet and retry.');
  const cols=only(sheet,'cols');
  if(cols&&children(cols,'col').some(c=>enabled(c.attrs.hidden)||c.attrs.width==='0')||
     enabled(only(sheet,'sheetFormatPr')?.attrs.zeroHeight))error('Unhide rows and columns before importing this worksheet.');
  const dimension=only(sheet,'dimension')?.attrs.ref;
  if(dimension){
    const ends=dimension.split(':');
    if(ends.length>2)wbError();
    const [[r1,c1],[r2,c2]=[r1,c1]]=ends.map(coordinate);
    if(r2<r1||c2<c1||r2>50000||c2>256)error('Worksheet exceeds the 50,000-row or 256-column limit.');
  }
  const rows=[],counts={numeric:0,booleans:0,isoDates:0,padded:0};
  let lastRow=0,total=0,chars=0;
  for(const row of only(sheet,'sheetData',true).children){
    if(row.name!=='row'||row.uri!==SS)wbError();
    if(enabled(row.attrs.hidden)||row.attrs.ht==='0')error('Unhide rows before importing this worksheet.');
    const rn=row.attrs.r===undefined?lastRow+1:positive(row.attrs.r);
    if(rn<=lastRow||rn>50000)error('Invalid or oversized worksheet row coordinate.');
    while(rows.length<rn-1)rows.push([]);
    const data=[];
    for(const cell of row.children){
      if(cell.uri!==SS||cell.name!=='c')wbError();
      const [r,c]=cell.attrs.r===undefined?[rn,data.length+1]:coordinate(cell.attrs.r);
      if(r!==rn||c<=data.length||c>256)error('Invalid or oversized worksheet cell coordinate.');
      total+=c-data.length;
      if(total>250000)error('Worksheet exceeds the 250,000-field expansion limit.');
      const value=cellValue(cell,shared,counts);
      if((chars+=value.length)>4*1024*1024)error('Worksheet text exceeds the extraction limit.');
      while(data.length<c-1){data.push('');counts.padded++;}
      data.push(value);
    }
    rows.push(data);lastRow=rn;
  }
  return {rows,counts};
}

export async function readWorkbook(bytes,selected){
  const zip=openBookArchive(bytes), names=new Set(zip.names);
  const read=(name,tag,ns)=>zip.read(name).then(bytes=>parseXML(bytes,tag,ns));
  const manifest=await read('[Content_Types].xml','Types',C);
  const types=new Map();
  for(const e of manifest.children){
    if(e.uri!==C||!['Override','Default'].includes(e.name)||!e.attrs.ContentType)wbError();
    if(/macro|vba|activeX|externalLink|binSheet/i.test(e.attrs.ContentType))error('Only ordinary unencrypted XLSX workbooks are supported.');
    if(e.name==='Override'){
      const p=e.attrs.PartName;
      if(!p?.startsWith('/')||!safePart(p.slice(1))||types.has(p.slice(1))||!names.has(p.slice(1)))wbError();
      types.set(p.slice(1),e.attrs.ContentType);
    }
  }
  let rootRels,bookRels;
  const officeType=R+'/officeDocument';
  for(const file of zip.names.filter(n=>/\.rels$/i.test(n))){
    const rels=relationships(await read(file,'Relationships',P),file,names);
    if(file==='_rels/.rels')rootRels=rels;
    else if(file==='xl/_rels/workbook.xml.rels')bookRels=rels;
  }
  const docs=[...(rootRels??[]).values()].filter(r=>r.type===officeType);
  if(docs.length!==1||docs[0].target!=='xl/workbook.xml'||types.get('xl/workbook.xml')!==workbookType||!bookRels)
    error('Only standard XLSX workbook packages are supported.');
  const book=await read('xl/workbook.xml','workbook',SS);
  const list=only(book,'sheets',true).children;
  if(!list.length||list.length>BOOK_LIMITS.sheets)error('XLSX supports up to 32 worksheets.');
  const seen=new Set(),targets=new Set();
  const sheets=list.map((entry,i)=>{
    const {name,state='visible'}=entry.attrs;
    const rel=bookRels.get(entry.attrs[R+' id']);
    if(entry.name!=='sheet'||entry.uri!==SS||!name||name.length>31||seen.has(name.toLowerCase())||
       !['visible','hidden','veryHidden'].includes(state)||!rel||targets.has(rel.target))wbError();
    seen.add(name.toLowerCase());targets.add(rel.target);
    return {index:i,name,available:state==='visible'&&rel.type===R+'/worksheet'&&
      types.get(rel.target)==='application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml',target:rel.target};
  });
  const index=selected??sheets.find(s=>s.available)?.index;
  const sheet=sheets[index],safeSheets=sheets.map(({target,...s})=>s);
  if(!sheet?.available)return {sheets:safeSheets,index,issue:'No supported visible worksheet is selected.'};
  const strings=[...bookRels.values()].filter(r=>r.type===R+'/sharedStrings');
  if(strings.length>1)wbError();
  try{
    let shared=[];
    if(strings.length){
      const sst=await read(strings[0].target,'sst',SS);
      if(sst.children.some(e=>e.uri!==SS||!['si','extLst'].includes(e.name)))wbError();
      shared=children(sst,'si').map(literal);
    }
    if(shared.length>250000)error('XLSX shared string limit exceeded.');
    return {sheets:safeSheets,index,...extract(await read(sheet.target,'worksheet',SS),shared)};
  }catch(e){return {sheets:safeSheets,index,issue:e.message};}
}
