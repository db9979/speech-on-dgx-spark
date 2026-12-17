"""KI-Dungeon-Master: the traits of the NPCs' voices (Dominik 2026-10-23 „erzähler stimmen und die der npc ...“).

Only named voices speak (V01.1.540, Einstellungen → Endpunkte): the narrator and the NPCs speak with the fixed voices
of the rules (dungeon.voices), an NPC by its gender the NPC voice or the female one. The traits stay as a person's
data: the model only names traits from fixed lists (age, gender, sound, nature, pace) the first time a person speaks,
the panel keeps them for the round (and the campaign); a person without traits gets them from its name, always the
same. The gender picks the voice and the portrait (dungeon_gesicht), the catalog of people shows and sets them.

State in the round: rd["npc_stimmen"] {name lower: {alter, geschlecht, klang, wesen, tempo}}.
"""
import hashlib
import json
import os
import re

QUELLE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dungeon_stimmen.json")
NPC_MAX = 40               # NPC voices kept per round
MERKMALE = ("alter", "geschlecht", "klang", "wesen", "tempo")   # tempo since 2026-10-24 (Dominik „2b mit voice design für varianz“)
_data = {}

AUFGABE = {
    "de": " Spricht ein NPC zum ersten Mal, gib in seiner stimme an, wie er klingt (alter, geschlecht, klang, wesen aus "
          "den Listen); bei bekannten NPCs lass stimme weg.",
    "en": " When an NPC speaks for the first time, say in its stimme how it sounds (alter, geschlecht, klang, wesen from "
          "the lists); leave stimme out for known NPCs."}


def data():
    if not _data:
        with open(QUELLE, encoding="utf-8") as f:
            _data.update(json.load(f))
    return _data


def schema():
    """The NPC's stimme in the narration's JSON: only the fixed lists."""
    n = data()["npc"]
    return {"type": "object", "additionalProperties": False,
            "properties": {k: {"type": "string", "enum": list(n[k])} for k in MERKMALE}}


def check(d):
    """Mistakes in the traits (test): every MERKMALE a list of small words with an English word each."""
    err = []
    n = d.get("npc") or {}
    for k in MERKMALE:
        if not n.get(k) or not all(re.fullmatch(r"[a-z]{2,12}", a) and re.fullmatch(r"[a-z ]{3,30}", b) for a, b in n[k].items()):
            err.append(f"npc.{k}")
    return err


def _traits(name):
    """Traits from the name alone, always the same for it."""
    n = data()["npc"]
    h = hashlib.sha256(name.lower().encode()).digest()
    return {k: list(n[k])[h[i] % len(n[k])] for i, k in enumerate(MERKMALE)}


PANEL = ("alter", "geschlecht")   # traits only the panel sets for a person with a card (Review 27.10. Paket 10)


def learn(rd, npcs):
    """The traits the model gave for NPCs that speak for the first time (only values of the fixed lists); for a person
    with a card or of the truth (it gets one, dungeon_nsc.sync) never age and gender (PANEL: the card's, else the name's)."""
    import dungeon_nsc
    n, keep = data()["npc"], rd.setdefault("npc_stimmen", {})
    karte = set(rd.get("nsc") or {}) | {str(p.get("name") or "").lower() for p in (rd.get("wahrheit") or {}).get("personen") or []} \
        if dungeon_nsc.on(rd) else set()
    for x in npcs or []:
        name = str(x.get("name") or "").strip().lower()[:40]
        if not name or name in keep or len(keep) >= NPC_MAX:
            continue
        s = x.get("stimme") if isinstance(x.get("stimme"), dict) else {}
        base = _traits(name)
        panel = PANEL if name in karte else ()
        if any(s.get(k) in n[k] and s[k] != base[k] for k in panel):
            dungeon_nsc.zaehle("stimme_verworfen")
            print("dungeon: nsc | stimme | verworfen", flush=True)
        keep[name] = {k: s[k] if s.get(k) in n[k] and k not in panel else base[k] for k in MERKMALE}


KARTE = {"weiblich": "weiblich", "maennlich": "maennlich", "divers": "offen"}   # the card's word (the heroes') → the voice's


def fix(rd, card, sex=""):
    """A person's gender written on its card for good (card["geschlecht"], the heroes' words weiblich, maennlich,
    divers; Dominik 2026-10-27, „silas - männliches bild - mystikerin“): the given one (maennlich, weiblich, offen),
    else the one its voice and portrait had so far (kept traits, else the name's); a written one stays. One source
    for the voice, the portrait (dungeon_gesicht.who), the occupation's word and the pronouns. Returns it in the
    voice's words."""
    if card.get("geschlecht") not in KARTE:
        g = sex if sex in data()["npc"]["geschlecht"] else _of(rd, card["name"])["geschlecht"]
        card["geschlecht"] = {v: k for k, v in KARTE.items()}.get(g, "divers")
    return KARTE[card["geschlecht"]]


