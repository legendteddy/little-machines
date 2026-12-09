// SPDX-License-Identifier: GPL-3.0-or-later
use std::{env,fs,io::Write};
fn main()->Result<(),Box<dyn std::error::Error>> {
    let a:Vec<String>=env::args().collect();
    if a.len()!=3{return Err("input output".into())}
    if fs::metadata(&a[1])?.len()>16*1024*1024{return Err("input limit".into())}
    let bytes=fs::read(&a[1])?;
    let tags=craft_dxf::parse_with_limit(&bytes,1_000_000)?;
    if tags.iter().any(|t|t.is_invalid()){return Err("invalid group value".into())}
    let output=craft_dxf::write_ascii(&tags);
    if output.len()>32*1024*1024{return Err("output limit".into())}
    let reparsed=craft_dxf::parse_with_limit(output.as_bytes(),1_000_000)?;
    println!("tags={} exact_tag_roundtrip={}",tags.len(), tags==reparsed);
    if tags!=reparsed{return Err("tag mismatch".into())}
    fs::OpenOptions::new().write(true).create_new(true).open(&a[2])?.write_all(output.as_bytes())?;
    Ok(())
}
