"""Agent 0: local evidence indexing and retrieval."""
import argparse
import hashlib
import json
import math
import re
import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path
from urllib.error import URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile

ROOT = Path(__file__).resolve().parent
TEXT_EXTENSIONS = {".md", ".rst", ".txt", ".json", ".cpp", ".cc", ".c", ".h", ".hpp"}
SUPPORTED = TEXT_EXTENSIONS | {".pdf", ".docx"}
MAX_CHARS = 1600


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


OLLAMA = build_opener(ProxyHandler({}), NoRedirect())


def read_document(path):
    extension = path.suffix.lower()
    if extension == ".pdf":
        process = subprocess.run(
            ["pdftotext", "-layout", "-enc", "UTF-8", str(path), "-"],
            capture_output=True,
        )
        diagnostics = process.stderr.decode(errors="replace").strip()
        if process.returncode:
            raise ValueError(f"Unable to extract {path}: {diagnostics or process.returncode}")
        if process.stderr:
            print(f"{path.name}: {diagnostics}", file=sys.stderr)
        for page, content in enumerate(process.stdout.decode("utf-8").split("\f"), 1):
            yield "page", page, content.splitlines()
    elif extension == ".docx":
        with ZipFile(path) as archive:
            document = ElementTree.fromstring(archive.read("word/document.xml"))
        namespace = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
        for number, paragraph in enumerate(document.findall(".//w:p", namespace), 1):
            content = "".join(node.text or "" for node in paragraph.findall(".//w:t", namespace))
            yield "paragraph", number, [content]
    else:
        yield "line", 1, path.read_text(encoding="utf-8-sig").splitlines()


def chunks(path):
    for kind, first, lines in read_document(path):
        buffered = []
        length = 0
        start = first
        for number, line in enumerate(lines, first):
            location = number if kind == "line" else first
            parts = [line[offset:offset + MAX_CHARS] for offset in range(0, len(line), MAX_CHARS)] or [""]
            for part in parts:
                if buffered and length + len(part) + 1 > MAX_CHARS:
                    yield kind, start, previous, "\n".join(buffered).strip()
                    buffered = []
                    length = 0
                if not buffered:
                    start = location
                buffered.append(part)
                length += len(part) + 1
                previous = location
        if buffered:
            yield kind, start, previous, "\n".join(buffered).strip()


