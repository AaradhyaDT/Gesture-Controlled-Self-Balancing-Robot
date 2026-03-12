import os
root = r"d:\SBR\V6"
out_path = os.path.join(root, "SBRMerged_V6.md")
with open(out_path, "w", encoding="utf-8") as out:
    out.write("# Gesture-Controlled Self-Balancing Robot — V6 Complete Code\n")
    out.write("This file contains every source file from the V6 directory (logs excluded).\n\n")
    for fname in sorted(os.listdir(root)):
        if fname == "SBRMerged_V6.md":
            continue
        if fname.lower().endswith(".log"):
            continue
        path = os.path.join(root, fname)
        if not os.path.isfile(path):
            continue
        ext = os.path.splitext(fname)[1].lower()
        lang = 'text'
        if ext == '.py': lang = 'python'
        elif ext == '.ino': lang = 'c'
        elif ext == '.json': lang = 'json'
        elif ext == '.m': lang = 'matlab'
        out.write(f"## {fname}\n")
        out.write(f"```{lang}\n")
        with open(path, 'r', errors='ignore') as f:
            out.write(f.read())
        out.write("\n```\n\n")
