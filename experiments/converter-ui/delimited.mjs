// SPDX-License-Identifier: GPL-3.0-or-later
export const LIMITS=Object.freeze({input:2*1024*1024,output:4*1024*1024,field:65536,rows:50000,columns:256,cells:250000,previewRows:12,previewCols:8,previewChars:120});
const delimiters={csv:',',tsv:'\t'};
const separator=f=>{if(!Object.hasOwn(delimiters,f))throw Error('Choose comma or tab as the source delimiter.');return delimiters[f];};
const encoder=new TextEncoder();
const risk=/^(?:[\t\n\r]|[\s\p{Cf}]*[=+\-@＝＋－＠])/u;

export function decode(bytes){
  if(!(bytes instanceof Uint8Array)||bytes.byteLength>LIMITS.input)throw Error('Delimited input exceeds 2 MiB.');
  let text;
  try{text=new TextDecoder('utf-8',{fatal:true,ignoreBOM:true}).decode(bytes);}
  catch{throw Error('Invalid UTF-8. Export the original as UTF-8 and try again.');}
  const bom=text.startsWith('\uFEFF');
  if(bom)text=text.slice(1);
  if(text.includes('\0'))throw Error('NUL characters are not supported in delimited text.');
  return {text,bom};
}

export function* records(text,format){
  const sep=separator(format);
  let i=0,count=0,cells=0;
  const fail=(message,field)=>{throw Error('Record '+count+', field '+field+': '+message);};
  while(i<text.length){
    if(++count>LIMITS.rows)throw Error('Input exceeds 50,000 records.');
    const row=[];
    if(text[i]!=='\n'&&text[i]!=='\r'){
      for(;;){
        const field=row.length+1;
        if(field>LIMITS.columns)throw Error('A record exceeds 256 fields.');
        if(++cells>LIMITS.cells)throw Error('Input exceeds 250,000 cells.');
        const quoted=text[i]==='"';
        const start=quoted?++i:i;
        if(quoted){
          let end,escaped=false;
          for(;;){
            end=text.indexOf('"',i);
            if(end<0)fail('Unclosed quoted field.',field);
            if(end-start>2*LIMITS.field)fail('A field exceeds 65,536 UTF-16 code units.',field);
            if(text[end+1]!=='"')break;
            escaped=true;i=end+2;
          }
          let value=text.slice(start,end);
          if(escaped)value=value.replace(/""/g,'"');
          if(value.length>LIMITS.field)fail('A field exceeds 65,536 UTF-16 code units.',field);
          row.push(value);i=end+1;
          if(i<text.length&&text[i]!==sep&&text[i]!=='\r'&&text[i]!=='\n')fail('Only a delimiter or record ending may follow a closing quote.',field);
        }else{
          while(i<text.length&&text[i]!==sep&&text[i]!=='\r'&&text[i]!=='\n'){
            if(text[i]==='"')fail('Unexpected quotation mark in an unquoted field.',field);
            if(text[i]==='\0')fail('NUL characters are not supported.',field);
            if(++i-start>LIMITS.field)fail('A field exceeds 65,536 UTF-16 code units.',field);
          }
          row.push(text.slice(start,i));
        }
        if(text[i]!==sep)break;
        i++;
      }
    }
    if(text[i]==='\r'){
      if(text[i+1]!=='\n')fail('Use LF or CRLF between records, not a lone CR.',row.length+1);
      i+=2;
    }else if(text[i]==='\n')i++;
    yield row;
  }
}

function summarizer(){
  const s={rows:0,columns:0,minColumns:null,cells:0,ragged:false,risky:0,multipleFields:false,preview:[],shortened:false};
  return {summary:s, row(row){
    s.rows++;s.columns=Math.max(s.columns,row.length);s.minColumns=Math.min(s.minColumns??row.length,row.length);
    s.cells+=row.length;s.ragged=s.columns!==s.minColumns;s.multipleFields||=row.length>1;
    for(const value of row)if(risk.test(value))s.risky++;
    if(s.preview.length<LIMITS.previewRows){
      const visible=row.slice(0,LIMITS.previewCols);
      s.shortened||=row.length>visible.length;
      s.preview.push(visible.map(cell=>{
        if(cell.length<=LIMITS.previewChars)return cell;
        s.shortened=true;
        let stop=LIMITS.previewChars;
        if(/[\uD800-\uDBFF]/.test(cell[stop-1]))stop--;
        return cell.slice(0,stop)+'…';
      }));
    }else s.shortened=true;
  }};
}

export function inspect(text,format){
  const collector=summarizer();
  for(const row of records(text,format))collector.row(row);
  return collector.summary;
}

export function detect(text){
  const choices={};
  for(const f of ['csv','tsv']){
    try{choices[f]=inspect(text,f);}
    catch(e){choices[f]={error:e.message};}
  }
  const evidence=Object.keys(choices).filter(f=>choices[f].multipleFields);
  return {format:evidence.length===1?evidence[0]:null,choices};
}

function rowText(row,sep){
  return row.map(value=>value.includes(sep)||/["\n\r]/.test(value)||value.startsWith('\uFEFF')||
    row.length===1&&value===''?'"'+value.replace(/"/g,'""')+'"':value).join(sep)+'\r\n';
}
export function convert(input,source,target,onStage=()=>{}){
  const sep=separator(target);
  separator(source);
  if(source===target)throw Error('Choose the other delimiter as the output.');
  const {text,bom}=decode(input);
  const collector=summarizer();
  let at=performance.now();
  onStage('parsing');
  for(const row of records(text,source))collector.row(row);
  const parseMs=performance.now()-at;
  at=performance.now();
  onStage('serialising');
  const chunks=[];
  let length=0;
  for(const row of records(text,source)){
    const line=rowText(row,sep);
    if((length+=line.length)>LIMITS.output)throw Error('Delimited output exceeds 4 MiB.');
    chunks.push(line);
  }
  const output=chunks.join('');
  const bytes=encoder.encode(output);
  if(bytes.byteLength>LIMITS.output)throw Error('Delimited output exceeds 4 MiB.');
  const serialiseMs=performance.now()-at;
  at=performance.now();
  const check=records(output,target), want=records(text,source);
  for(;;){
    const {value:a,done:end}=want.next(), {value:b,done:last}=check.next();
    if(end!==last||(!end&&(a.length!==b.length||a.some((field,i)=>field!==b[i]))))throw Error('Round-trip field validation failed. No output retained.');
    if(end)break;
  }
  const timings={parseMs,serialiseMs,validateMs:performance.now()-at};
  return {bytes,summary:collector.summary,bom,timings};
}
