from base64 import b64encode
from io import BytesIO
from html import escape as html_escape
import json
from hashlib import sha256
from review import METHODS, LENSES, tag, coverage, suggest, escape, excerpts, report
from pathlib import Path
import pandas as pd
import plotly.express as px
import streamlit as st
from research import load_csv, rising_terms

st.set_page_config(page_title="Paper Atlas · AI & ML", page_icon="📚", layout="wide")
DEFAULT = Path(__file__).parent / 'data' / 'papers.csv'


@st.cache_data(show_spinner=False, max_entries=4)
def read(data):
    frame, skipped = load_csv(BytesIO(data))
    frame['methods'] = tag(frame.text, METHODS)
    frame['lenses'] = tag(frame.text, LENSES)
    return frame, skipped


atlas = b64encode(Path(__file__).with_name("masthead.svg").read_bytes()).decode("ascii")
st.html(Path(__file__).with_name("style.css").read_text().replace("ATLAS_DATA", atlas))


def section(label):
    st.html(f'<div class="kicker">{label}</div>')


# Subject names from https://arxiv.org/category_taxonomy
CATEGORY_NAMES = json.loads(DEFAULT.with_name("categories.json").read_text())
DISPLAY_NAMES = {
    "cs.CL": "Natural Language Processing",
    "cs.CV": "Computer Vision & Pattern Recognition",
    "cs.MA": "Multi-Agent Systems",
    "stat.ML": "Statistical Machine Learning",
}


def category_chart(counts):
    top = counts.head(8)
    if top.empty:
        st.info("No categories available.")
        return
    bars = []
    for code, count in top.items():
        name = CATEGORY_NAMES.get(code, code)
        label = DISPLAY_NAMES.get(code, name)
        tooltip = f"{code} · {name}" if code != name else code
        width = 100 * count / top.iloc[0]
        bars.append(
            f'<li title="{html_escape(tooltip)}">'
            f'<div><span>{html_escape(label)}</span><strong>{count:,}</strong></div>'
            f'<div class="track"><div style="width:{width:.4f}%"></div></div></li>'
        )
    st.html('<ol class="category-bars" aria-label="Paper counts by category">' + ''.join(bars) + '</ol>')


def chart(fig):
    fig.update_layout(
        font=dict(size=14, color="#526862"), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        hoverlabel=dict(bgcolor="#183f39", font_color="white"),
        margin=dict(t=12,b=10,l=5,r=26), height=340,
    )
    fig.update_xaxes(showgrid=False, zeroline=False, automargin=True)
    fig.update_yaxes(showgrid=True, gridcolor="#e5e9e0", zeroline=False, automargin=True)
    st.plotly_chart(fig, width="stretch", theme=None, config={"displayModeBar":False})


st.html("""
<header class="masthead">
    <div class="journal">AI &amp; Machine Learning</div>
    <h1>Paper <em>Atlas</em></h1>
    <div class="intro">Research discovery &amp; literature review</div>
</header>
""")


def clear_search():
    for key in ("keywords", "date_window", "categories", "author"):
        st.session_state.pop(key, None)


with st.container(key="tools"):
    search, refine, files = st.columns([5, 1.25, 1.35], gap="small")
    query = search.text_input("Title or abstract", icon=":material/search:",
                              placeholder="Search titles and abstracts…",
                              label_visibility="collapsed", key="keywords").strip()
    filters = refine.popover("Filters", icon=":material/tune:", width="stretch")
    dataset = files.popover("Dataset", icon=":material/database:", width="stretch")
    with dataset:
        st.subheader("Dataset")
        upload = st.file_uploader("Upload a CSV", type="csv", on_change=clear_search)
        st.caption("Include title, abstract, authors, categories and publication_date (YYYY-MM-DD). Add url for links. Separate categories with commas, semicolons or pipes.")
        st.download_button("Download sample", DEFAULT.read_bytes(), "papers.csv", "text/csv",
                           width="stretch")
try:
    data = upload.getvalue() if upload else DEFAULT.read_bytes()
    df, skipped = read(data)
