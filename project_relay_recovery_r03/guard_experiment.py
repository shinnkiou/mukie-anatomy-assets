"""R03 isolated recovery guard experiment; not production integration."""
import tempfile, zipfile, re, hashlib, json
from pathlib import Path

def reject(f):
    try:
        f()
        return False
    except (ValueError, FileExistsError):
        return True

def claim(root, key, repairs=1):
    if not isinstance(key, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,127}', key):
        raise ValueError('id')
    if type(repairs) is not int or not 0 <= repairs <= 3:
        raise ValueError('repair limit')
    p = (root / key).resolve()
    if root.resolve() not in p.parents:
        raise ValueError('scope')
    p.mkdir(exist_ok=False)
    return p

def verify(p, required):
    with zipfile.ZipFile(p) as z:
        if not required or z.testzip() is not None or len(z.namelist()) != len(set(z.namelist())):
            raise ValueError('archive')
        for n in required:
            if n not in z.namelist() or z.getinfo(n).is_dir() or z.getinfo(n).file_size <= 0:
                raise ValueError('member')
    return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    with tempfile.TemporaryDirectory(prefix='relay_r03_') as td:
        root = Path(td) / 'jobs'
        root.mkdir()
        r = {}
        r['legacy_job_root_escapes_scope'] = root not in (root.resolve() / '../outside').resolve().parents
        r['candidate_rejects_escape'] = reject(lambda: claim(root, '../outside'))
        r['candidate_rejects_negative_limit'] = reject(lambda: claim(root, 'bad', -1))
        r['candidate_rejects_bool_limit'] = reject(lambda: claim(root, 'bad', True))
        p = claim(root, 'job001')
        (p / 'marker').write_text('preserve')
        r['duplicate_rejected_preserved'] = reject(lambda: claim(root, 'job001')) and (p / 'marker').read_text() == 'preserve'
        empty = p / 'empty.zip'
        with zipfile.ZipFile(empty, 'w'):
            pass
        with zipfile.ZipFile(empty) as z:
            r['legacy_crc_accepts_empty'] = z.testzip() is None
        r['candidate_rejects_empty'] = reject(lambda: verify(empty, ['payload.txt']))
        good = p / 'good.zip'
        with zipfile.ZipFile(good, 'w') as z:
            z.writestr('payload.txt', 'relay synthetic result\n')
        r['candidate_accepts_valid_zip'] = len(verify(good, ['payload.txt'])) == 64
        r['candidate_rejects_missing_member'] = reject(lambda: verify(good, ['other.txt']))
        r['candidate_fresh_claim'] = claim(root, 'job002').is_dir()
        print(json.dumps(r, indent=2))
        assert all(r.values())
        print('PASS', len(r), '/', len(r))

if __name__ == '__main__':
    main()
