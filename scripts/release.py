"""Build the reproducible, self-contained Colab entry point and source ZIP."""

import argparse
import ast
import base64
import hashlib
import json
import zipfile
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILES = """README.md CLAUDE.md SECURITY.md CONTRIBUTING.md CHANGELOG.md Makefile
.editorconfig .gitignore .gitattributes .github/pull_request_template.md
.github/ISSUE_TEMPLATE/bug.md docs/operations.md docs/architecture.md docs/testing.md
pyproject.toml requirements.lock scripts/release.py scripts/publish.py scripts/check.sh
tests/test_studio.py tests/test_spiral.py tests/test_backup.py
src/pocketstudio/__init__.py src/pocketstudio/__main__.py src/pocketstudio/core.py
src/pocketstudio/cli.py src/pocketstudio/agent.py src/pocketstudio/research.py
src/pocketstudio/media.py src/pocketstudio/net.py src/pocketstudio/spiral.py
src/pocketstudio/github.py src/pocketstudio/CLAUDE.md""".split()


def listing():
    return {name: (ROOT / name).read_text(encoding="utf-8") for name in sorted(FILES)}


def notebook(files):
    packed = json.dumps(files, sort_keys=True, separators=(",", ":")).encode()
    payload = base64.b64encode(zlib.compress(packed, 9)).decode()
    checksum = hashlib.sha256(packed).hexdigest()
    cells = []

    def add(text, md=False):
        text = text.strip() + "\n"
        if not md:
            ast.parse(text)
        cells.append(
            {
                "cell_type": "markdown" if md else "code",
                "source": text.splitlines(True),
                "metadata": {"id": f"ps03-{len(cells):02}"},
                **({} if md else {"outputs": [], "execution_count": None}),
            }
        )

    add(
        """# Pocket Studio · 0.3
**First run** • Choose CPU. Run 1, then 3 for a free 12-second preview. Use 2 first if you want files in Drive.
**Returning** • Run 1 → 2 → 5 → 6 before changing anything if you use encrypted backups. Run one session at a time.
**No automatic spend** • Live drafts and video submissions require separate typed approval. Leave all paid controls blank for free tests. Never type a secret in a cell, a topic or a note. Use the key icon in a private notebook.
[Guide](https://github.com/OMKAR-G-7/PocketStudio/blob/main/docs/operations.md) · [Source](https://github.com/OMKAR-G-7/PocketStudio)""",
        True,
    )
    add(
        """#@title 1 · Load and verify the public release (embedded fallback)
import base64, hashlib, io, json, os, subprocess, sys, tempfile, urllib.request, zipfile, zlib
from pathlib import Path
from IPython.display import Video, display
use_github = True #@param {type:"boolean"}
REPO = "OMKAR-G-7/PocketStudio"
payload = "@@PAYLOAD@@"
expected = "@@SHA@@"
def unpack():
    raw = zlib.decompress(base64.b64decode(payload))
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("Broken notebook. Download a clean copy.")
    files = json.loads(raw)
    if use_github:
        try:
            url = "https://codeload.github.com/" + REPO + "/zip/refs/heads/main"
            with urllib.request.urlopen(url, timeout=12) as response:
                archive = response.read(2500001)
            if len(archive)>2500000: raise ValueError()
            with zipfile.ZipFile(io.BytesIO(archive)) as src:
                if sum(x.file_size for x in src.infolist())>5000000: raise ValueError()
                live={name:src.read("PocketStudio-main/"+name).decode("utf-8") for name in files}
            if live != files: raise ValueError()
            print("GitHub files verified against this release.")
            return live
        except Exception:
            print("Remote unavailable or different version. Using the embedded release.")
    return files
app = Path(tempfile.mkdtemp(prefix="pocketstudio-"))
for name, value in unpack().items():
    target = (app/name).resolve()
    if not target.is_relative_to(app):raise ValueError("Unexpected path.")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(value,encoding="utf-8")
home = app/"demo"
python = Path(sys.executable)
backup = ""
def studio(*args):
    action=args[0]
    env={k:os.environ[k] for k in ("HOME","PATH","LANG","LC_ALL","TMPDIR","SSL_CERT_FILE","HTTPS_PROXY","https_proxy","NO_PROXY","no_proxy") if k in os.environ}
    env["PYTHONPATH"]=str(app/"src")
    keys=[]
    sync_args=[]
    if action in ("quote","generate","resume","discover"):keys.append("SPIRAL_API_KEY")
    if action=="draft":keys.append("ANTHROPIC_API_KEY")
    if action=="youtube":keys.append("YOUTUBE_API_KEY")
    if backup and action not in ("youtube","discover","doctor"):
        sync_args=["--repo",backup]
        keys.append("POCKET_BACKUP_KEY")
        if action!="status":keys.append("GH_TOKEN")
    if keys:
        from google.colab import userdata
        for key in keys:
            try:env[key]=userdata.get(key)
            except Exception:print("Missing or inaccessible Colab secret:",key);return False
    result=subprocess.run([str(python),"-m","pocketstudio","--home",str(home),*sync_args,*args],
                         cwd=app,env=env,text=True,capture_output=True)
    print(result.stdout if result.returncode==0 else ("Operation stopped. "+result.stderr[-480:]))
    return result.returncode==0
def play(job,kind="preview"):
    path=home/"media"/job/(kind+".mp4")
    if path.is_file() and path.stat().st_size<8000000:
        display(Video(str(path),embed=True,width=260))
    else:print("Open in Drive:",path)
studio("doctor")""".replace("@@PAYLOAD@@", payload).replace("@@SHA@@", checksum)
    )
    add("""#@title 2 · Optional Drive storage (before working)
connect_drive = False #@param {type:"boolean"}
if connect_drive:
    from google.colab import drive
    drive.mount("/content/drive")
    home=Path("/content/drive/MyDrive/PocketStudio/v3")
    studio("status")
else: print("Drive skipped. Local jobs are temporary.")""")
    add("""#@title 3 · No-key offline storyboard
if studio("demo"):play("demo-1")""")
    add("""#@title 4 · Research a public topic and preview the concept
job = "moon-01" #@param {type:"string"}
topic = "lunar eclipse" #@param {type:"string"}
if studio("research",job,topic) and studio("preview",job):play(job)""")
    add(
        """### Optional tools
Only run 5 if you want Claude, Spiral, or encrypted sync. Install from the pinned lock in a fresh virtual environment. This uses downloads and free runtime resources. **Step 6 writes ciphertext to a public branch.** Skip it for Drive-only storage. No YouTube upload happens here.""",
        True,
    )
    add("""#@title 5 · Install optional SDKs
install_sdks = False #@param {type:"boolean"}
if install_sdks:
    import venv
    venv.create(app/"env",with_pip=True)
    candidate=app/"env/bin/python"
    subprocess.run([str(candidate),"-m","pip","install","--quiet","-r",str(app/"requirements.lock")],check=True)
    subprocess.run([str(candidate),"-m","pip","check"],check=True)
    python=candidate
    studio("doctor")""")
    add("""#@title 6 · Optional encrypted restore and backup (read the guide first)
sync_repo = "" #@param {type:"string"}
if sync_repo and input("Type SYNC to enable public encrypted snapshots in "+sync_repo+": ")=="SYNC":
    backup=sync_repo
    if not studio("sync"):
        print("Resolve the sync error before creating jobs. Run with an empty sync_repo to disable.")
else:
    backup=""
    print("Using local or Drive storage only.")""")
    add("""#@title 7 · Optional operations (one selection per run)
action = "status" #@param ["status","show","research","preview","context","lesson","youtube","discover","draft","quote","generate","resume","import-v2"]
job_id = "moon-01" #@param {type:"string"}
text = "" #@param {type:"string"}
# text = topic for research/youtube, lesson, preferences, or an existing run UUID for resume.
if action in ("status","discover"):studio(action)
elif action=="import-v2":studio(action,"/content/drive/MyDrive/PocketStudio")
elif action=="context":studio(action,"preferences",text)
elif action in ("lesson","youtube"):studio(action,text)
elif action=="research":studio(action,job_id,text)
elif action=="preview":
    if studio(action,job_id):play(job_id)
elif action in ("show","quote"):studio(action,job_id)
elif action in ("draft","generate","resume"):
    if home==app/"demo":print("Connect Drive in step 2 and select a saved job first.")
    elif action=="draft":
        if input("Send context to Anthropic for one billable turn? Type DRAFT: ")=="DRAFT":
            studio("draft",job_id,"--approve-claude")
    elif action=="generate":
        if studio("show",job_id):
            approval=input("Billable clip. Enter the quote code or leave blank to cancel: ")
            if approval:
                limit=input("Maximum estimated USD (actual charge may differ): ")
                if limit and studio("generate",job_id,"--approve",approval,"--max-usd",limit):play(job_id,"final")
    elif studio("resume",job_id,*(["--attach",text] if text.strip() else [])):play(job_id,"final")""")
    add(
        """**Save and close** • Confirm your MP4 in Google Drive under My Drive / PocketStudio / v3 / media / job ID. After interruption, reopen the same release, reconnect storage and use status → resume. Never resubmit an uncertain job. Clear cell outputs before sharing. Keep your copy private.""",
        True,
    )
    return (
        json.dumps(
            dict(
                nbformat=4,
                nbformat_minor=4,
                metadata={
                    "kernelspec": {"name": "python3", "display_name": "Python 3"},
                    "colab": {"name": "PocketStudio.ipynb"},
                },
                cells=cells,
            ),
            indent=1,
        )
        + "\n"
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    files = listing()
    data = notebook(files)
    p = ROOT / "PocketStudio.ipynb"
    if args.check:
        if p.read_text() != data:
            raise SystemExit("Rebuild the notebook with python scripts/release.py")
        print("Notebook is current.")
        return
    p.write_text(data)
    files[p.name] = data
    (ROOT / "dist").mkdir(exist_ok=True)
    with zipfile.ZipFile(ROOT / "dist/PocketStudio-0.3.0.zip", "w", zipfile.ZIP_DEFLATED) as out:
        for name, value in files.items():
            out.writestr("PocketStudio-0.3.0/" + name, value)


if __name__ == "__main__":
    main()
