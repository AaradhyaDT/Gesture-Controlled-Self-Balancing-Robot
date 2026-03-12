import os
root = r"d:\SBR\V6"
print('list dir', os.listdir(root))
out = []
out.append("# header")
for fname in sorted(os.listdir(root)):
    print('processing', fname)
    if fname == 'SBRMerged_V6.md':
        continue
    path = os.path.join(root, fname)
    print('path', path, 'isfile', os.path.isfile(path))
    if not os.path.isfile(path):
        continue
    ext = os.path.splitext(fname)[1].lower()
    print('ext', ext)
    out.append(fname)
with open(os.path.join(root, 'SBRMerged_V6.md'), 'w', encoding='utf-8') as f:
    f.write("\n".join(out))