except (ValueError, UnicodeError, pd.errors.ParserError) as error:
    st.error(f"Check your CSV. {error}")
    st.stop()
if skipped:
    st.warning(f"Skipped {skipped:,} incomplete, invalid or duplicate rows.")

source_name = upload.name if upload else "arXiv · First submission dates"
with filters:
    st.subheader("Filter papers")
    first, last = df.publication_date.min().date(), df.publication_date.max().date()
    dates = st.date_input("Date range", (first, last), min_value=first, max_value=last,
                          key="date_window")
    subjects = st.multiselect("Categories", sorted(set(df.subjects.explode()) - {''}),
                              format_func=lambda code: f"{CATEGORY_NAMES[code]} ({code})"
                              if code in CATEGORY_NAMES else code,
                              placeholder="All categories", key="categories")
    author = st.text_input("Author", placeholder="Name or surname", key="author").strip()
    st.button("Clear search and filters", on_click=clear_search, width="stretch")
if len(dates) != 2:
    st.info("Choose an end date to complete the range.")
    st.stop()
start, end = map(pd.Timestamp, dates)
scope = [source_name, f"{start:%d %b %Y} – {end:%d %b %Y}", *subjects]
if author:
    scope.append(f"Author · {author}")
st.html('<div class="scope">' + ''.join(f'<span>{html_escape(value)}</span>' for value in scope) + '</div>')
mask = df.publication_date.between(start, end)
if subjects:
    mask &= df.subjects.map(set(subjects).intersection).astype(bool)
if query:
    mask &= df.text.str.contains(query.lower(), regex=False)
if author:
    mask &= df.authors.str.contains(author, case=False, regex=False)
papers = df[mask]
if papers.empty:
    st.info("No matching papers. Widen the date range or clear a filter.")
    st.stop()

counts = papers.subjects.explode().value_counts().drop('', errors='ignore')
a,b,c = st.container(key="summary").columns(3)
a.metric("Matching papers", f"{len(papers):,}")
b.metric("Categories", len(counts))
c.metric("Dataset share", f"{len(papers)/len(df):.1%}")
scope_key = sha256(data + repr((source_name, dates, subjects, query, author)).encode()).hexdigest()

def paper_name(idx):
    return f"{papers.at[idx, 'title']} · {papers.at[idx, 'publication_date']:%Y-%m-%d} · #{idx+1}"

overview, library, comparison, gap_tab, review_tab = st.tabs(
    ["Trends", "Paper library", "Methods", "Research gaps", "Literature review"])
with overview:
    left, right = st.columns([1.15,1])
    with left.container(key="panelTime"):
        section("Figure 01")
        st.header("Papers over time")
        st.caption("Daily submissions" if (end-start).days < 60 else "Monthly submissions")
        freq = 'D' if (end-start).days < 60 else 'M'
        series = papers.publication_date.dt.to_period(freq).value_counts().reindex(
            pd.period_range(start, end, freq=freq), fill_value=0)
        fig = px.area(x=series.index.to_timestamp(), y=series.values, markers=True,
                      color_discrete_sequence=['#28665c'])
        fig.update_traces(fillcolor="rgba(47,103,87,.07)", line_width=2.4,
                          marker=dict(size=8, color="#fffef9", line=dict(color="#28665c", width=2)),
                          hovertemplate='%{x|%b %d, %Y} · %{y} papers<extra></extra>' if freq=='D'
                          else '%{x|%b %Y} · %{y} papers<extra></extra>')
        fig.update_layout(height=305, margin=dict(t=15,b=5,l=5,r=5), xaxis_title=None, yaxis_tickformat=',d',
                          yaxis_title=None, yaxis_rangemode='tozero', xaxis_dtick='M1' if freq=='M' and (end-start).days < 185 else None, xaxis_tickformat='%b %d' if freq=='D' else '%b %Y')
        if 1 < len(series) <= 6 and freq == 'M':
            ticks = series.index.to_timestamp()
            fig.update_xaxes(tickmode="array", tickvals=ticks, ticktext=ticks.strftime("%b ’%y"),
                             range=[ticks[0]-pd.Timedelta(days=3), ticks[-1]+pd.Timedelta(days=3)])
        chart(fig)
    with right.container(key="panelCategory"):
        section("Figure 02")
        st.header("Top categories")
        st.caption("Includes cross-listed papers")
        category_chart(counts)
    with st.container(key="panelTrends"):
        section("Table 01")
        st.header("Rising title phrases")
        days = ((end-start).days+1)//2
        trends = rising_terms(papers, start, end)
        if trends.empty:
            st.info("No rising phrases meet the minimum counts. Try a broader selection.")
        else:
            d = pd.Timedelta(days=days-1)
            st.caption(f"Earlier  ·  {start:%d %b %Y} – {start+d:%d %b %Y}     |     Later  ·  {end-d:%d %b %Y} – {end:%d %b %Y}")
            st.dataframe(trends, hide_index=True, width="stretch", column_config={
                'Gain (pp)': st.column_config.ProgressColumn(format='%.2f', min_value=0,
                                                            max_value=float(trends['Gain (pp)'].max()))})
        with st.expander("How is growth measured?"):
            st.write("Counts show papers with each two-word title phrase. Gain measures the change in share of papers in percentage points. Each half needs five papers and the later half needs three mentions. An odd middle day is excluded.")
