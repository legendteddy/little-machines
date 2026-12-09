/* SPDX-License-Identifier: GPL-3.0-or-later
 * Experimental fixed-path bridge; no Embind or runtime JavaScript generation.
 * Uses LibreDWG public read/free and internal DXF writer APIs.
 * The caller must isolate each job and independently validate its output.
 */
#include <stdio.h>
#include <string.h>
#include <unistd.h>
#include <emscripten/emscripten.h>
#include "dwg.h"
#include "bits.h"
#include "out_dxf.h"

EMSCRIPTEN_KEEPALIVE
int lm_dwg_to_dxf(void) {
    Dwg_Data dwg = {0};
    Bit_Chain dat = {0};
    /* Fixed paths inside an isolated in-memory filesystem only. */
    if (access("/output.dxf", F_OK) == 0) return DWG_ERR_IOERROR;
    int read_error = dwg_read_file("/input.dwg", &dwg);
    if (read_error != 0) {
        dwg_free(&dwg);
        return read_error;
    }
    dat.version = dwg.header.version;
    dat.from_version = dwg.header.from_version;
    dat.fh = fopen("/output.dxf", "wb");
    if (!dat.fh) {
        dwg_free(&dwg);
        return DWG_ERR_IOERROR;
    }
    int error = dwg_write_dxf(&dat, &dwg);
    if (fclose(dat.fh) != 0) error |= DWG_ERR_IOERROR;
    dwg_free(&dwg);
    if (error != 0) unlink("/output.dxf");
    return error;
}

/* Separate experimental reverse operation: R2000 only. */
EMSCRIPTEN_KEEPALIVE
int lm_dxf_to_dwg(void) {
    Dwg_Data dwg = {0};
    if (access("/output.dwg", F_OK) == 0) return DWG_ERR_IOERROR;
    dwg.header.version = R_2000;
    int error = dxf_read_file("/input.dxf", &dwg);
    if (error != 0) {
        dwg_free(&dwg);
        return error;
    }
    /* The importer can retain the requested target in version.
       Check from_version for the actual source revision. */
    if (dwg.header.from_version != R_2000 || dwg.header.version != R_2000) {
        dwg_free(&dwg);
        return DWG_ERR_NOTYETSUPPORTED;
    }
    error = dwg_write_file("/output.dwg", &dwg);
    dwg_free(&dwg);
    if (error != 0) unlink("/output.dwg");
    return error;
}
