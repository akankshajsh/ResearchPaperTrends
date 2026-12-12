import unittest
from io import StringIO
import pandas as pd
from streamlit.testing.v1 import AppTest
from research import load_csv, rising_terms


class DashboardTests(unittest.TestCase):
    def test_clean(self):
        data = "title,abstract,authors,categories,date\n" + "Title,Text,Name,A|B,2025-01-01\n"*2 + "T,A,B,C,invalid\n"
        df, skipped = load_csv(StringIO(data))
        self.assertEqual(skipped, 2)
        self.assertEqual(df.subjects.iloc[0], ['A','B'])
        with self.assertRaises(ValueError):
            load_csv(StringIO('title\nTest'))

    def test_gain(self):
        a,b = pd.Timestamp('2025-01-01'),pd.Timestamp('2025-01-03')
        df = pd.DataFrame(dict(title=['First phase']*5+['Middle day']*8+['New topic']*10,
                               publication_date=[a]*5+[a+pd.Timedelta(days=1)]*8+[b]*10))
        self.assertEqual(rising_terms(df,a,b).iloc[0].tolist(), ['new topic',0,10,100])
        self.assertTrue(rising_terms(df,a,a).empty)

    def test_ui(self):
        app = AppTest.from_file('app.py', default_timeout=40).run()
        self.assertFalse(app.exception)
        total = app.metric[0].value
        app.multiselect(key="categories").select("cs.CL").run()
        self.assertFalse(app.exception)
        self.assertNotEqual(total, app.metric[0].value)
        app.text_input[0].set_value('zzzz_no_match').run()
        self.assertTrue(app.info)
        next(b for b in app.button if b.label == "Clear search and filters").click().run()
        self.assertEqual(total, app.metric[0].value)
        self.assertFalse(app.sidebar.text_input)
        self.assertFalse(app.exception)

    def test_review_workflow(self):
        app = AppTest.from_file('app.py', default_timeout=40).run()
        next(b for b in app.button if b.label == "Generate review").click().run()
        self.assertFalse(app.exception)
        self.assertIn("## References", app.session_state.draft[2])
        self.assertIn("https://arxiv.org/abs/", app.session_state.draft[2])
        app.text_input(key="keywords").set_value("vision-language models").run()
        self.assertFalse(app.exception)
        self.assertFalse(any('## References' in x.value for x in app.markdown))

    def test_gap_counts_and_citations(self):
        from review import METHODS, LENSES, tag, coverage, report
        data = "title,abstract,authors,categories,date,url\n" + "".join(
            f"Study {i},{'We propose fine-tuning.' if i < 10 else 'We study fairness.'},Name,A,2025-01-01,https://example.org/{i}\n"
            for i in range(20))
        rows, _ = load_csv(StringIO(data))
        rows['methods'] = tag(rows.text, METHODS)
        rows['lenses'] = tag(rows.text, LENSES)
        matrix, gaps = coverage(rows)
        self.assertEqual(matrix.Fairness.iloc[0], 0)
        self.assertEqual(gaps, [dict(Method='Fine-tuning', Dimension='Fairness', Observed=0, Expected=5)])
        draft = report(rows.iloc[:2], 'Test')
        self.assertIn('[[2]](<https://example.org/1>)', draft)
        self.assertNotIn('Study 2', draft)
        self.assertNotIn('fairness', draft)
