# GitHub upload instructions (historical)

For the current build and deployment process, see [local preview and GitHub Pages](DEPLOYMENT.md). These are the instructions for the delivery package dated 2026-10-23.

The package included 58 papers and projects, 21 named benchmarks, nine core research questions and eight comparison dimensions.

## 1. Place the files at the repository root

Extract the ZIP and put its contents at the target GitHub repository root. The root should directly contain `README.md`, `data/`, `site/`, `scripts/` and `.github/`.

Preserve the hidden `.github/`, `.gitignore` and `site/.nojekyll` files. The package excluded `.git`, source-document caches, installed dependencies and test screenshots.

For an existing repository, clone its current version, copy the extracted contents, inspect the diff, commit and push. Keep the existing `.git` directory and use a normal push.

For a new empty repository, run the following commands in the extracted directory, replacing `OWNER/REPO` with the destination.

```bash
git init
git checkout -b main
git add .
git commit -m "Update the code world model research catalog and visualization"
git remote add origin https://github.com/OWNER/REPO.git
git push -u origin main
```

GitHub's web upload also works if hidden files and every nested directory are included. Uploading only the ZIP does not display the README or deploy the website.

## 2. Enable the interactive website

1. Choose **GitHub Actions** under repository Settings → Pages → Build and deployment → Source.
2. In Actions, select **Deploy research website**, run the workflow and choose `main`.
3. After success, use the site URL shown by Pages. The workflow discovers the repository owner and name automatically.
4. In this historical build, replace `{{SITE_URL}}` in `docs/README.template.md` with the actual site URL, run `python3 scripts/build.py` and commit the resulting README.

The package's fallback button pointed to `site/index.html` in the repository and could be opened locally. The GitHub source browser does not execute HTML. No public website address was assumed before the destination repository was known.

## 3. Check changes

Python 3 was required. The site ran without npm installation or a backend.

```bash
python3 scripts/build.py
python3 scripts/build.py --check
python3 -m unittest discover -s tests -v
```

For the old local preview, use `python3 -m http.server 8000 --directory site` and open `http://localhost:8000`.

The historical build generated the README and exports from unified data. It stored records in `data/papers.json`, taxonomy in `data/taxonomy.json`, and rendering in `docs/README.template.md` and `scripts/build.py`.

The `Validate collection` workflow ran checks automatically. On a first push before Pages was enabled, the deployment workflow needed to be rerun after configuring Pages.

## 4. Daily discovery (optional)

The package included a `Daily research discovery` workflow, scheduled at 10:17 Asia/Shanghai, to submit candidates for review. Creating pull requests automatically required enabling GitHub Actions pull request creation in Settings → Actions → General. The workflow could be disabled in Actions.

The source verification date was 2026-10-21. This delivery primarily updated taxonomy and presentation. See the [historical validation record](VALIDATION.md).
