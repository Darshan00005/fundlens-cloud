# FundLens AI | Private research preview

**Full private research build** opens the same app.py as the local research PC with the ten funds, signed holdings, size classifications, NAV history and local calculations. The private preview banner remains. The Axis fund NAV comparator is included. Two Nifty 500 TRI factsheet returns appear for exact periods starting 31 December 2025 or 30 September 2026 and ending 30 November 2026. Daily risk comparisons use the fund NAV. The dashboard opens without a key. Only chat needs GEMINI_API_KEY in Streamlit Secrets. Chat uses Google Gemini 3.5 Flash-Lite only. Use a Free Tier project to avoid charges. Check the project tier in Google AI Studio before enabling chat. The full package selects research mode automatically. Leave the preview mode override unset. A missing or modified input locks the dashboard.

This build contains sensitive research files. Keep the GitHub repository and Streamlit app private. Confirm the app sharing setting is **Only specific people can view this app**. No public distribution or invitation is approved. Three source comparisons remain pending and eight validation warnings remain visible. Production release still requires the existing review process.

**Separate AMFI-only build** opens the actual ten-scheme NAV simulation. It includes only amfi/nav.parquet, amfi/proxy.parquet and amfi/sources.json beyond the standard file list. The comparator is the Axis index fund NAV. Source records link to 13 AMFI monthly reports. No AMC holdings or index levels are provided. Fund allocations, performance, risk and fund shocks use the real scheme list. Switch to illustrative baskets to explore example stock overlap. Use the research PC for actual holdings. Keep the repository and app private. Authorization for this private build does not clear public distribution.

**Standard ZIP** — code-only preview. The default opens Overview with five interactive views. Four example baskets use X, Y and Z from overlap exercises. Group, size and geography are illustrative. Performance starts flat and compounds the selected change over 2001 weekdays with a multiplicative midyear shock. The model calendar has no historical prices. Chat requires GEMINI_API_KEY in Streamlit secrets. Downloaded demo reports describe the assumptions. Production publication remains blocked by the source review gate. No dataset, key or paid service is needed to open the preview.

## Local alternative for the demo and AMFI-only builds

Start FundLens.cmd from the original Windows project if the local server is stopped. The sidebar link opens http://127.0.0.1:8501/ in a separate tab on the computer running the browser. Use it only on the research PC with FundLens running on that port. It sends no datasets to the cloud and gives other viewers no access to this PC. The launcher is local only.

## Prepare a clean private repository for the standard data-free ZIP

Do not push the development repository, even to a private remote. It tracks original workbooks in Git history. Do not fork it or reuse its remote. The following commands are for the owner after approving the archive contents. Use GitHub CLI and Git in PowerShell from the development root. The ZIP includes this guide as README.md.

```powershell
$zip = (Resolve-Path .audit/fundlens-community-cloud.zip).Path
Get-FileHash -LiteralPath $zip -Algorithm SHA256
$dest = Join-Path $HOME "FundLens-Cloud-Private"
if (Test-Path -LiteralPath $dest) { throw "Choose a fresh empty destination" }
Expand-Archive -LiteralPath $zip -DestinationPath $dest
Set-Location -LiteralPath $dest
git init -b main
git add -- .gitignore .gitattributes .streamlit/config.toml README.md streamlit_app.py app.py requirements.txt preview_hashes.json docs/methodology.md src/__init__.py src/demo.py src/copilot.py src/exposure.py src/market.py src/normalizer.py src/performance.py src/research.py src/schema_detector.py src/source_registry.py
git diff --cached --name-only
git diff --cached --check
git status --short
```

Expect 19 files. Inspect the staged diff. Stop for any workbook, dataset, secret, environment file, local report, private key or unexpected path. Do not use a blanket add. After approval, run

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
3. Choose **Create app** and **Yup, I have an app**. Select the new private repository, branch **main**, and entry point **streamlit_app.py**. Under **Advanced settings**, choose **Python 3.12**. For online chat, add GEMINI_API_KEY through Streamlit Secrets. Never include credentials in the ZIP. Without the key, only chat is unavailable. See [deployment instructions](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy).
4. Deploy only from the private repository. Apps from private repositories default to private. Immediately check **Share** and confirm **Only specific people can view this app**. Do not invite viewers. In a signed-out browser, confirm the dashboard is inaccessible. The preview label itself provides no access control.
5. Expect **PRIVATE RESEARCH PREVIEW** with five sidebar views and an Ask AI drawer. The standard ZIP shows **Interactive demo**. The full private build shows **Largest direct holdings**. Check build logs for dependency errors. Pause if privacy or repository ownership is uncertain. Never switch to public to resolve a quota or build problem.

## Runtime and data inventory

Community Cloud uses [Debian Linux and root dependency files](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/app-dependencies). Keep the working directory at repository root. This bundle uses a single requirements.txt with Python 3.12 Linux wheel hashes. No Docker, packages.txt, browser automation, ingestion scripts or API client is required. For a local Linux check use a fresh Python 3.12 virtual environment, `python -m pip install --require-hashes -r requirements.txt`, then `python -m streamlit run streamlit_app.py --server.address=127.0.0.1`.

| Mode | Required paths in addition to packaged code |
|---|---|
| amfi (NAV-only build default) | Two NAV files and provenance records under amfi/ with digest checks. |
| demo (standard ZIP default, also accepts legacy methodology) | None. docs/methodology.md, .streamlit/config.toml and preview_hashes.json are included. |
| holdings | config/archive_checks.json, config/direct_growth.csv and all five files in .audit/rc (dataset_manifest.json, holdings.csv, holdings.parquet, fund_summary.csv, fund_summary.parquet) |
| research (full private build default) | private_research.json, config/benchmark.json, all holdings files and data/external/derived (sources.json, caps.parquet, schemes.parquet, nav.parquet, proxy.parquet) |

The private research build relies on the owner's stated authorization for private use of the processed disclosures and AMFI data and the owner's confirmation of an NSE Indices licence for private hosting of the two period returns. That authorization has not been independently validated and does not establish public redistribution rights. Review [AMFI terms](https://www.amfiindia.com/terms-of-use) and [NSE Indices terms](https://www.niftyindices.com/disclaimer) before changing audience or scope. Keep the original source workbooks, development Git history, original factsheet, daily index files, evidence archives, keys and secrets out of the deployment repository.

No automatic acquisition occurs at startup. Do not put datasets into secrets. Keep paid routing and credentials unset. Digest pins detect changes to packaged inputs. They provide no reviewer signature. Review new data and rebuild from the original development workspace for every refresh.
