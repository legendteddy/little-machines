"""Exercise browser file input, downloads, validation and queue isolation under strict CSP."""
import argparse
import hashlib
import io
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread

import ezdxf
from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parent.parent
PATHS = {
    '/': ('converter-ui/index.html', 'text/html'),
    '/style.css': ('converter-ui/style.css', 'text/css'),
    '/app.mjs': ('converter-ui/app.mjs', 'text/javascript'),
    '/operations.mjs': ('converter-ui/operations.mjs', 'text/javascript'),
    '/svg-output.mjs': ('converter-ui/svg-output.mjs', 'text/javascript'),
    '/dxf-inspect.mjs': ('converter-ui/dxf-inspect.mjs', 'text/javascript'),
    '/qa-q03/build-identity.mjs': ('converter-ui/qa-q03/build-identity.mjs', 'text/javascript'),
    '/cad-reuse/hybrid.mjs': ('cad-reuse/hybrid.mjs', 'text/javascript'),
    '/worker.mjs': ('converter-ui/worker.mjs', 'text/javascript'),
    '/dxf-svg/dxf-svg.mjs': ('dxf-svg/dxf-svg.mjs', 'text/javascript'),
    '/svg-dxf/svg-dxf.mjs': ('svg-dxf/svg-dxf.mjs', 'text/javascript'),
}
CSP = (
    "default-src 'none'; script-src 'self'; style-src 'self'; worker-src 'self'; "
    "img-src blob:; connect-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'"
)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.server.requests.append(self.path)
        if self.path not in PATHS:
            self.send_error(404)
            return
        path, mime = PATHS[self.path]
        self.send_response(200)
        self.send_header('Content-Type', mime)
        self.send_header('Content-Security-Policy', CSP)
        self.end_headers()
        self.wfile.write((ROOT / path).read_bytes())

    def log_message(self, *args):
        pass


def upload(name, data):
    return {'name': name, 'mimeType': 'application/octet-stream', 'buffer': data}


