"""Bildprüfung and AI mark for Bilder malen / Bilder ändern on this device (Einstellungen → Endpunkte, kind "bild").

The picture comes from an OpenAI-compatible picture endpoint in the home network, which neither checks it nor marks
it. So the panel does both itself before a picture is kept (fixed rules, no switch):
- the image check: a small ViT classifier for nudity (AdamCodd/vit-base-nsfw-detector, int8 ONNX, Apache 2.0,
  ~85 MB, CPU, onnxruntime from the panel's lock file). The file is pinned by its SHA-256; a file that does not match
  is deleted. Without the check there is no picture at all (fail closed, bilder.REFUSED "ohne_pruefung").
- the mark: every picture leaves as our own PNG with "KI-erzeugt" / "KI-bearbeitet" as comment and the IPTC digital
  source type in XMP (trainedAlgorithmicMedia, compositeWithTrainedAlgorithmicMedia for a change).
install.sh fetches the file once (`python3 bildpruefung.py laden`); the panel never downloads at run time.
Journal lines start with "bilder:" and hold fixed words only.
"""
import hashlib
import io
import os
import sys
import threading
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import STATE  # noqa: E402

REPO, REVISION, PFAD = "AdamCodd/vit-base-nsfw-detector", "8587de998f441aac03fdd57a85d2e4cb808c7d64", "onnx/model_quantized.onnx"
SHA256 = "432763a6899ebc418c55f784b98f90565e5fc694c778d2ffcb0294b12f6a7404"
GROESSE = 88500985
URL = f"https://huggingface.co/{REPO}/resolve/{REVISION}/{PFAD}"
DIR = os.path.join(STATE, "bildpruefung")
DATEI = os.path.join(DIR, "model_quantized.onnx")
SEITE = 384                # the classifier's input (ViTImageProcessor: 384 x 384, mean 0.5, std 0.5)
MAX_PIXELS = 2048 * 2048 * 2
AI_TEXT = "KI-erzeugt / AI-generated"
AI_TEXT_EDIT = "KI-bearbeitet / AI-edited"
XMP = ('<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
       '<rdf:Description xmlns:Iptc4xmpExt="http://iptc.org/std/Iptc4xmpExt/2008-02-29/" '
       'Iptc4xmpExt:DigitalSourceType="http://cv.iptc.org/newscodes/digitalsourcetype/{kind}"/>'
       '</rdf:RDF></x:xmpmeta>')

_session = []
_lock = threading.Lock()


def _hash(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for part in iter(lambda: f.read(1 << 20), b""):
            h.update(part)
    return h.hexdigest()


def da(path=DATEI):
    """The checked classifier file is there."""
    return os.path.isfile(path) and os.path.getsize(path) == GROESSE


def laden(path=DATEI, url=URL):
    """Fetches the classifier once (only when missing) and keeps it only when its SHA-256 matches."""
    if da(path) and _hash(path) == SHA256:
        return True
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    tmp = path + ".tmp"
    try:
        with urllib.request.urlopen(url, timeout=60) as r, open(tmp, "wb") as f:   # noqa: S310 - fixed https URL
            n = 0
            for part in iter(lambda: r.read(1 << 20), b""):
                n += len(part)
                if n > GROESSE:
                    raise ValueError("size")
                f.write(part)
        if _hash(tmp) != SHA256:
            raise ValueError("sha256")
        os.replace(tmp, path)
        print("bilder: pruefung geladen", flush=True)
        return True
    except (OSError, ValueError) as e:
        print("bilder: pruefung nicht geladen", type(e).__name__, flush=True)
        try:
            os.remove(tmp)
        except OSError:
            pass
        return False


def anteil(im, path=DATEI):
    """The classifier's share for "nsfw" (0..1) for a Pillow image, or None when the checker is missing."""
    import numpy as np
    with _lock:
        if not _session:
            if not da(path):
                return None
            import onnxruntime
            so = onnxruntime.SessionOptions()
            so.intra_op_num_threads = 2
            _session.append(onnxruntime.InferenceSession(path, sess_options=so, providers=["CPUExecutionProvider"]))
        s = _session[0]
    x = np.asarray(im.convert("RGB").resize((SEITE, SEITE)), dtype=np.float32) / 255.0
    x = ((x - 0.5) / 0.5).transpose(2, 0, 1)[None]
    logits = s.run(None, {s.get_inputs()[0].name: x})[0][0]
    e = np.exp(logits - logits.max())
    return float((e / e.sum())[1])   # labels: 0 sfw, 1 nsfw


def fertig(raw, edited=False, check=None):
    """The endpoint's picture (PNG, JPEG or WebP bytes) -> (our own PNG with the AI marks, width, height, nsfw share
    or None without the check). Raises ValueError for anything that is not a picture of a sane size."""
    from PIL import Image, PngImagePlugin
    Image.MAX_IMAGE_PIXELS = MAX_PIXELS
    try:
        im = Image.open(io.BytesIO(raw))
        if im.format not in ("PNG", "JPEG", "WEBP") or im.width * im.height > MAX_PIXELS:
            raise ValueError("no picture")
        im.load()
    except (OSError, SyntaxError, Image.DecompressionBombError):
        raise ValueError("no picture")
    im = im.convert("RGB")
    share = (check or anteil)(im)
    meta = PngImagePlugin.PngInfo()
    meta.add_text("Software", "Spark")
    meta.add_text("Comment", AI_TEXT_EDIT if edited else AI_TEXT)
    meta.add_itxt("XML:com.adobe.xmp", XMP.format(kind="compositeWithTrainedAlgorithmicMedia" if edited
                                                  else "trainedAlgorithmicMedia"))
    out = io.BytesIO()
    im.save(out, "PNG", pnginfo=meta, optimize=True)
    return out.getvalue(), im.width, im.height, share


if __name__ == "__main__":
    if sys.argv[1:] == ["laden"]:
        sys.exit(0 if laden() else 1)
    print("usage: bildpruefung.py laden", file=sys.stderr)
    sys.exit(2)
