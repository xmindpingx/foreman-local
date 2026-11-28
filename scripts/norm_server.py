import pathlib, sys
r = pathlib.Path(sys.argv[1]) / "server"
t = r / "test"
files = list(r.glob("*.js")) + list(r.glob("*.sh"))
if t.is_dir():
    files += list(t.glob("*.js")) + list(t.glob("*.sh"))
# expo app tests live under the run folder's __tests__ (not server/)
app_tests = pathlib.Path(sys.argv[1]) / "__tests__"
if app_tests.is_dir():
    files += list(app_tests.glob("*.js"))
for p in files:
    try:
        s = p.read_text()
    except Exception:
        continue
    if "\n" not in s.strip() and "\\n" in s:  # one-line file with literal backslash-n escapes
        s = s.replace("\\n", "\n").replace("\\t", "\t")
        if p.suffix == ".sh":
            s = s.replace('\\"', '"')
        p.write_text(s)
if t.is_dir():
    for p in list(t.glob("*.test.cjs")) + list(t.glob("*.test.mjs")):
        dst = p.with_name(p.name[:-4] + ".js")
        if not dst.exists():
            p.rename(dst)