def test(page, directory):
    doc = ezdxf.new('R2013')
    doc.units = 4
    doc.modelspace().add_circle((25, 30), 5)
    source = directory / 'fixture.dxf'
    doc.saveas(source)
    dxf = source.read_bytes()

    def row(index):
        return page.get_by_role('list', name='Conversion queue').get_by_role('listitem').nth(index)

    def choose(index, target):
        row(index).get_by_role('combobox').select_option(target)

    def download(selector, filename):
        with page.expect_download() as info:
            page.locator(selector).click()
        target = directory / filename
        info.value.save_as(target)
        return target.read_bytes()

    # Safe routing is a behavioural gate, not a dependency on heading copy.
    expect(page.get_by_label('Choose laboratory targets manually')).not_to_be_checked()
    expect(page.locator('#convert')).to_be_disabled()
    page.locator('#source').set_input_files(upload('drawing.txt', dxf))
    expect(row(0)).to_contain_text('DXF detected')
    expect(row(0).get_by_role('combobox')).to_be_disabled()
    expect(page.locator('#convert')).to_be_disabled()
    page.get_by_label('Choose laboratory targets manually').check()
    choose(0, 'dxf-svg')
    expect(page.locator('#loss')).to_contain_text('Layers')
    page.get_by_label('Include SHA-256').check()
    page.locator('#convert').click()
    expect(page.locator('#result')).to_be_visible()
    expect(page.locator('#preview')).to_be_visible()
    page.locator('#preview').evaluate('(img) => img.decode()')
    svg = download('#download', 'out.svg')
    report = json.loads(download('#report', 'report.json'))
    assert b'<circle cx="25" cy="-30" r="5"/>' in svg
    assert report['schemaVersion'] == 3 and report['operationSchemaVersion'] == 2
    assert report['validation']['status'] == 'unverified'
    assert len(report['validation']['checks']) == 1 and report['loss'] == 'lossy'
    assert report['input']['sha256'] == hashlib.sha256(dxf).hexdigest()
    assert report['output']['sha256'] == hashlib.sha256(svg).hexdigest()
    choose(0, 'dxf-inspect')
    page.locator('#convert').click()
    expect(page.locator('#result')).to_be_visible()
    expect(page.locator('#drawing')).to_be_hidden()
    expect(page.locator('#bounds')).to_contain_text('CIRCLE: 1')
    inspected = json.loads(download('#download', 'inspect.json'))
    assert inspected['version'] == doc.dxfversion and inspected['units'] == 'mm'
    assert inspected['entityCounts'] == {'CIRCLE': 1} and inspected['status'] == 'unverified'
    page.locator('#source').set_input_files(upload('replacement.dwg', b'AC1015'))
    expect(row(0)).to_contain_text('DWG detected')
    expect(page.locator('#result')).to_be_hidden()
    assert page.locator('#download').get_attribute('href') is None
    row(0).get_by_role('button', name='Remove replacement.dwg').click()
    print('PASS Quick Convert, content detection, explicit Lab route, preview, download and checksum')

    page.get_by_role('button', name='Batch workspace').click()
    page.get_by_label('Include SHA-256').uncheck()
    page.locator('#source').set_input_files([
        upload('unsafe.svg', b'<svg onload="alert(1)"></svg>'),
        upload('other.svg', b'AC1015'),
        upload('second.dat', svg),
        upload('third.dxf', dxf),
    ])
    expect(row(1)).to_contain_text('DWG detected')
    expect(row(1)).to_contain_text('No available route')
    expect(row(1).get_by_role('combobox')).to_have_count(0)
    choose(0, 'svg-dxf')
    choose(2, 'svg-dxf')
    choose(3, 'dxf-svg')

    # Cancel before the first file can be read. One click cancels the active and queued jobs.
    page.evaluate("() => { document.querySelector('#convert').click(); document.querySelector('#cancel').click(); }")
    expect(row(0)).to_contain_text('Queue cancelled')
    expect(row(2)).to_contain_text('Cancelled before processing')
    expect(row(3)).to_contain_text('Cancelled before processing')
    row(0).get_by_role('button', name='Retry unsafe.svg').click()
    row(2).get_by_role('button', name='Retry second.dat').click()
    row(3).get_by_role('button', name='Retry third.dxf').click()
    expect(row(0)).to_contain_text('Input could not be converted')
    expect(row(2)).to_contain_text('Conversion complete')
    expect(row(3)).to_contain_text('Conversion complete')
    row(0).get_by_role('button', name='unsafe.svg', exact=True).click()
    expect(page.locator('#result')).to_be_hidden()
    assert page.locator('#download').get_attribute('href') is None
    failed = json.loads(download('#failure-report', 'failure.json'))
    assert failed['schemaVersion'] == 3
    assert failed['outcome'] == 'failure' and failed['output'] is None and failed['error']['code'] == 'UNSUPPORTED_ATTRIBUTE', failed
    row(2).get_by_role('button', name='second.dat', exact=True).click()
    expect(page.locator('#bounds')).to_contain_text('1 entity')
    expect(page.locator('#preview')).to_be_visible()
    page.locator('#preview').evaluate('(img) => img.decode()')
    result = download('#download', 'out.dxf')
    document = ezdxf.read(io.StringIO(result.decode()))
    audit = document.audit()
    circle, = document.modelspace()
    assert not audit.errors and not audit.fixes
    assert circle.dxf.radius == 5 and document.units == 4
    report = json.loads(download('#report', 'dxf-report.json'))
    assert 'sha256' not in report['input'] and 'sha256' not in report['output']
    assert len(report['validation']['checks']) == 2 and report['loss'] == 'reconstructive'
    print('PASS mixed batch, queue cancellation, retry, unsafe input rejection, DXF preview and independent audit')

    page.locator('#source').set_input_files([upload(f'large-{i}.dxf', dxf) for i in range(13)])
    assert page.get_by_role('list', name='Conversion queue').get_by_role('listitem').count() == 12
    expect(page.locator('#intake-note')).to_contain_text('capacity reached')
    for _ in range(12):
        row(0).get_by_role('button', name='Remove', exact=False).click()
    page.locator('#source').set_input_files(upload('oversized.dxf', b'0' * (2 * 1024 * 1024 + 1)))
    expect(page.locator('#intake-note')).to_contain_text('2 MiB')
    expect(page.locator('#convert')).to_be_disabled()
    print('PASS file count and per-file bounds')

    page.set_viewport_size({'width': 360, 'height': 800})
    page.locator('#source').set_input_files(upload('mobile.svg', svg))
    choose(0, 'svg-dxf')
    row(0).get_by_role('button', name='mobile.svg', exact=True).focus()
    expect(row(0).get_by_role('button', name='mobile.svg', exact=True)).to_be_focused()
    page.keyboard.press('Tab')
    expect(row(0).get_by_role('combobox')).to_be_focused()
    overflow = page.evaluate("""() => {
        if (document.documentElement.scrollWidth <= window.innerWidth) return [];
        return [document.documentElement.scrollWidth, ...Array.from(document.querySelectorAll('body *'), element => [element.id || element.tagName, element.getBoundingClientRect().right])
            .filter(([, right]) => right > window.innerWidth)];
    }""")
    assert not overflow, overflow
    print('PASS mobile reflow and keyboard access')


