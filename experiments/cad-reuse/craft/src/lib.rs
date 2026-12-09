// SPDX-License-Identifier: GPL-3.0-or-later
use craft_dxf::{Tag, Value};
const INPUT: usize = 2 * 1024 * 1024;
const OUTPUT: usize = 8 * 1024 * 1024;
const TAGS: usize = 200_000;
const BINARY: &[u8] = b"AutoCAD Binary DXF\r\n\x1a\0";
const BINARY_EOF: &[u8] = b"\0\0EOF\0";

// The upstream reader stops at EOF, so check the raw envelope first.
// Conservative binary guard: reject an embedded EOF byte signature as ambiguous.
fn raw_envelope(input: &[u8]) -> Result<(), String> {
    if let Some(body) = input.strip_prefix(BINARY) {
        if !body.ends_with(BINARY_EOF) ||
            body.windows(BINARY_EOF.len()).filter(|w| *w == BINARY_EOF).count() != 1 {
            return Err("INVALID_EOF".into());
        }
    } else {
        if input.iter().any(|b| *b > 127 || (*b < 32 && !matches!(*b, 9|10|13))) {
            return Err("ASCII_ONLY".into());
        }
        let text = std::str::from_utf8(input).map_err(|_| "ASCII_ONLY")?;
        let mut lines = text.lines();
        let mut eof = false;
        while let Some(code) = lines.next() {
            let code: i32 = code.trim().parse().map_err(|_| "INVALID_GROUP_CODE")?;
            if !(0..=1071).contains(&code) { return Err("INVALID_GROUP_CODE".into()); }
            let value = lines.next().ok_or("INVALID_GROUP_PAIRS")?;
            if code == 0 && value.trim() == "EOF" {
                if lines.next().is_some() { return Err("INVALID_EOF".into()); }
                eof = true;
                break;
            }
        }
        if !eof { return Err("INVALID_EOF".into()); }
    }
    Ok(())
}
fn is(t: &Tag, code: i32, value: &str) -> bool {
    t.code == code && matches!(&t.value, Value::Str(s) if s.trim() == value)
}
fn envelope(tags: &[Tag]) -> Result<String, String> {
    if tags.iter().any(|t| t.is_invalid() || !(0..=1071).contains(&t.code)) {
        return Err("INVALID_GROUP_VALUE".into());
    }
    let mut sections = std::collections::BTreeSet::new();
    let mut revision = None;
    let mut i = 0;
    while i < tags.len() && !is(&tags[i], 0, "EOF") {
        if tags[i].code == 999 { i += 1; continue; }
        if !is(&tags[i], 0, "SECTION") { return Err("INVALID_SECTION".into()); }
        i += 1;
        let name = tags.get(i).filter(|t| t.code == 2).ok_or("INVALID_SECTION")?.str();
        if !sections.insert(name.clone()) || sections.len() > 64 { return Err("INVALID_SECTION".into()); }
        i += 1;
        while i < tags.len() && !is(&tags[i], 0, "ENDSEC") {
            if is(&tags[i], 0, "EOF") || is(&tags[i], 0, "SECTION") { return Err("INVALID_SECTION".into()); }
            if name == "HEADER" && is(&tags[i], 9, "$ACADVER") {
                if revision.is_some() { return Err("INVALID_HEADER".into()); }
                revision = Some(tags.get(i+1).filter(|t| t.code == 1).ok_or("INVALID_HEADER")?.str());
            }
            i += 1;
        }
        if i == tags.len() { return Err("INVALID_SECTION".into()); }
        i += 1;
    }
    if i + 1 != tags.len() || !is(&tags[i], 0, "EOF") || !sections.contains("ENTITIES") {
        return Err("INVALID_EOF".into());
    }
    let revision = revision.ok_or("INVALID_HEADER")?;
    if !matches!(revision.as_str(), "AC1015"|"AC1018"|"AC1021"|"AC1024"|"AC1027"|"AC1032") {
        return Err("VERSION_UNSUPPORTED".into());
    }
    Ok(revision)
}
pub fn rewrite(mode: &str, input: &[u8]) -> Result<(Vec<u8>, usize, String), String> {
    if input.is_empty() || input.len() > INPUT { return Err("INPUT_SIZE".into()); }
    raw_envelope(input)?;
    let tags = craft_dxf::parse_with_limit(input, TAGS).map_err(|e| match e {
        craft_dxf::DxfError::TooLarge {..} | craft_dxf::DxfError::OutOfMemory {..} => "GROUP_LIMIT",
        _ => "INVALID_DXF",
    })?;
    let revision = envelope(&tags)?;
    if input.starts_with(BINARY) {
        // Binary parser normalizes booleans and stops at EOF. Requiring the
        // canonical byte representation prevents accepting hidden/trailing bytes,
        // invalid bool values, or other source-byte normalization in this scope.
        if craft_dxf::write_binary(&tags, false).map_err(|_| "INVALID_GROUP_VALUE")? != input {
            return Err("BINARY_NONCANONICAL".into());
        }
    } else {
        let text = std::str::from_utf8(input).map_err(|_| "ASCII_ONLY")?;
        let mut lines = text.lines();
        for t in &tags {
            let code = lines.next().ok_or("INVALID_GROUP_PAIRS")?;
            let value = lines.next().ok_or("INVALID_GROUP_PAIRS")?;
            if code.trim().parse::<i32>().ok() != Some(t.code) { return Err("TAG_READBACK".into()); }
            // The upstream permissive integer, bool and hex decoder can
            // normalize invalid spellings. Do not silently accept them.
            let ok = match &t.value {
                Value::Int(i) => value.trim().parse::<i64>().ok() == Some(*i),
                Value::Bool(b) => value.trim() == if *b {"1"} else {"0"},
                Value::Hex(h) => value.trim().len()%2==0 && value.trim().bytes().all(|x|x.is_ascii_hexdigit()) && value.trim().eq_ignore_ascii_case(h),
                Value::Str(s) => value == s,
                Value::Real(f) => value.trim().parse::<f64>().is_ok_and(|n|n.is_finite()&&n.to_bits()==f.to_bits()),
                Value::Invalid(_) => false,
            };
            if !ok { return Err("INVALID_GROUP_VALUE".into()); }
        }
        if lines.next().is_some() { return Err("INVALID_EOF".into()); }
    }
    // Restrict the initial Lab scope to ASCII text even for binary input; avoid
    // silently normalizing legacy codepages and undecodable strings.
    if tags.iter().any(|t| matches!(&t.value, Value::Str(s) if !s.is_ascii() || s.contains('\u{fffd}'))) {
        return Err("TEXT_ENCODING_UNSUPPORTED".into());
    }
    let bytes = match mode {
        "ascii" => craft_dxf::write_ascii(&tags).into_bytes(),
        "binary" => craft_dxf::write_binary(&tags, false).map_err(|_| "INVALID_GROUP_VALUE")?,
        _ => return Err("MODE_UNSUPPORTED".into()),
    };
    if bytes.len() > OUTPUT { return Err("OUTPUT_SIZE".into()); }
    raw_envelope(&bytes)?;
    let readback = craft_dxf::parse_with_limit(&bytes, TAGS).map_err(|_| "TAG_READBACK")?;
    if readback != tags { return Err("TAG_READBACK".into()); }
    Ok((bytes, tags.len(), revision))
}
#[cfg(target_arch="wasm32")]
use wasm_bindgen::prelude::*;
#[cfg(target_arch="wasm32")]
#[wasm_bindgen]
pub struct Rewrite { bytes: Vec<u8>, tags: usize, revision: String }
#[cfg(target_arch="wasm32")]
#[wasm_bindgen]
impl Rewrite {
    pub fn take_bytes(&mut self) -> Vec<u8> { std::mem::take(&mut self.bytes) }
    pub fn tag_count(&self) -> usize { self.tags }
    pub fn revision(&self) -> String { self.revision.clone() }
}
#[cfg(target_arch="wasm32")]
#[wasm_bindgen]
pub fn browser_rewrite(mode: &str, input: &[u8]) -> Result<Rewrite, JsValue> {
    rewrite(mode,input).map(|(bytes,tags,revision)| Rewrite{bytes,tags,revision}).map_err(|e| JsValue::from_str(&e))
}