def ollama(endpoint, payload=None):
    request = Request(
        f"http://127.0.0.1:11434/api/{endpoint}",
        data=None if payload is None else json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        with OLLAMA.open(request, timeout=120) as response:
            return json.load(response)
    except URLError as error:
        raise ValueError(f"Local Ollama {endpoint} failed. Check the service and installed model. {error}") from error


def model_digest(model):
    for entry in ollama("tags")["models"]:
        if entry["name"] in {model, f"{model}:latest"}:
            details = ollama("show", {"model": model})
            if details.get("remote_model") or details.get("remote_host") or model.endswith("-cloud") or ":cloud" in model:
                raise ValueError("Agent 0 requires a local embedding model")
            return entry["digest"]
    raise ValueError(f"Model {model!r} is missing. Download it with ollama pull {model}.")


def embed(model, passages):
    vectors = ollama("embed", {"model": model, "input": passages, "truncate": False})["embeddings"]
    if len(vectors) != len(passages):
        raise ValueError("Ollama returned an unexpected embedding count")
    return vectors


def corpus(sources):
    paths = set()
    for source in sources:
        if not source.exists():
            raise ValueError(f"Source is missing: {source}")
        candidates = source.rglob("*") if source.is_dir() else [source]
        paths.update(path.resolve() for path in candidates if path.is_file() and path.suffix.lower() in SUPPORTED)
    return sorted(paths)


def pilot_sources():
    sources = [
        ROOT / "data/ardupilot/libraries/AP_Math",
    ]
    return [p for p in sources if p.exists()]


def ardupilot_revisions(sources):
    checkout = ROOT / "data/ardupilot"
    if any(path.is_relative_to(ROOT / "data/ardupilot-arming") for path in sources):
        checkout = ROOT / "data/ardupilot-arming"
    if not any(path.is_relative_to(checkout) for path in sources):
        return {}

    pinned = "321896137f54315a77b847999ed5cfbc343fd7e4"
    if not (checkout / ".git").exists():
        return {path: pinned for path in sources if path.is_relative_to(checkout)}

    try:
        def git(*args):
            return subprocess.check_output(
                ["git", "-C", str(checkout), *args],
                encoding="utf-8",
                stderr=subprocess.DEVNULL,
            )

        revision = git("rev-parse", "HEAD").strip()
        tracked = set(git("ls-files", "-z").split("\0"))
        modified = set(git("diff", "--name-only", "-z", "HEAD").split("\0"))
        return {checkout / name: revision for name in tracked - modified if name}
    except Exception:
        return {path: pinned for path in sources if path.is_relative_to(checkout)}


def file_sha256(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def index(args):
    sources = corpus(args.sources or pilot_sources())
    if not sources:
        raise ValueError("No supported files found")
    revisions = ardupilot_revisions(sources)
    digest = model_digest(args.model) if args.model else ""
    args.db.parent.mkdir(parents=True, exist_ok=True)
    indexed = 0
    documents = 0
    with closing(sqlite3.connect(args.db)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("DROP TABLE IF EXISTS evidence")
        db.execute("DROP TABLE IF EXISTS metadata")
        db.execute("""CREATE VIRTUAL TABLE evidence USING fts5(
            title, excerpt, source UNINDEXED, sha256 UNINDEXED, revision UNINDEXED,
            kind UNINDEXED, first UNINDEXED, last UNINDEXED, vector UNINDEXED,
            tokenize="unicode61 tokenchars '_'"
        )""")
        db.execute("CREATE TABLE metadata(model TEXT, digest TEXT)")
        db.execute("INSERT INTO metadata VALUES (?, ?)", (args.model, digest))
        for path in sources:
            checksum = file_sha256(path)
            passages = [chunk for chunk in chunks(path) if chunk[3]]
            if file_sha256(path) != checksum:
                raise ValueError(f"Source changed during extraction: {path}")
            if not passages:
                print(f"Skipped {path}: no extractable text", file=sys.stderr)
                continue
            documents += 1
            for offset in range(0, len(passages), 16):
                batch = passages[offset:offset + 16]
                vectors = embed(args.model, [chunk[3] for chunk in batch]) if args.model else [None] * len(batch)
                db.executemany(
                    "INSERT INTO evidence VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    [(path.name, body, str(path), checksum, revisions.get(path), kind, first, last, json.dumps(vector))
                     for (kind, first, last, body), vector in zip(batch, vectors)],
                )
                indexed += len(batch)
        if not indexed:
            raise ValueError("No extractable passages found")
        if args.model and model_digest(args.model) != digest:
            raise ValueError("The embedding model changed during indexing. Rebuild the index.")
    print(json.dumps({"documents": documents, "chunks": indexed, "model": args.model, "db": str(args.db)}))


def cosine(left, right):
    return sum(a * b for a, b in zip(left, right, strict=True)) / (math.hypot(*left) * math.hypot(*right))


def retrieve(db_path, query, top_k=5, source_contains=""):
    """Return ranked excerpts and citations for Agents 1 and 2."""
    if top_k < 1:
        raise ValueError("top_k must be positive")
    terms = re.findall(r"\w+", query.casefold())
    if not terms:
        raise ValueError("Provide at least one search term")
    with closing(sqlite3.connect(f"{db_path.resolve().as_uri()}?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        db.execute("BEGIN")
        model, digest = db.execute("SELECT model, digest FROM metadata").fetchone()
        match = " OR ".join(f'"{term}"' for term in dict.fromkeys(terms))
        lexical = db.execute(
            """SELECT rowid FROM evidence
               WHERE evidence MATCH ? AND instr(lower(source), lower(?)) > 0
               ORDER BY bm25(evidence), rowid LIMIT ?""",
            (match, source_contains, max(50, top_k)),
        ).fetchall()
        rankings = [[row["rowid"] for row in lexical]]
        if model:
            if model_digest(model) != digest:
                raise ValueError("The embedding model changed. Rebuild the index.")
            query_vector, = embed(model, [query])
            semantic = sorted(
                db.execute(
                    "SELECT rowid, vector FROM evidence WHERE instr(lower(source), lower(?)) > 0",
                    (source_contains,),
                ),
                key=lambda row: cosine(query_vector, json.loads(row["vector"])),
                reverse=True,
            )
            rankings.append([row["rowid"] for row in semantic[:max(50, top_k)]])
        scores = {}
        for ranking in rankings:
            for rank, rowid in enumerate(ranking, 1):
                scores[rowid] = scores.get(rowid, 0) + 1 / (60 + rank)
        results = []
        for rowid in sorted(scores, key=lambda key: (-scores[key], key))[:top_k]:
            row = dict(db.execute(
                "SELECT source, sha256, revision, kind, first, last, excerpt FROM evidence WHERE rowid = ?", (rowid,)
            ).fetchone())
            excerpt = row.pop("excerpt")
            identity = json.dumps([row, excerpt], sort_keys=True).encode("utf-8")
            results.append({
                "evidence_id": hashlib.sha256(identity).hexdigest(),
                "citation": row,
                "excerpt": excerpt,
                "score": scores[rowid],
            })
        return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=ROOT / "data" / "agent0.sqlite")
    commands = parser.add_subparsers(dest="command", required=True)
    ingest = commands.add_parser("index", help="Rebuild the index from files or directories")
    ingest.add_argument("sources", nargs="*", type=Path, help="Default: the AP_Math pilot corpus")
    ingest.add_argument("--model", help="Locally installed Ollama embedding model for hybrid retrieval")
    search = commands.add_parser("query", help="Return ranked excerpts as JSON")
    search.add_argument("query")
    search.add_argument("--top-k", type=int, default=5)
    search.add_argument("--source-contains", default="", help="Limit results to source paths containing this text")
    args = parser.parse_args()
    try:
        if args.command == "index":
            index(args)
        else:
            print(json.dumps(retrieve(args.db, args.query, args.top_k, args.source_contains), indent=2))
    except (OSError, ValueError, sqlite3.Error, subprocess.CalledProcessError, BadZipFile, ElementTree.ParseError) as error:
        parser.exit(1, f"Agent 0: {error}\n")


if __name__ == "__main__":
    main()

