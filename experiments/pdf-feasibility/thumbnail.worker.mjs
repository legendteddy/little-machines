// SPDX-License-Identifier: GPL-3.0-or-later
// Runs only on a one-page, normalized derivative from the bounded QPDF worker.
import {getDocument, AnnotationMode} from './pdf.min.mjs';
import {WorkerMessageHandler} from './pdf.worker.min.mjs';
globalThis.pdfjsWorker = {WorkerMessageHandler};
const outstanding = new Map();
let allocated = 0;
function admit(width,height) {
  if (!Number.isSafeInteger(width) || !Number.isSafeInteger(height) || width < 1 ||
      height < 1 || width > 1200 || height > 1200 || width * height > 1_000_000) {
    throw Error('Preview exceeds the surface limit.');
  }
  return width * height;
}
class LocalCanvas {
  getNoAlphaContext(canvas) { return canvas.getContext('2d',{alpha:false}); }
  create(width,height) {
    const area = admit(width,height);
    if (allocated + area > 2_000_000) throw Error('Preview exceeds the surface budget.');
    const canvas = new OffscreenCanvas(width,height);
    const target = {canvas, context:canvas.getContext('2d')};
    allocated += area;
    outstanding.set(target,area);
    return target;
  }
  reset(target,width,height) {
    const old = outstanding.get(target), area = admit(width,height);
    if (old === undefined || allocated - old + area > 2_000_000) throw Error('Preview exceeds the surface budget.');
    target.canvas.width = width;
    target.canvas.height = height;
    allocated += area - old;
    outstanding.set(target,area);
  }
  destroy(target) {
    const old = outstanding.get(target);
    if (old === undefined) return;
    target.canvas.width = target.canvas.height = 0;
    target.canvas = target.context = null;
    allocated -= old;
    outstanding.delete(target);
  }
}

let started = false;
self.addEventListener('message', async ({data}) => {
  if (data?.type !== 'render' || started) return;
  started = true;
  try {
    const {bytes} = data;
    if (!(bytes instanceof ArrayBuffer) || bytes.byteLength < 1 || bytes.byteLength > 2 * 1024 * 1024 ||
        typeof OffscreenCanvas !== 'function') throw Error('Preview is unavailable.');
    const task = getDocument({
      data:new Uint8Array(bytes), useWorkerFetch:false, CanvasFactory:LocalCanvas,
      disableFontFace:true, useSystemFonts:false, useWasm:false, stopAtErrors:true,
      maxImageSize:1_000_000, canvasMaxAreaInBytes:4 * 1024 * 1024, disableAutoFetch:true,
      isEvalSupported:false, enableXfa:false, isImageDecoderSupported:false
    });
    try {
      const document = await task.promise;
      if (document.numPages !== 1) throw Error('More than one preview page.');
      const page = await document.getPage(1);
      const native = page.getViewport({scale:1});
      const view = page.getViewport({scale:Math.min(1,360 / Math.max(native.width,native.height))});
      const canvas = new OffscreenCanvas(Math.ceil(view.width),Math.ceil(view.height));
      await page.render({canvas,viewport:view,annotationMode:AnnotationMode.DISABLE}).promise;
      const png = await canvas.convertToBlob({type:'image/png'});
      self.postMessage({type:'thumbnail',png});
    } finally {
      await task.destroy();
      const factory = new LocalCanvas();
      for (const surface of outstanding.keys()) factory.destroy(surface);
    }
  } catch {
    self.postMessage({type:'thumbnail',error:true});
  } finally {
    self.close();
  }
});
