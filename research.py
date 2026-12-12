import re
import pandas as pd

FIELDS = ['title', 'abstract', 'authors', 'categories', 'publication_date']


def load_csv(source):
    df = pd.read_csv(source, dtype=str, keep_default_na=False, encoding='utf-8-sig')
    df.columns = [c.strip().lower().replace(' ', '_') for c in df.columns]
    for alias, field in [('published', 'publication_date'), ('date', 'publication_date'),
                         ('category', 'categories'), ('author', 'authors'), ('summary', 'abstract')]:
        if alias in df and field not in df:
            df = df.rename(columns={alias: field})
    missing = set(FIELDS) - set(df.columns)
    if missing:
        raise ValueError('Missing columns — ' + ', '.join(sorted(missing)))
    if df.columns.duplicated().any():
        raise ValueError('Use distinct column names.')
    total = len(df)
    for c in FIELDS:
        df[c] = df[c].str.strip()
    df['publication_date'] = pd.to_datetime(df.publication_date, format='mixed',
                                            errors='coerce', utc=True).dt.tz_localize(None).dt.normalize()
    df = df.dropna(subset=['publication_date'])
    df = df[df[FIELDS[:-1]].ne('').all(axis=1)].copy()
    df = df.drop_duplicates(['title', 'authors', 'publication_date'])
    if df.empty:
        raise ValueError('No complete papers with valid dates found.')
    if 'url' not in df:
        df['url'] = ''
    df.loc[~df.url.str.match(r'https?://\S+$'), 'url'] = ''
    df = df[FIELDS + [c for c in ['url', 'id', 'license'] if c in df]].sort_values('publication_date', ascending=False).reset_index(drop=True)
    df['subjects'] = df.categories.str.split(r'\s*[,;|]\s*').map(
        lambda values: sorted(set(filter(None, values))))
    df['text'] = (df.title + ' ' + df.abstract).str.lower()
    return df, total - len(df)


def rising_terms(df, start, end):
    # Compare shares so changes in the number of papers don't dominate.
    days = ((end - start).days + 1) // 2
    if not days:
        return pd.DataFrame()
    early = df[df.publication_date < start + pd.Timedelta(days=days)]
    late = df[df.publication_date > end - pd.Timedelta(days=days)]
    if min(len(early), len(late)) < 5:
        return pd.DataFrame()
    stop = set('a an before after you your our their it its they and are as at be by can for from how in into is of on or the to via using with without we towards through over under that this'.split())

    def counts(rows):
        from collections import Counter
        phrases = Counter()
        for title in rows.title:
            words = re.findall(r'[a-z][a-z0-9-]*', title.lower())
            phrases.update({a + ' ' + b for a, b in zip(words, words[1:])
                            if a not in stop and b not in stop and min(len(a), len(b)) > 1})
        return phrases

    before, after = counts(early), counts(late)
    rows = []
    for term, n in sorted(after.items()):
        delta = 100 * (n / len(late) - before[term] / len(early))
        if n >= 3 and delta > 0:
            rows.append((term, before[term], n, delta))
    return pd.DataFrame(rows, columns=['Phrase', 'Earlier', 'Later', 'Gain (pp)']).nlargest(
        10, 'Gain (pp)') if rows else pd.DataFrame()
