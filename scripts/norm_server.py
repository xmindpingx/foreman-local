import pathlib, sys
r = pathlib.Path(sys.argv[1]) / "server"
for p in list(r.glob("*.js")) + list((r / "test").glob("*.js")):
    try:
        t = p.read_text()
    except Exception:
        continue
    if "\n" not in t.strip() and "\\n" in t:  # one-line file with literal backslash-n escapes
        p.write_text(t.replace("\\n", "\n").replace("\\t", "\t"))
t = r / "test"
if t.is_dir():
    for p in list(t.glob("*.test.cjs")) + list(t.glob("*.test.mjs")):
        dst = p.with_name(p.name[:-4] + ".js")
        if not dst.exists():
            p.rename(dst)