with library:
    with st.container(key="panelLibrary"):
        section("Bibliography")
        st.header("Paper library")
        st.caption("Select a row to read the abstract. Use the search bar and Filters above to narrow the list.")
        visible = papers[['title','publication_date','categories','authors','url']]
        paper_columns = {
            "title": st.column_config.TextColumn("Title", width="large"),
            "publication_date": st.column_config.DateColumn("Date", format="D MMM YYYY", width=115),
            "categories": st.column_config.TextColumn("Categories", width=130),
            "authors": st.column_config.TextColumn("Authors", width="medium"),
            "url": st.column_config.LinkColumn("Source", display_text="Open", width=85),
        }
        selected = st.dataframe(visible, hide_index=True, width='stretch', height=355,
            key='library-'+scope_key, selection_mode='single-row', on_select='rerun',
            column_config=paper_columns)
    with st.container(key="panelAbstract"):
        row = papers.iloc[selected.selection.rows[0] if selected.selection.rows else 0]
        section("Selected paper")
        st.header(escape(row.title))
        st.text(row.authors)
        st.caption(f"{row.publication_date:%d %b %Y}  ·  {row.categories}")
        st.subheader("Abstract")
        st.html(f'<div class="prose">{html_escape(row.abstract)}</div>')
        if row.url:
            st.link_button("Open paper", row.url)
with comparison:
    with st.container(key="panelMethods"):
        section("Methodology")
        st.header("Methods and evaluation criteria")
        st.caption("Each cell counts papers mentioning both terms in the title or abstract. A paper can appear in several rows. Mentions may refer to prior work or baselines.")
        matrix, gaps = coverage(papers)
        if matrix.empty:
            st.info("No configured methods matched. You can still compare individual papers below.")
        else:
            st.dataframe(matrix, hide_index=True, width="stretch")
        with st.expander("View matching rules"):
            st.write("Case-insensitive regular expressions with word boundaries")
            st.json({**METHODS, **LENSES})
    with st.container(key="panelCompare"):
        st.header("Compare studies")
        candidates = st.multiselect("Choose up to four papers", papers.index.tolist(),
                                    default=suggest(papers, 2), format_func=paper_name,
                                    max_selections=4, key="compare-"+scope_key)
        if candidates:
            for col, idx in zip(st.columns(len(candidates), border=True), candidates):
                study = papers.loc[idx]
                with col:
                    st.subheader(escape(study.title), anchor=False)
                    st.caption(f"{study.publication_date:%d %b %Y} · {study.categories}")
                    st.write(", ".join(study.methods) or "No matching method terms")
                    for label, quote in excerpts(study.abstract).items():
                        st.markdown(f"**{label}**")
                        st.html(f'<div class="prose">{html_escape(quote)}</div>')
                    if study.url:
                        st.link_button("Read source", study.url)
        st.caption("Excerpts use sentence patterns. Check the full paper for experimental details and comparable metrics.")

