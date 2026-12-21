import unittest
from unittest.mock import patch
from pathlib import Path
import update


class Portfolio(unittest.TestCase):
    def test_collection(self):
        def repo(name, topics, archived=False, private=False):
            return dict(name=name, topics=topics, archived=archived, private=private,
                        html_url="https://github.com/A-K-6/"+name, fork=False,
                        description="A [new] & <small> tool", homepage="")
        def api(path):
            if path.startswith("users/"):
                return [repo("ordinary", []), repo("private", ["showcase"], private=True),
                        repo("old", ["showcase","featured"], True),
                        repo("lab", ["showcase","experimental"]),
                        repo("app", ["featured","showcase"])]
            if "/releases?" in path:
                return [dict(tag_name="v1", body="A better public release. More notes.",
                             html_url="https://example.org/", draft=False, published_at="2026-01-01")]
            if path.endswith("commits/v1"):
                return {"sha":"release"}
            return [dict(sha="head", html_url="https://example.org/",commit={"committer":{"date":"2026-01-02"}})]
        with patch.object(update, "fetch", api):
            items = update.collect()
        self.assertEqual([(i["repo"], i["group"]) for i in items], [("app",0),("lab",2),("old",3)])
        self.assertNotIn("commit",items[-1])
        self.assertEqual(items[0]["release"]["sha"], "release")
        text = update.render(items, Path("README.md").read_text())
        self.assertIn("aeen-karimian.svg",text)
        self.assertIn("A better public release.",text)
        self.assertIn("&lt;small&gt;",text)
        self.assertEqual(text,update.render(items,text))


if __name__ == "__main__":
    unittest.main()
