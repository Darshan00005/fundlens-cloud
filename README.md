# FundLens AI | Private research preview

**Private AMFI build** opens the actual ten-scheme NAV simulation. It includes only amfi/nav.parquet, amfi/proxy.parquet and amfi/sources.json beyond the standard file list. The comparator is the Axis index fund NAV. Source records link to 13 AMFI monthly reports. No AMC holdings or index levels are provided. Fund allocations, performance, risk and fund shocks use the real scheme list. Switch to illustrative baskets to explore example stock overlap. Use the research PC for actual holdings. Keep the repository and app private. Authorization for this private build does not clear public distribution.

**Standard ZIP** — code-only preview. The default opens Overview with seven interactive views. Four example baskets use X, Y and Z from overlap exercises. Group, size and geography are illustrative. Performance starts flat and compounds the selected change over 2001 weekdays with a multiplicative midyear shock. The model calendar has no historical prices. Copilot runs offline. Downloaded demo reports describe the assumptions. Production publication remains blocked by the source review gate. No dataset, key or paid service is needed to open the preview.

## Open the real data on the research PC

Start FundLens.cmd from the original Windows project if the local server is stopped. The sidebar link opens http://127.0.0.1:8501/ in a separate tab on the computer running the browser. Use it only on the research PC with FundLens running on that port. It sends no datasets to the cloud and gives other viewers no access to this PC. The launcher is local only.

## Prepare a clean private repository

Do not push the development repository, even to a private remote. It tracks original workbooks in Git history. Do not fork it or reuse its remote. The following commands are for the owner after approving the archive contents. Use GitHub CLI and Git in PowerShell from the development root. The ZIP includes this guide as README.md.

```powershell
$zip = (Resolve-Path .audit/fundlens-community-cloud.zip).Path
Get-FileHash -LiteralPath $zip -Algorithm SHA256
$dest = Join-Path $HOME "FundLens-Cloud-Private"
if (Test-Path -LiteralPath $dest) { throw "Choose a fresh empty destination" }
Expand-Archive -LiteralPath $zip -DestinationPath $dest
Set-Location -LiteralPath $dest
git init -b main
git add -- .gitignore .gitattributes .streamlit/config.toml README.md streamlit_app.py app.py requirements.txt preview_hashes.json docs/methodology.md src/__init__.py src/demo.py src/exposure.py src/market.py src/normalizer.py src/performance.py src/research.py src/schema_detector.py src/source_registry.py
git diff --cached --name-only
git diff --cached --check
git status --short
```

Expect 18 files. Inspect the staged diff. Stop for any workbook, dataset, secret, environment file, local report, private key or unexpected path. Do not use a blanket add. After approval, run

```powershell
git commit -m "Prepare private FundLens interactive preview"
gh auth login --web --hostname github.com
$owner = gh api user --jq .login
if (-not $owner) { throw "GitHub sign-in required" }
$repo = "$owner/fundlens-cloud-private"
gh repo create $repo --private --source=. --remote=origin
if ($LASTEXITCODE -ne 0) { throw "Repository creation failed" }
if ((gh repo view $repo --json visibility --jq .visibility) -ne "PRIVATE") { throw "Stop and check repository visibility" }
git remote -v
```

Confirm origin is the newly created private repository under the intended owner. Only then run `git push -u origin main`. Skip login if already authenticated with the correct account. Never put a token in a URL. These commands are instructions only. The packaging process creates no commit or remote.

## Deploy privately on Community Cloud

1. Visit [Community Cloud](https://share.streamlit.io/). Sign in and [connect GitHub](https://docs.streamlit.io/deploy/streamlit-community-cloud/get-started/connect-your-github-account). Review permissions for private repositories. Use an account with repository administration access.
2. Check the workspace's private app slot. [Streamlit permits one private app](https://docs.streamlit.io/deploy/streamlit-community-cloud/share-your-app) per workspace. If occupied, stop. Do not change any other app's visibility.
3. Choose **Create app** and **Yup, I have an app**. Select the new private repository, branch **main**, and entry point **streamlit_app.py**. Under **Advanced settings**, choose **Python 3.12**. Leave secrets empty. No OpenAI key is needed. See [deployment instructions](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy).
4. Deploy only from the private repository. Apps from private repositories default to private. Immediately check **Share** and confirm **Only specific people can view this app**. Do not invite viewers. In a signed-out browser, confirm the dashboard is inaccessible. The preview label itself provides no access control.
5. Expect **PRIVATE RESEARCH PREVIEW** and **Interactive demo** with seven sidebar views. Check build logs for dependency errors. Pause if privacy or repository ownership is uncertain. Never switch to public to resolve a quota or build problem.

## Runtime and data inventory

Community Cloud uses [Debian Linux and root dependency files](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/app-dependencies). Keep the working directory at repository root. This bundle uses a single requirements.txt with Python 3.12 Linux wheel hashes. No Docker, packages.txt, browser automation, ingestion scripts or API client is required. For a local Linux check use a fresh Python 3.12 virtual environment, `python -m pip install --require-hashes -r requirements.txt`, then `python -m streamlit run streamlit_app.py --server.address=127.0.0.1`.

| Mode | Required paths in addition to packaged code |
|---|---|
| amfi (private build default) | Two NAV files and provenance records under amfi/ with digest checks. |
| demo (standard ZIP default, also accepts legacy methodology) | None. docs/methodology.md, .streamlit/config.toml and preview_hashes.json are included. |
| holdings | config/archive_checks.json, config/direct_growth.csv and all five files in .audit/rc (dataset_manifest.json, holdings.csv, holdings.parquet, fund_summary.csv, fund_summary.parquet) |
| research | All holdings files and data/external/derived (sources.json, caps.parquet, schemes.parquet, nav.parquet, proxy.parquet) |

**The AMFI-only build relies on the project owner's stated authorization for private use.** Keep holdings and research modes local until the applicable AMC, AMFI, index and other rights holders permit cloud storage, processing and display to the intended audience. [AMFI terms](https://www.amfiindia.com/terms-of-use) limit permission to personal and non-commercial use. [NSE Indices](https://www.niftyindices.com/disclaimer) specifies licensing for index data. No blanket redistribution authorization was found for the original AMC files. A private GitHub repository still transfers material to another provider. Do not upload the datasets, original workbooks, historical Git tree, return extract, analyst report or evidence archive. The separate local config/benchmark.json is excluded in all cloud modes. The optional market bundle uses an explicitly labelled fund NAV comparator.

Only after a separate rights review and owner approval for the exact files and audience, provision the reviewed inputs by an approved mechanism. The ZIP deliberately ignores these data paths. No ingestion or automatic retrieval happens at startup. Select the corresponding mode with the top-level setting `FUNDLENS_PREVIEW_MODE = "holdings"` or `FUNDLENS_PREVIEW_MODE = "research"` in the private app's settings and reboot. Do not put datasets into secrets. Missing or changed files block the configured financial mode. Never edit hashes to silence a mismatch. The digest list identifies the reviewed local snapshot, not a reviewer signature. New files require a fresh local review and rebuild. Keep the paid routing flag and credentials unset. Production publication still requires the separate existing publisher gates and reviewer evidence.
