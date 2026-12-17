# Phase 8B release review

**Decision** — ready for publication review and a supervised Community Cloud deployment after approval. No repository was created, no changes were pushed and no service was deployed.

## Evidence

- Clean, isolated Windows Python 3.14.0 installation from requirements.txt. pip check found no dependency conflicts. All 78 tests passed with zero failures or errors. The suite includes three release tests for independent Streamlit sessions and replacement, the upload size guard and literal SQL labels.
- Tests cover CSV and Excel ingestion, profiling, approved cleaning, original and cleaned analyses, filter combinations, resets, chart data, report consistency, formula protection and HTML escaping. Gemini API calls are mocked. Live verification remains pending.
- Local headless Chrome used the synthetic sample without an API key. At 1500 pixels the dashboard showed two chart columns. At 390 pixels charts stacked without horizontal page overflow. The donut switch rendered, the workbook contained the expected revenue and the downloaded HTML rendered the same total and interactive plots offline. These checks used viewport emulation.
- A Python 3.14 Linux x86-64 wheel resolution dry run succeeded on Windows. A dry run cannot test Linux execution, memory limits or Cloud startup. Use the sample for a post-deployment smoke test.
- Source review found no unused imports or shared dataset cache. A credential pattern scan including notebooks and workbook contents returned no matches. Review the staged files manually because pattern matching can miss secrets. No Git history audit was performed.
- Private inputs stay in session memory at application level. Streamlit and spreadsheet libraries may use transient storage. Output files belong to the downloader. Avoid confidential data on a public demo. A compressed Excel file can require much more memory than its upload size.

## Publish to GitHub only after approval

1. Open the inner **InsightFlowAI** directory containing app.py. Verify the sample files, screenshots and notebook outputs contain only synthetic data. Check for a parent repository with `git rev-parse --show-toplevel`. If a different root appears, resolve the repository layout before proceeding.
2. On GitHub create an empty repository under **mrunaljadhavdm** named **InsightFlowAI** if that name is available. Choose public for a public portfolio. Leave the initial README, license and ignore file unselected.
3. For an uninitialized local project run `git init -b main`. If already initialized, inspect the current branch and remotes before reusing it.
4. Stage the reviewed files explicitly from the project root.

```powershell
git add .gitignore .streamlit/config.toml README.md GUIDE.md RELEASE.md AGENTS.md WINDOWS-VSCODE.txt
git add app.py reader.py profiling.py cleaning.py business_analysis.py visualization.py ai_insights.py reporting.py styles.css requirements.txt requirements-notebook.txt
git add tests notebooks screenshots samples/retail_sales.csv samples/sales.csv samples/sales.xlsx
git status --short
git diff --cached --stat
git diff --cached --check
```

5. Inspect the staged content locally. Confirm no credentials, environments, personal files, private notebook results or generated reports appear. Ignore rules cannot protect files already tracked.
6. After explicit approval to commit and push, use the following for a new repository. Substitute the HTTPS URL copied from GitHub and use Git's credential manager for sign-in.

```powershell
git commit -m "Prepare InsightFlow AI analytics dashboard for Community Cloud"
git remote add origin <copied-HTTPS-URL>
git push -u origin main
```

7. Open the GitHub file list. Verify the README images, samples, requirements.txt and .streamlit/config.toml are present at the documented paths.

## Deploy on Streamlit Community Cloud only after separate approval

1. Sign in at [Community Cloud](https://share.streamlit.io/) and connect the GitHub account with access to the published repository.
2. Select **Create app** and **Yup, I have an app**. Choose the published repository, branch **main**, and main file path **app.py**. Leave the subdomain blank for an assigned address or choose an available one.
3. In **Advanced settings**, explicitly select **Python 3.14**. Leave Secrets blank. Select **Save**. The existing runtime requirements and root configuration are sufficient. Do not upload the local environment.
4. After approval, select **Deploy**. Watch the build logs and confirm the home page loads. If Python 3.14 is unavailable, validate a different interpreter and all pins together before changing the target.
5. Try the synthetic sample, check the Office filter and reset, navigate to charts and download both reports. In a separate private window confirm that no dataset is loaded. Verify the optional AI message. Publish a live link only after those checks succeed.

Official references — [Python support](https://docs.streamlit.io/knowledge-base/using-streamlit/sanity-checks), [deployment and Python selection](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy), [file organization](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/file-organization), [dependencies](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/app-dependencies).

## Ten project interview questions

1. **What problem did you solve?** I automated the repeated work of checking spreadsheets, calculating KPIs and producing consistent Excel and HTML reports.
2. **How is the project organized?** Streamlit handles interaction. Python modules read and validate data, calculate results and build charts and reports. Notebooks show how to verify the calculations.
3. **Why use Pandas and NumPy?** Pandas groups and transforms columns. NumPy helps with numerical checks such as locating flagged outliers.
4. **How do you protect original data?** Users approve operations on a separate copy. Reset discards that copy, and the source stays available.
5. **Why SQLite?** It runs predefined SQL in memory without a database server. The table uses internal names and treats user labels as data.
6. **How do you avoid double-counting orders?** I count distinct nonblank order IDs because several product rows can share one order.
7. **Why do the dashboard and reports agree?** I filter before aggregation and reuse the resulting tables for Plotly and both exports.
8. **How do you protect users?** Streamlit separates session data. The reader checks files, the exporters guard spreadsheet formulas and HTML content is escaped.
9. **How do you test the application?** I compare SQL with Pandas on synthetic rows, simulate users with AppTest, reopen exports and mock the optional API.
10. **How would you deploy it?** I would review the GitHub files, choose app.py and Python 3.14 in Community Cloud, check logs and repeat the sample workflow in two sessions.
