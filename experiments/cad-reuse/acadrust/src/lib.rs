// SPDX-License-Identifier: GPL-3.0-or-later
use std::io::Cursor;
use acadrust::{DwgReader,DwgWriter,DxfReader,DxfWriter};
use acadrust::io::dwg::DwgReadOptions;
pub fn convert(mode: &str, input: &[u8]) -> Result<(Vec<u8>,String),String> {
    if input.len() > 16*1024*1024 { return Err("input limit".into()); }
    let (doc, mut notes) = if mode=="forward" {
        let opt = DwgReadOptions::default().with_max_decompressed_bytes(64*1024*1024).with_max_section_bytes(32*1024*1024);
        let mut r = DwgReader::from_stream_with_options(Cursor::new(input), opt);
        let outcome = r.read_with_stats().map_err(|e| e.to_string())?;
        (outcome.document, format!("reader stats: {:?}", outcome.stats))
    } else if mode=="reverse" || mode=="dxf" {
        let r = DxfReader::from_reader(Cursor::new(input.to_vec())).map_err(|e|e.to_string())?;
        let outcome = r.read_with_stats().map_err(|e|e.to_string())?;
        (outcome.document, format!("reader stats: {:?}", outcome.stats))
    } else { return Err("bad mode".into()); };
    let bytes = if mode=="reverse" {
        notes.push_str(&format!(" writer diagnostics: {:?}",DwgWriter::write_diagnostics(&doc)));
        DwgWriter::write_to_vec(&doc).map_err(|e|e.to_string())?
    } else {
        let w=DxfWriter::new(&doc);
        notes.push_str(&format!(" omissions: {:?}; proxy substitutions: {:?}",w.omitted_architecture_records(),w.proxy_format_substitutions()));
        w.write_to_vec().map_err(|e|e.to_string())?
    };
    if bytes.len()>32*1024*1024 { return Err("output limit".into()); }
    Ok((bytes,notes))
}
#[cfg(target_arch="wasm32")]
#[wasm_bindgen::prelude::wasm_bindgen]
pub fn browser_convert(mode: &str, input: &[u8]) -> Result<Vec<u8>, wasm_bindgen::JsValue> {
    convert(mode,input).map(|(bytes,_)|bytes).map_err(|e|wasm_bindgen::JsValue::from_str(&e))
}
