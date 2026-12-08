"""The narration's timing for Blender scripts, with the same phrase rules as `cues check`.

Standard library only: Blender runs this with its own Python. The render sets two environment variables:

    EV_VIDEO   the video's folder (it holds timeline.json, timeline.<lang>.json and cues.<lang>.json)
    EV_LANG    the language code being rendered (default: the primary language, whose file is timeline.json)

    from cuelib import Narration      # on sys.path when run through `blender <slug> <script> still|render`

    n = Narration(5)                  # scene 5 in the language being rendered
    n.cue("Then the bolts began")        # frame, relative to the scene, at which the phrase starts
    n.cue_end("bolts began", 2)      # frame at which the 2nd occurrence has just been spoken
    n.para(2)["end"]                  # the scene's entry in the timeline

A language with its own timeline file is a second language: the scripts name the primary language's phrase and it
goes through cues.<lang>.json, as in the scene code.
"""
import json
import os
import re
import unicodedata
from pathlib import Path


class CueError(Exception):
    pass


def _plain(s):
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def _norm(s):
    return re.sub(r"[^a-z0-9' ]+", " ", _plain(s).lower().replace("’", "'").replace("‘", "'")).split()


def _word(w):
    return "".join(_norm(w))


def _split(s):
    m = re.match(r"^(.*?)(?:#(\d+))?$", s.strip())
    return m.group(1), int(m.group(2) or 1)


def _key(phrase, nth):
    return " ".join(_norm(phrase)) + ("#%d" % nth if nth > 1 else "")


def _read(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise CueError("cannot read %s (%s)" % (path, e))


class Narration:
    def __init__(self, scene, lang=None):
        folder = os.environ.get("EV_VIDEO")
        if not folder:
            raise CueError("EV_VIDEO is not set: render through the plugin, or set it to the video's folder")
        lang = lang or os.environ.get("EV_LANG") or ""
        folder = Path(folder)
        own = folder / ("timeline.%s.json" % lang) if lang else None
        self.translated = bool(own and own.is_file())
        tl = _read(own if self.translated else folder / "timeline.json")
        if lang and not self.translated and not tl.get("lang"):
            raise CueError("%s names no language: it was built by an older version of the plugin; run `timeline` "
                           "again for this video" % (folder / "timeline.json"))
        if lang and not self.translated and tl.get("lang") != lang:
            raise CueError("EV_LANG is %s but there is no timeline.%s.json in %s (run `timeline --lang %s`); "
                           "timeline.json is for %s" % (lang, lang, folder, lang, tl.get("lang") or "another language"))
        self.id, self.lang = scene, lang
        self.fps = tl["fps"]
        found = [s for s in tl["scenes"] if s["id"] == scene]
        if not found:
            raise CueError("scene %s is not in the timeline" % scene)
        self.scene = found[0]
        self._have = [_word(w["w"]) for w in self.scene["words"]]
        self._table = {}
        self._file = "cues.%s.json" % lang
        if self.translated:
            table = folder / self._file
            raw = (_read(table).get(str(scene)) or {}) if table.is_file() else {}
            for k, v in raw.items():
                if not k.startswith("//"):
                    end = k.startswith("end:")
                    self._table[("end:" if end else "") + _key(*_split(k[4:] if end else k))] = _split(v)

    def _find(self, phrase, nth, end):
        if self.translated:
            k = _key(phrase, nth)
            hit = (self._table.get("end:" + k) if end else None) or self._table.get(k)
            if not hit:
                raise CueError('scene %s: %s has no phrase for "%s" (occurrence %d)' % (self.id, self._file, phrase, nth))
            phrase, nth = hit
        for want in ([_word(w) for w in phrase.split() if _word(w)], _norm(phrase)):
            seen = 0
            for i in range(len(self._have) - len(want) + 1):
                if want and self._have[i:i + len(want)] == want:
                    seen += 1
                    if seen == nth:
                        return {"f": self.scene["words"][i]["f"], "e": self.scene["words"][i + len(want) - 1]["e"]}
        raise CueError('scene %s: the narration does not say "%s" (occurrence %d)' % (self.id, phrase, nth))

    def cue(self, phrase, nth=1):
        return self._find(phrase, nth, False)["f"]

    def cue_end(self, phrase, nth=1):
        return self._find(phrase, nth, True)["e"]

    def para(self, n):
        return self.scene["paras"][n - 1]
