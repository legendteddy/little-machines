// SPDX-License-Identifier: GPL-3.0-or-later
use std::io::{Cursor,Write};
use acadrust::{DwgReader,DwgWriter,DxfReader,DxfWriter};
use acadrust::io::dwg::DwgReadOptions;
const INPUT:usize=16*1024*1024;
const OUTPUT:usize=32*1024*1024;
struct Capped(Vec<u8>);
impl Write for Capped {
    fn write(&mut self,b:&[u8])->std::io::Result<usize>{
        if b.len()>OUTPUT-self.0.len(){return Err(std::io::Error::other("output limit"));}
        self.0.extend_from_slice(b);Ok(b.len())
    }
    fn flush(&mut self)->std::io::Result<()>{Ok(())}
}
pub fn convert(mode: &str, input: &[u8]) -> Result<(Vec<u8>,String,String),String> {
    if input.len()>INPUT {return Err("input limit".into());}
    let outcome=if mode=="forward" {
        let opt=DwgReadOptions::default().with_max_decompressed_bytes(64*1024*1024).with_max_section_bytes(32*1024*1024);
        DwgReader::from_stream_with_options(Cursor::new(input),opt).read_with_stats().map_err(|e|e.to_string())?
    }else if mode=="reverse" || mode=="dxf" {
        DxfReader::from_reader(Cursor::new(input.to_vec())).map_err(|e|e.to_string())?.read_with_stats().map_err(|e|e.to_string())?
    }else{return Err("bad mode".into())};
    let s=&outcome.stats;
    let mut notes=format!("reader stats: {:?}",s);
    let mut summary=format!("source_records={} decoded={} skipped={} recovered_errors={} stream_completed={} record_stream_read={} diagnostic_count={} codes={:?}",
        s.source_records,s.decoded_source_records,s.skipped_source_records,s.recovered_errors,s.stream_completed,s.record_stream_read,s.diagnostics.len(),
        s.diagnostics.iter().map(|d|d.code.as_str()).collect::<std::collections::BTreeSet<_>>());
    let doc=outcome.document;
    let bytes=if mode=="reverse" {
        let diagnostics=DwgWriter::write_diagnostics(&doc);
        notes.push_str(&format!("; writer diagnostics: {:?}",diagnostics));
        summary.push_str(&format!("; writer_diagnostic_count={}",diagnostics.len()));
        DwgWriter::write_to_vec(&doc).map_err(|e|format!("{summary}; {e}"))?
    }else{
        let w=DxfWriter::new(&doc);
        let omissions=w.omitted_architecture_records();
        notes.push_str(&format!("; omissions: {:?}; proxy_format_substitutions API unavailable in locked 0.6.9",omissions));
        summary.push_str(&format!("; omission_count={}; proxy_substitutions=unavailable",omissions.len()));
        let mut out=Capped(Vec::new());
        w.write_to_writer(&mut out).map_err(|e|format!("{summary}; {e}"))?;
        out.0
    };
    if bytes.len()>OUTPUT{return Err("output limit".into())}
    Ok((bytes,notes,summary))
}
#[cfg(target_arch="wasm32")]
#[wasm_bindgen::prelude::wasm_bindgen]
pub struct Conversion {
    bytes:Vec<u8>,
    notes:String,
    summary:String,
}
#[cfg(target_arch="wasm32")]
#[wasm_bindgen::prelude::wasm_bindgen]
impl Conversion {
    pub fn take_bytes(&mut self)->Vec<u8>{std::mem::take(&mut self.bytes)}
    pub fn diagnostics(&self)->String{self.notes.clone()}
    pub fn summary(&self)->String{self.summary.clone()}
}
#[cfg(target_arch="wasm32")]
#[wasm_bindgen::prelude::wasm_bindgen]
pub fn browser_convert(mode: &str, input: &[u8]) -> Result<Conversion, wasm_bindgen::JsValue> {
    convert(mode,input).map(|(bytes,notes,summary)|Conversion{bytes,notes,summary}).map_err(|e|wasm_bindgen::JsValue::from_str(&e))
}
