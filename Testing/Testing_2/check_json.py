import json
path = r'd:\SBR\V6\config.json'
with open(path) as f:
    s = f.read()
print('len', len(s))
lines = s.splitlines()
for i, line in enumerate(lines, start=1):
    if i == 34:
        print('line34:', repr(line))
        break
print('char492 segment', repr(s[480:520]))
try:
    json.loads(s)
    print('OK')
except Exception as e:
    print('error', e)
