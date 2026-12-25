"""Check the real FaunaLens entry point, API and portable Keras fixture over HTTP."""

import argparse
import hashlib
import http.client
import json
import math
import re
from pathlib import Path
from urllib.parse import urlsplit

FIXTURES = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "flip-v1"


class CheckFailed(RuntimeError):
    """The host replied but did not serve the expected application contract."""


def require(condition: bool, message: str) -> None:
    if not condition:
        raise CheckFailed(message)


def request(origin: str, path: str, status: int, mime: str = "", photo: bytes | None = None) -> bytes:
    """Avoid redirects so another site cannot accidentally pass a release check."""
    target = urlsplit(origin)
    require(target.scheme == "https" or (target.scheme == "http" and target.hostname == "127.0.0.1"),
            "Require HTTPS or local loopback")
    connection = http.client.HTTPSConnection if target.scheme == "https" else http.client.HTTPConnection
    client = connection(target.hostname, target.port, timeout=30)
    try:
        if photo is None:
            client.request("GET", path)
        else:
            body = (b'--svvi-boundary\r\nContent-Disposition: form-data; name="image"; filename="test.png"\r\n'
                    b'Content-Type: image/png\r\n\r\n' + photo + b'\r\n--svvi-boundary--\r\n')
            client.request("POST", path, body, {"Content-Type": "multipart/form-data; boundary=svvi-boundary"})
        response = client.getresponse()
        require(response.status == status, f"{path} expected {status}, got {response.status}")
        content_type = response.getheader("Content-Type", "").split(";")[0]
        if mime:
            require(content_type == mime, f"{path} unexpected media type {content_type}")
        return response.read()
    finally:
        client.close()


def check_prediction(result: dict, expected: dict, cases: dict) -> None:
    """Use the export's tolerances for every score, including losing classes."""
    for key in ("index", "label", "key"):
        require(result.get(key) == expected[key], f"Wrong {key}")
    scores = result.get("scores")
    require(isinstance(scores, list) and len(scores) == len(expected["scores"]) == 10, "Missing class scores")
    for value, reference in zip(scores, expected["scores"], strict=True):
        require(type(value) in (float, int) and 0 <= value <= 1 and
                abs(value - reference) <= cases["absoluteTolerance"] + cases["relativeTolerance"] * abs(reference),
                "Prediction differs from Keras")
    require(math.isclose(sum(scores), 1.0, abs_tol=1e-5), "Invalid probability sum")
    require(result.get("score") == max(scores) == scores[expected["index"]], "Inconsistent winner")


def smoke(origin: str, revision: str) -> None:
    """Only submit the synthetic fixture. No user uploads are read or logged."""
    cases = json.loads((FIXTURES / "cases.json").read_text(encoding="utf-8"))
    ready = json.loads(request(origin, "/api/ready", 200, "application/json"))
    require(ready["revision"] == revision, f"Expected {revision}, got {ready['revision']}")
    require(ready["manifestSha256"] == cases["manifestSha256"], "Unexpected serving model")
    home = request(origin, "/", 200, "text/html")
    require(b"FaunaLens" in home and request(origin, "/classify/new", 200, "text/html") == home,
            "Missing React shell or refresh route")
    bundle = re.search(rb'src="(/assets/[A-Za-z0-9._-]+\.js)"', home)
    require(bundle is not None, "Missing compiled client")
    require(bool(request(origin, bundle[1].decode(), 200, "text/javascript")), "Empty compiled client")
    require(b"<!doctype" not in request(origin, "/api/unknown", 404).lower(), "API returned the SPA")
    request(origin, "/api/classify", 415, "application/problem+json", b"broken")
    expected = next(item for item in cases["cases"] if item["image"] == "portrait.png")
    photo = (FIXTURES / expected["image"]).read_bytes()
    require(hashlib.sha256(photo).hexdigest() == expected["imageSha256"], "Corrupt portrait fixture")
    result = json.loads(request(origin, "/api/classify", 200, "application/json", photo))
    check_prediction(result, expected, cases)
    print(f"{origin} {revision} passed UI, deep link, API errors and portrait ({result['label']} {result['score']:.2%})")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("origin")
    parser.add_argument("--revision", default="local")
    args = parser.parse_args()
    smoke(args.origin, args.revision)