def test_timeout(context, origin, dxf):
    page = context.new_page()
    page.add_init_script("""(() => {
        const startTimer = window.setTimeout.bind(window);
        window.fastTimeout = true;
        window.setTimeout = (fn, delay, ...args) => startTimer(fn, delay === 15000 && window.fastTimeout ? 300 : delay, ...args);
        const send = Worker.prototype.postMessage;
        let stall = true;
        Worker.prototype.postMessage = function (...args) {
            if (!stall) return send.apply(this, args);
            stall = false;
        };
        const stop = Worker.prototype.terminate;
        Worker.prototype.terminate = function () {
            window.terminated = (window.terminated || 0) + 1;
            stop.call(this);
        };
    })();""")
    page.goto(origin)
    page.locator('#source').set_input_files(upload('timeout.dxf', dxf))
    page.get_by_label('Choose laboratory targets manually').check()
    page.get_by_role('combobox').select_option('dxf-svg')
    page.locator('#convert').click()
    expect(page.locator('#status')).to_contain_text('timed out')
    assert page.evaluate('() => window.terminated') == 1
    expect(page.locator('#result')).to_be_hidden()
    expect(page.locator('#failure-report')).to_be_visible()
    assert page.locator('#download').get_attribute('href') is None
    # Restore full timeout for the recovery job.
    page.evaluate("() => { window.fastTimeout = false; }")
    page.get_by_role('button', name='Retry timeout.dxf').click()
    expect(page.locator('#result')).to_be_visible()
    expect(page.locator('#failure-report')).to_be_hidden()
    page.close()
    print('PASS simulated worker stall, timeout termination and fresh-worker retry')



def test_inflight_cancel(context, origin, dxf):
    page = context.new_page()
    page.add_init_script("""(() => {
        const send=Worker.prototype.postMessage;
        const stop=Worker.prototype.terminate;
        let first=true;
        Worker.prototype.postMessage=function(...args){
            if(!first)return send.apply(this,args);
            first=false;
            window.oldWorkerHandler=this.onmessage;
            document.documentElement.dataset.sent='yes';
            // Simulated stall at attempted dispatch; no claim of mid-parser interruption.
        };
        Worker.prototype.terminate=function(){
            window.terminated=(window.terminated||0)+1;stop.call(this);
        };
    })();""")
    page.goto(origin)
    page.locator('#source').set_input_files(upload('cancel.dxf',dxf))
    page.get_by_label('Choose laboratory targets manually').check()
    page.get_by_role('combobox').select_option('dxf-svg')
    page.locator('#convert').click()
    expect(page.locator('html')).to_have_attribute('data-sent','yes')
    page.locator('#cancel').click()
    assert page.evaluate('() => window.terminated')==1
    expect(page.locator('#failure-report')).to_be_visible()
    expect(page.locator('#result')).to_be_hidden()
    assert page.locator('#download').get_attribute('href') is None
    page.get_by_role('button',name='Retry cancel.dxf').click()
    expect(page.locator('#result')).to_be_visible()
    href=page.locator('#download').get_attribute('href')
    # A stale callback from the cancelled worker must not overwrite a fresh result.
    page.evaluate("() => window.oldWorkerHandler({data:{result:{}}})")
    expect(page.locator('#result')).to_be_visible()
    expect(page.locator('#failure-report')).to_be_hidden()
    expect(page.locator('#download')).to_have_attribute('href',href)
    page.close()
    print('PASS worker cancellation at simulated dispatch stall, termination, stale callback rejection and retry')

def main(selection):
    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    server.requests = []
    Thread(target=server.serve_forever, daemon=True).start()
    try:
        with TemporaryDirectory() as temp, sync_playwright() as playwright:
            engine = getattr(playwright, selection) if selection in ('firefox', 'webkit') else playwright.chromium
            browser = engine.launch(**({'channel': selection} if selection in ('chrome', 'msedge') else {}))
            context = browser.new_context(accept_downloads=True, service_workers='block')
            origin = f'http://127.0.0.1:{server.server_port}'
            external, unexpected, errors = [], [], []

            def route(request_route):
                request = request_route.request
                if request.url.startswith('blob:' + origin + '/'):
                    request_route.continue_()
                elif not request.url.startswith(origin + '/'):
                    external.append(request.url)
                    request_route.abort()
                elif request.method != 'GET' or request.post_data:
                    unexpected.append((request.method, request.url))
                    request_route.abort()
                else:
                    request_route.continue_()

            context.route('**/*', route)
            page = context.new_page()
            page.on('pageerror', lambda error: errors.append(str(error)))
            page.goto(origin)
            directory = Path(temp)
            test(page, directory)
            test_timeout(context, origin, (directory / 'fixture.dxf').read_bytes())
            test_inflight_cancel(context, origin, (directory / 'fixture.dxf').read_bytes())
            assert not external and not unexpected and not errors, (external, unexpected, errors)
            assert all(path in PATHS or path == '/favicon.ico' for path in server.requests), server.requests
            print('PASS restricted network and worker assets', selection, browser.version)
            browser.close()
    finally:
        server.shutdown()
        server.server_close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--browser', choices=['chromium', 'chrome', 'msedge', 'firefox', 'webkit'], default='chromium')
    main(parser.parse_args().browser)
