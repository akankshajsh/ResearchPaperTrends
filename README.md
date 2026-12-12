# Paper Atlas

Paper Atlas is a local Streamlit dashboard for exploring AI and machine learning papers, comparing research methods and drafting literature reviews with numbered citations. The bundled CSV works offline. Review generation requires no API key.

## Run the dashboard

From the project directory on macOS or Linux, create the environment once if you haven't already.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

Start the app with the existing environment.

```sh
.venv/bin/python -m streamlit run app.py --server.address 127.0.0.1
```

Open [Paper Atlas](http://127.0.0.1:8501) or use the address printed by Streamlit. Press Ctrl+C in the terminal to stop the server.

## Explore a topic

Use the search bar beneath the Paper Atlas heading. Try entering `reinforcement learning` and pressing Enter. Open **Filters** to narrow the results by inclusive date range, category or author. The active date range, category codes and author appear below the toolbar. Choose **Clear search and filters** to restore the full dataset. Search matches literal text regardless of case. Papers must match all active filters and at least one of the selected categories.

The summary cards show the number of matching papers, distinct categories and percentage of the loaded dataset. The five tabs use the same filtered results.

| Tab | What you can do |
| --- | --- |
| **Trends** | Compare daily or monthly paper counts, explore the eight most common categories and find rising two-word title phrases. |
| **Paper library** | Select a table row to read the abstract, inspect the authors and open the original paper when a link is available. |
| **Methods** | Inspect mentions of ten method families and seven evaluation criteria. Compare up to four papers side by side. Expand **View matching rules** to see the keyword patterns. |
| **Research gaps** | Explore a method and criterion together. Inspect papers mentioning both terms or only one of them. |
| **Literature review** | Edit the suggested reading list or include all matches, then select **Generate review** and download the Markdown file. |

### Read the charts

**Top categories** shows subject names above horizontal bars with paper counts on the right. Hover over a row to see the original code and category name. For example, Machine Learning maps to `cs.LG` and Statistical Machine Learning maps to `stat.ML`. The **Filters** menu shows the arXiv subject name alongside its code. A cross-listed paper counts once in each of its categories. The app uses [arXiv category names](https://arxiv.org/category_taxonomy) from [data/categories.json](data/categories.json) with a few simplified labels. Unrecognized labels from uploaded files appear as supplied.

**Rising title phrases** ranks increases in the share of papers containing a phrase, measured in percentage points. It excludes common words and splits the selected date range into equal halves, skipping the middle day when necessary. Each half needs at least five papers and the later half needs at least three papers containing the phrase.

## Interpret the review

The app suggests up to eight recent papers by cycling through method groups, including unclassified papers. The draft contains method summaries, time comparisons, potential gaps, quoted abstract sentences and numbered references. Counts reflect only the included papers. A time comparison requires a recognized method and at least five papers in each half of the included studies' date span. An odd middle day is omitted.

The gap screen estimates expected co-mentions as method count × criterion count ÷ paper count. It flags pairs with at least five expected mentions and at most half that many observed. The **Research gaps** tab uses all filtered papers. The draft repeats the calculation on the reading list.

**Check the full papers before citing the draft.** A method mention can refer to a baseline or prior work. Missing terms may reflect abstract length or vocabulary. The app extracts sentences using patterns, so verify the authors' claims, experimental design and metrics. Records without URLs receive plain numbered citations.

## Import and export papers

Open **Dataset** next to **Filters** to get the sample or load a UTF-8 CSV. Use **Export filtered CSV** to save all matches, including papers outside your review selection.

| Field | Format |
| --- | --- |
| `title`, `abstract`, `authors` | Required text |
| `categories` | Required. Separate multiple values with commas, semicolons or pipes. Quote CSV fields containing commas. |
| `publication_date` | Required. Use `YYYY-MM-DD`. |
| `url`, `id`, `license` | Optional. Use HTTP or HTTPS links for paper sources. |

The loader skips rows with missing required values or invalid dates and keeps one record per combination of title, authors and date.

## Sample and reproducibility

The [arXiv metadata snapshot](https://huggingface.co/datasets/librarian-bots/arxiv-metadata-snapshot) supplies titles, authors, abstracts, categories, version dates and licenses. The CSV uses the first submission date as publication_date. Records are preprints and may have later revisions. Titles, authors and abstracts have normalized whitespace. Each row links to the original authors' work and its [CC BY 4.0 license](https://creativecommons.org/licenses/by/4.0/).

The bundled sample contains 4,765 papers across 118 categories from June through September 2026. Primary categories include cs.AI, cs.LG, cs.CL, cs.CV, cs.RO, cs.NE, cs.MA and stat.ML. We keep CC BY 4.0 papers whose SHA-256 identifier hash is divisible by four. These restrictions limit generalization to all AI research. The bundled CSV works offline. Regenerate it from the pinned partition with the following commands.

```sh
curl -fL 'https://huggingface.co/datasets/librarian-bots/arxiv-metadata-snapshot/resolve/c428226b689a0e17db2cd55265133b9eca15d97f/data/train-00000-of-00011.parquet' -o snapshot.parquet
.venv/bin/python build_dataset.py snapshot.parquet
```

## Development

Run the automated tests from the project directory.

```sh
.venv/bin/python -m unittest -v
```

The interface lives in `app.py`, with styling in `style.css` and `.streamlit/config.toml` and the engraved mountain landscape and compass in `masthead.svg`. CSV cleaning and trend calculations live in `research.py`. Method matching, gap screening and review generation live in `review.py`.
