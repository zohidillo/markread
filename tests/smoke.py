import sys, tempfile, tkinter as tk, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import markread as m
from redesign import ModernReader
class Tests(unittest.TestCase):
    def test_parser(self):
        n=m.PARSER('# Hello\n\n|A|B|\n|-|-|\n|1|2|\n\n- [x] done\n\n```sh\necho hello\n```')
        self.assertEqual([x['type'] for x in n if x['type']!='blank_line'],['heading','table','list','block_code'])
    def test_links(self):
        p=Path('/tmp/a/read.md');self.assertIsNone(m.local_link(p,'https://a.test'));self.assertIsNone(m.local_link(p,'file:///etc/passwd'));self.assertEqual(m.local_link(p,'next.md#hello'),(p.parent/'next.md','hello'))
    def test_gui(self):
        with tempfile.TemporaryDirectory() as td:
            m.STATE=Path(td)/'state.json';p=Path(td)/'test.md';p.write_text('# Hello\n\n**Bold** and `code`\n\n```bash\nls\n```\n\n<script>alert(1)</script>\n\n[remote](https://example.com)\n')
            root=tk.Tk();app=ModernReader(root)
            try:
                self.assertTrue(app.open(p));root.update();self.assertEqual(app.text.cget('state'),'disabled');self.assertIn('Bold',app.text.get('1.0','end'));self.assertIn('<script>',app.text.get('1.0','end'));self.assertIn('hello',app.headings);self.assertEqual(app.code_blocks[0][2],'ls\n');app.query.set('Bold');self.assertTrue(app.text.tag_ranges('match'));self.assertIn('codehead',app.text.tag_names());app.show_search();root.update();self.assertTrue(app.searchbar.winfo_manager());app.hide_search();self.assertFalse(app.searchbar.winfo_manager());app.cycle();app.zoom(1);app.bookmark();app.go_bookmark();app.toggle_side();app.toggle_side();app.toggle_focus();app.toggle_focus();app.save();self.assertTrue(m.STATE.exists());self.assertIn('**Bold**',p.read_text())
            finally:app.close()
if __name__=='__main__':unittest.main()
