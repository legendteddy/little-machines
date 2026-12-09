// SPDX-License-Identifier: GPL-3.0-or-later
use std::{env,fs,io::Write};
fn main()->Result<(),Box<dyn std::error::Error>> {
    let a:Vec<String>=env::args().collect();
    if a.len()!=4{return Err("mode input output".into())}
    if fs::metadata(&a[2])?.len()>16*1024*1024{return Err("input limit".into())}
    let (bytes,notes,summary)=lm_acadrust_probe::convert(&a[1],&fs::read(&a[2])?)?;
    println!("{}",summary);
    fs::OpenOptions::new().write(true).create_new(true).open(&a[3])?.write_all(&bytes)?;
    fs::OpenOptions::new().write(true).create_new(true).open(format!("{}.notes.txt",&a[3]))?.write_all(notes.as_bytes())?;
    println!("generated {} bytes",bytes.len());
    Ok(())
}
