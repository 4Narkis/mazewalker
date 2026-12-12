"""Every screen text exists in English AND German (0.7). Loads texts.py once per language in a child Python."""
import json, os, subprocess, sys, unittest
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DUMP = ("import sys, json; sys.path.insert(0, sys.argv[1]); import texts as t\n"
        "out = {}\n"
        "for k, v in vars(t).items():\n"
        "    if k.isupper() and isinstance(v, str): out[k] = v\n"
        "    elif k.isupper() and isinstance(v, dict): out.update({f'{k}[{x}]': y for x, y in v.items() if isinstance(y, str)})\n"
        "print(json.dumps(out))")
# The same in both languages on purpose (command names, words German uses too, symbols).
SAME = {"IN", "KEY[netcheck]", "KEY[ping]", "KEY[log]", "SYNC_REMOTE_EXAMPLE"}


def dump(lang):
    env = dict(os.environ, MAZEWALKER_LANG=lang)
    return json.loads(subprocess.run([sys.executable, "-I", "-c", DUMP, HERE], env=env, capture_output=True, text=True, check=True).stdout)


class Texts(unittest.TestCase):
    def test_both_languages(self):
        en, de = dump("en"), dump("de")
        self.assertEqual(set(en), set(de))
        same = sorted(k for k in en if en[k] == de[k] and k not in SAME and any(c.isalpha() for c in en[k]))
        self.assertEqual(same, [], "texts only in one language – give them a German (or English) version")

    def test_placeholders_match(self):
        import re
        en, de = dump("en"), dump("de")
        for k in en:
            self.assertEqual(sorted(set(re.findall(r"\{(\w*)", en[k]))), sorted(set(re.findall(r"\{(\w*)", de[k]))), k)


if __name__ == "__main__":
    unittest.main()
