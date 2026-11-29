import tempfile, unittest, zipfile, json, hashlib
from pathlib import Path
from virtual_runner_candidate import run, SCHEMA_VERSION, RUNNER_KEY

def job(key, actions, **kw):
    return dict(schema_version=SCHEMA_VERSION, command_id=key, project_key="synthetic", runner=RUNNER_KEY, actions=actions, required_output="result.txt", **kw)

write=dict(type="WRITE_TEXT",path="result.txt",text="synthetic")
pack=dict(type="PACKAGE_ZIP",path="RESULTS.zip",include=["result.txt"])

class Regression(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name)
    def tearDown(self):
        self.tmp.cleanup()
    def test_success_readback(self):
        r=run(job("good",[write,pack]),self.root)
        self.assertEqual(r["final_status"],"SUCCESS")
        p=self.root/"good"
        with zipfile.ZipFile(p/"attempt_01"/"RESULTS.zip") as z:
            self.assertEqual(z.read("result.txt"),b"synthetic")
        for f in json.loads((p/"final"/"artifact_manifest.json").read_text())["files"]:
            self.assertEqual(hashlib.sha256((p/"final"/f["path"]).read_bytes()).hexdigest(),f["sha256"])
    def test_duplicate(self):
        run(job("same",[write]),self.root)
        p=self.root/"same"/"final"/"result.json"
        before=p.read_bytes()
        with self.assertRaises(FileExistsError): run(job("same",[write]),self.root)
        self.assertEqual(p.read_bytes(),before)
    def test_bad_id(self):
        with self.assertRaises(ValueError): run(job("../outside",[write]),self.root)
    def test_bad_limit(self):
        for v in (-1,True,4,"1"):
            with self.assertRaises(ValueError): run(job("bad",[write],auto_repair_limit=v),self.root)
    def test_empty_zip(self):
        r=run(job("empty",[write,dict(type="PACKAGE_ZIP",include=[])]),self.root)
        self.assertEqual(r["final_status"],"FAILED")
    def test_missing(self):
        r=run(job("missing",[dict(type="WRITE_TEXT",path="other",text="x")]),self.root)
        self.assertEqual(r["final_status"],"FAILED")
    def test_repair(self):
        r=run(job("repair",[dict(type="VALIDATE_NONZERO",path="result.txt"),pack],repair_hint="CREATE_MISSING_REQUIRED_OUTPUT"),self.root)
        self.assertEqual(r["successful_attempt"],2)
        self.assertEqual(r["failures"][0]["status"],"RESOLVED")
        self.assertEqual(r["repair_plans"][0]["status"],"APPLIED")
    def test_archive_stale(self):
        r=run(job("stale",[write,pack,dict(type="WRITE_TEXT",path="result.txt",text="changed")]),self.root)
        self.assertEqual(r["final_status"],"FAILED")

if __name__=="__main__": unittest.main()
