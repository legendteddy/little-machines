# SPDX-License-Identifier: GPL-3.0-or-later
"""Deploy a verified, licence-complete static candidate to the existing Pages project."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
from urllib.request import Request,urlopen
from urllib.error import HTTPError,URLError

HOST="little-machines-651.pages.dev"
def main(site,wrangler):
    token=os.environ.get("CLOUDFLARE_API_TOKEN","")
    account=os.environ.get("CLOUDFLARE_ACCOUNT_ID","")
    if not token or not re.fullmatch(r"[a-f0-9]{32}",account):
        raise SystemExit("Protected Cloudflare environment secrets missing or invalid. No upload attempted.")
    assert not (site/"NOT-FOR-DEPLOYMENT.txt").exists(),"Lab-only build cannot be published"
    if (site/"converter/pdf-pages/index.html").is_file():
        assert os.environ.get("LM_DEPLOY_PDF")=="true","PDF release requires explicit approval"
        assert (site/"licenses/pdf-release-manifest.json").is_file(),"PDF requires exact source manifest"
    assert (site/"licenses/BUILD-SOURCE.txt").is_file() and (site/"licenses/THIRD-PARTY-NOTICES.txt").is_file()
    assert (site/"404.html").is_file() and (site/"_headers").is_file()
    sha=subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip()
    assert sha in (site/"licenses/BUILD-SOURCE.txt").read_text()
    # Identify the already-provisioned project by its exact assigned hostname. Never create
    # a replacement project, change DNS, or upload into an unrelated project.
    base="https://api.cloudflare.com/client/v4/accounts/"+account+"/pages/projects/"
    project=None
    for name in ("little-machines","little-machines-651"):
        try:
            with urlopen(Request(base+name,headers={"Authorization":"Bearer "+token}),timeout=20) as response:
                data=json.loads(response.read(2*1024*1024))
            if data.get("success") and data["result"].get("subdomain")==HOST:
                project=data["result"];break
        except HTTPError as e:
            if e.code==404:continue
            raise SystemExit("Cloudflare project access denied or unavailable; HTTP "+str(e.code)) from None
        except URLError:
            raise SystemExit("Cloudflare API unavailable; no upload attempted.") from None
    if not project or project.get("source") not in (None,{}):
        raise SystemExit("Existing Direct Upload project identity could not be verified; no upload attempted.")
    branch=project.get("production_branch")
    if not isinstance(branch,str) or not branch:
        raise SystemExit("Existing Pages project has no configured public branch; no upload attempted.")
    print("Verified existing Cloudflare Pages target:",HOST,flush=True)
    # The Pages production branch here only selects the allocated hostname; the
    # application's maturity remains explicitly development preview.
    env=dict(os.environ,CI="true",WRANGLER_SEND_METRICS="false")
    # Wrangler output may contain account metadata. Retain no raw CLI output or logs.
    with open(os.devnull,"wb") as sink:
        result=subprocess.run([str(wrangler),"pages","deploy",str(site),"--project-name",project["name"],
                               "--branch",branch,"--commit-hash",sha,"--commit-dirty=false"],
                              env=env,stdout=sink,stderr=sink,timeout=300)
    if result.returncode:raise SystemExit("Cloudflare Direct Upload failed; no verified live deployment.")
    print("Cloudflare Direct Upload completed for "+sha+"; live verification still required.",flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("site",type=Path);p.add_argument("wrangler",type=Path)
    a=p.parse_args();main(a.site.resolve(),a.wrangler.resolve())
