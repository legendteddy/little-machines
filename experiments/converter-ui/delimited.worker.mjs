// SPDX-License-Identifier: GPL-3.0-or-later
import {decode,detect,convert,inspect,records,summarizeRows,convertRows} from './delimited.mjs';
self.onmessage=async ({data:r})=>{
  try{
    const input=new Uint8Array(r.bytes);
    if(r.workbook||r.source==='xlsx'){
      const start=performance.now();
      if(r.kind==='convert')self.postMessage({kind:'progress',stage:'parsing'});
      const {readWorkbook}=await import('./xlsx-import.mjs');
      const {rows,sheets,index,counts,issue}=await readWorkbook(input,r.sheet);
      if(r.kind==='inspect'){
        const summary=issue?{error:issue}:summarizeRows(rows);
        self.postMessage({kind:'inspected',format:'xlsx',choices:{xlsx:summary},sheets,index,counts,inspectMs:performance.now()-start});
        return;
      }
      if(issue)throw Error(issue);
      const extractMs=performance.now()-start;
      const {bytes,summary,timings}=convertRows(()=>rows,r.target,stage=>{
        if(stage!=='parsing')self.postMessage({kind:'progress',stage});
      });
      self.postMessage({kind:'converted',bytes:bytes.buffer,summary,format:r.target,index,counts,timings:{extractMs,...timings}},[bytes.buffer]);
    }else if(r.kind==='inspect'){
      const at=performance.now();
      const {text,bom}=decode(input);
      const signature=/^[\t\n\r ]*[\[{]/.test(text);
      let result=detect(text,r.jsonNamed||signature);
      if(!r.jsonNamed&&signature&&r.delimitedNamed&&result.choices.json.error)result=detect(text);
      self.postMessage({kind:'inspected',...result,bom,inspectMs:performance.now()-at});
    }else if(r.kind==='convert'&&r.target==='xlsx'){
      const {makeWorkbook}=await import('./xlsx.mjs');
      const {text,bom}=decode(input);
      let at=performance.now();
      self.postMessage({kind:'progress',stage:'parsing'});
      const summary=inspect(text,r.source);
      const parseMs=performance.now()-at;
      at=performance.now();
      self.postMessage({kind:'progress',stage:'serialising'});
      const workbook=await makeWorkbook(records(text,r.source),summary);
      const bytes=await workbook.arrayBuffer();
      self.postMessage({kind:'converted',bytes,summary,bom,format:'xlsx',timings:{parseMs,serialiseMs:performance.now()-at}},[bytes]);
    }else if(r.kind==='convert'){
      const {bytes,summary,bom,timings}=convert(input,r.source,r.target,stage=>self.postMessage({kind:'progress',stage}));
      self.postMessage({kind:'converted',bytes:bytes.buffer,summary,bom,format:r.target,timings},[bytes.buffer]);
    }else throw Error('Unknown delimited operation.');
  }catch(error){self.postMessage({kind:'error',error:error instanceof Error?error.message:'Delimited processing failed.'});}
};