def _of(rd, name, sex=""):
    """An NPC's traits: kept, else those of its name; the gender written on its card (fix) wins; sex sets the gender
    of one nobody named (the pronoun after its quote, vortrag.pronoun)."""
    k = str(name or "").strip().lower()
    t = of_name(name, (rd.get("npc_stimmen") or {}).get(k[:40]))  # a trait added later: by the name
    c = (rd.get("nsc") or {}).get(k) or {}
    if c.get("alter") in data()["npc"]["alter"]:                  # the card's age (dungeon_nsc.age) wins
        t["alter"] = c["alter"]
    sex = sex or KARTE.get(c.get("geschlecht"), "")
    return dict(t, geschlecht=sex) if sex else t


def sex(rd, name):
    """A known NPC's gender ("maennlich", "weiblich"), "" for anyone else (a hero, a name never heard)."""
    k = str(name or "").strip().lower()
    t = (rd.get("npc_stimmen") or {}).get(k[:40])
    g = KARTE.get(((rd.get("nsc") or {}).get(k) or {}).get("geschlecht")) or (t or {}).get("geschlecht")
    return g if g in ("maennlich", "weiblich") else ""


# the traits' words for people (the catalog's voice choice, Dominik 2026-10-27 „stimmen verändern, die genutzt werden
# wenn diese etwas sagen“): one per value of dungeon_stimmen.json „npc“, German and English
WORTE = {
    "alter": {"kind": ("Kind", "child"), "jung": ("jung", "young"), "mittel": ("mittleres Alter", "middle aged"), "alt": ("alt", "old")},
    "geschlecht": {"weiblich": ("weiblich", "female"), "maennlich": ("männlich", "male"), "offen": ("offen", "open")},
    "klang": {"tief": ("tief", "deep"), "hell": ("hell", "high"), "rau": ("rau", "rough"), "sanft": ("sanft", "soft"),
              "kraeftig": ("kräftig", "strong"), "duenn": ("dünn", "thin"), "heiser": ("heiser", "hoarse"),
              "nasal": ("nasal", "nasal"), "samtig": ("samtig", "velvety"), "kratzig": ("kratzig", "scratchy")},
    "wesen": {"freundlich": ("freundlich", "friendly"), "finster": ("finster", "grim"), "listig": ("listig", "sly"),
              "aengstlich": ("ängstlich", "timid"), "stolz": ("stolz", "proud"), "froehlich": ("fröhlich", "cheerful"),
              "muede": ("müde", "tired"), "weise": ("weise", "wise")},
    "tempo": {"langsam": ("langsam", "slow"), "ruhig": ("ruhig", "even"), "schnell": ("schnell", "quick"), "stockend": ("stockend", "halting")}}
MERKMAL_NAME = {"alter": ("Alter", "Age"), "geschlecht": ("Geschlecht", "Gender"), "klang": ("Klang", "Sound"),
                "wesen": ("Wesen", "Manner"), "tempo": ("Tempo", "Pace")}


def clean(s):
    """A voice set by hand, by fixed rules: {} (by the name) or one value of each MERKMALE from the fixed lists;
    ValueError for anything else."""
    if s in (None, {}):
        return {}
    n = data()["npc"]
    if not isinstance(s, dict) or set(s) != set(MERKMALE) or any(s[k] not in n[k] for k in MERKMALE):
        raise ValueError("stimme")
    return {k: s[k] for k in MERKMALE}


def of_name(name, kept=None):
    """A person's traits: those kept for it, else those of its name."""
    return dict(_traits(str(name or "?")), **(kept or {}))


def words(t, li):
    """The traits as words of the language, in the order of MERKMALE."""
    return ", ".join(WORTE[k][t[k]][li] for k in MERKMALE if t.get(k) in WORTE[k])


def choices(li):
    """The lists for the catalog's voice choice: [{k, name, werte: [[id, word]]}]."""
    return [{"k": k, "name": MERKMAL_NAME[k][li], "werte": [[v, WORTE[k][v][li]] for v in data()["npc"][k]]} for k in MERKMALE]


def weiblich(rd, name, sex=""):
    """Whether an NPC is a woman or a girl by its kept traits (or those of its name): the fixed female NPC voice."""
    return _of(rd, name, sex).get("geschlecht") == "weiblich"


def keep(rd):
    """What a campaign carries to its next chapter."""
    return {"npc_stimmen": rd["npc_stimmen"]} if rd.get("npc_stimmen") else {}