with gap_tab:
    with st.container(key="panelGaps"):
        section("Exploration")
        st.header("Potential research gaps")
        st.write("Which evaluation criteria receive relatively little attention for a method?")
        with st.expander("How are gaps identified?"):
            st.write("Expected mentions = method count × criterion count ÷ matching papers. We flag pairs with at least five expected mentions and at most half that number observed. This exploratory rule cannot establish a gap in the literature.")
        if gaps:
            st.dataframe(pd.DataFrame(gaps), hide_index=True, width="stretch")
        else:
            st.info("No pairs passed the screen. You can explore any pair below.")
    if not matrix.empty:
        with st.container(key="panelExplore"):
            st.header("Explore a method and criterion")
            method_names = matrix.Method.tolist()
            dimensions = list(LENSES)
            left, right = st.columns(2)
            method = left.selectbox("Method", method_names,
                                    index=method_names.index(gaps[0]['Method']) if gaps else 0)
            dimension = right.selectbox("Evaluation criterion", dimensions,
                                        index=dimensions.index(gaps[0]['Dimension']) if gaps else 0)
            has_method = papers.methods.map(lambda tags: method in tags)
            has_dim = papers.lenses.map(lambda tags: dimension in tags)
            st.write(f"**{(has_method & has_dim).sum()} of {has_method.sum()}** papers mentioning {method.lower()} also mention {dimension.lower()}, compared with **{has_dim.sum()} of {len(papers)}** across this selection.")
            st.markdown(f"**Review question**  ·  How do studies of {method.lower()} assess {dimension.lower()}, and which measures do they report?")
            subset = st.radio("Inspect papers", ["Both terms", "Method only", "Criterion only"], horizontal=True)
            pair_mask = {"Both terms": has_method & has_dim, "Method only": has_method & ~has_dim,
                         "Criterion only": has_dim & ~has_method}[subset]
            if pair_mask.any():
                st.dataframe(visible[pair_mask], hide_index=True, width="stretch",
                             column_config=paper_columns)
            else:
                st.info("No papers in this group. Try alternate terms in the library.")

with review_tab:
    with st.container(key="panelReview"):
        section("Reading list")
        st.header("Build a literature review")
        st.caption("Edit the suggested reading list or include all matches. Check cited excerpts against the original studies.")
        chosen = st.multiselect("Included papers", papers.index.tolist(), default=suggest(papers, 8),
                                format_func=paper_name, key="review-"+scope_key)
        include_all = st.checkbox(f"Include all {len(papers):,} matching papers instead")
        if include_all:
            chosen = papers.index.tolist()
        if chosen:
            if st.button("Generate review", type="primary"):
                scope = (f"{source_name}. Search period {start:%Y-%m-%d} to {end:%Y-%m-%d}. "
                         f"Categories — {', '.join(subjects) or 'all'}. Search — {query or 'any'}. "
                         f"Author — {author or 'any'}. Included {len(chosen)} of {len(papers)} matches.")
                st.session_state.draft = (scope_key, chosen, report(papers.loc[chosen], scope))
            draft = st.session_state.get("draft")
            if draft and draft[:2] == (scope_key, chosen):
                st.download_button("Download review · Markdown", draft[2], "literature-review.md", "text/markdown")
                if len(draft[2]) > 60000:
                    st.info("Showing a preview. The download includes every study and reference.")
                with st.container(key="panelDraft"):
                    st.markdown(draft[2][:60000].removeprefix("# Literature review"))
        else:
            st.info("Choose papers to generate a review.")
dataset.download_button("Export filtered CSV", papers.drop(columns=['subjects','text','methods','lenses']).to_csv(index=False),
                   "filtered_papers.csv", "text/csv", icon=":material/download:", width="stretch")
if upload is None:
    st.caption("Data source · [arXiv metadata snapshot](https://huggingface.co/datasets/librarian-bots/arxiv-metadata-snapshot) · Sample of [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) preprints. Whitespace normalized. Trends reflect this sample only.")
