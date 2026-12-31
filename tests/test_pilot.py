import unittest, tempfile, zipfile
from pathlib import Path
from io import BytesIO
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from openpyxl import load_workbook
from docx import Document
from gafi.domain import *
from gafi.storage import SQLiteStore,save_request,Conflict
from gafi.auth import hash_password,verify_password
from gafi.excel import template,read_workers
from gafi.templates import plan,bundle,render_template,BASE,TOKEN,all_pars
U={"id":"test","display_name":"موظف تجريبي"}
def specimen(law="159",service="extract",n=1):
    d=new_request(U);d.update(law=law,service=service,request_date="2027-01-01",capital="100000",started="نعم",social="نعم",wages="نعم",social_date="2026-12-25",used_permits="0",egy="100",foreign="2",egy_pay="100000",foreign_pay="10000",term="12",executive="لجنة موقف تنفيذي",last_committee="2026-01-01",board_end="2029-01-01",recruit_approval="نعم",security_proof="نعم",capital_egp="20000000",capital_usd="100000",weight_activity=ACTIVITIES[0],weight_location=LOCATIONS[0],duration_start="2027-01-01",duration_end="2027-06-30")
    d["company"].update(name="شركة اختبار افتراضية",shape="مساهمة",address="عنوان اختبار",activity="نشاط اختبار",founded="2026-01-01")
    d["people"]=[]
    for i in range(n):
        p=empty_person();p.update(name=f"TEST WORKER {chr(65+i%26)} {chr(65+i//26)}",arabic_name="عامل اختبار",nationality="صيني",job="عضو مجلس إدارة" if law=="159" or service.startswith("ns_") else "عامل",passport=f"TEST{i+1:05}",security="موافقة نهائية" if service not in ("proceed","extend") else "لم يرد",security_date="2026-12-01",previous_license=f"OLD-{i}",previous_expiry="2026-12-31",ownership_clear="نعم",management_right="نعم",first_start="2026-07-01" if service=="extend" else "2027-01-01",prior_extended="لا")
        d["people"].append(p)
    return d
class TestPilot(unittest.TestCase):
    def test_auth(self):
        h=hash_password("test password");self.assertTrue(verify_password("test password",h));self.assertFalse(verify_password("bad",h))
    def test_159_thresholds_roles(self):
        d=specimen()
        for c,a in [(34999,0),(35000,1),(50000,3),(100000,6)]:
            d["capital"]=str(c);self.assertEqual(cap159(d),a)
        self.assertEqual(len(roles(d)),6)
        d["company"]["shape"]="ذات مسؤولية محدودة";self.assertEqual(len(roles(d)),3)
        d["company"]["shape"]="شخص واحد";self.assertEqual(len(roles(d)),2)
    def test_conditional_fields(self):
        for law,service,expected in [("159","extract",False),("72","recruit",True),("72","ns_extract",True),("72","renew",False)]:
            d=specimen(law,service);self.assertEqual(requires_address(d),expected);normalize_request(d);self.assertEqual(bool(d["company"]["address"]),expected);self.assertEqual(bool(d["company"]["activity"]),service.startswith("ns_"))
    def test_excel_25(self):
        w=load_workbook(BytesIO(template()));s=w.active
        for i in range(25):
            for j,x in enumerate([f"TEST {i}","صيني","عامل",f"000{i:04}"],1):s.cell(i+2,j,x)
        b=BytesIO();w.save(b);b.seek(0);p=read_workers(b)
        self.assertEqual(len(p),25);self.assertEqual(p[0]["passport"],"0000000")
    def test_weight(self):
        d=specimen("72","ns_extract");self.assertEqual(ns_weight(d)["total"],90);self.assertEqual(ns_three_limit(d),6);self.assertEqual(review(d)[0],[])
        d["weight_100_500"]=15;self.assertEqual(ns_weight(d)["total"],85)
    def test_deadline(self):
        self.assertEqual(add_months("2026-08-31",6),"2027-02-28")
        d=specimen("72","extend");self.assertEqual(review(d)[0],[]);p=d["people"][0]
        self.assertEqual(deadline(p,"extend")["end"],"2027-07-01")
        d["request_date"]="2027-07-01";self.assertFalse(review(d)[0]);self.assertTrue(review(d)[1])
        d["request_date"]="2026-12-31";self.assertFalse(review(d)[0])
        p["first_start"]="";p["deadline_start"]="";self.assertFalse(review(d)[0])
        p["prior_extended"]="نعم";self.assertTrue(review(d)[0])
    def test_all_forms(self):
        seen=set()
        for law,services in SERVICES.items():
            for service in services:
                for n in (1,3):
                    d=specimen(law,service,n)
                    if service.startswith("ns_") or service=="recruit_fixed":
                        self.assertFalse((BASE/plan(d)[0][0]).exists())
                        continue
                    for f,ps in plan(d):
                        raw=render_template(BASE/f,d,ps)
                        doc=Document(BytesIO(raw));self.assertFalse(any(TOKEN.search(p.text) for p in all_pars(doc)));seen.add(f)
        d=specimen("159","extract",3)
        for n in (1,3):
            d=specimen("159","extract",n)
            for p in d["people"]:p["security"]="رقم صادر"
            for f,ps in plan(d):render_template(BASE/f,d,ps);seen.add(f)
        d=specimen("72","extract");d["people"][0]["proceed_letter_date"]="2026-08-01"
        for f,ps in plan(d):render_template(BASE/f,d,ps);seen.add(f)
        self.assertEqual(seen,{p.name for p in BASE.glob("*.docx")})
    def test_bundle_25(self):
        d=specimen("72","extract",25)
        d["request_no"]="WP-2027-00001"
        z=zipfile.ZipFile(BytesIO(bundle(d)));doc=Document(BytesIO(z.read(z.namelist()[0])))
        text="\n".join(p.text for p in all_pars(doc))
        self.assertIn("TEST WORKER Y A",text);self.assertIn("TEST00025",text)
    def test_concurrency_revision_idempotency(self):
        with tempfile.TemporaryDirectory() as t:
            repo=SQLiteStore(Path(t)/"test.db")
            ds=[specimen() for _ in range(5)]
            with ThreadPoolExecutor(max_workers=5) as ex:out=list(ex.map(lambda d:save_request(repo,d,U),ds))
            self.assertEqual(len({d["request_no"] for d in out}),5)
            old=out[0];copy=deepcopy(old);old["notes"]="first";op=uid()
            result=save_request(repo,old,U,op);self.assertEqual(result,save_request(repo,old,U,op))
            with self.assertRaises(Conflict):save_request(repo,copy,U)
            self.assertEqual(len(repo.snapshot()["Requests"]),5)
    def test_extension_conflict(self):
        with tempfile.TemporaryDirectory() as t:
            repo=SQLiteStore(Path(t)/"test.db");save_request(repo,specimen("72","extend"),U)
            with self.assertRaises(Conflict):save_request(repo,specimen("72","extend"),U)
    def test_validation_zero_and_roles(self):
        d=specimen("72","recruit");d["egy"]="0";d["egy_pay"]="0";self.assertTrue(review(d)[0])
        d["started"]="لا";d["executive"]="غير منطبق";self.assertTrue(person_errors(d))
        d["people"][0]["job"]="مدير عام";self.assertFalse(review(d)[0])
    def test_exchange_verified(self):
        d=specimen();d.update(capital="3500000",capital_currency="EGP",fx_egp_per_usd="50",fx_date="2026-12-31",fx_source="TEST",fx_confirmed="نعم")
        self.assertEqual(capital_usd159(d),70000);self.assertFalse(review(d)[0])
        d["fx_confirmed"]="لا";self.assertTrue(review(d)[0])
    def test_restore_company(self):
        d=specimen("72","recruit")
        with tempfile.TemporaryDirectory() as t:
            repo=SQLiteStore(Path(t)/"test.db");save_request(repo,d,U);snap=repo.snapshot()
            new=specimen("72","renew");new["egy"]="";new["foreign"]="";new["egy_pay"]="";new["foreign_pay"]=""
            restore_company(new,snap["Companies"][0],snap["Requests"])
            self.assertEqual(new["egy"],"100");self.assertEqual(new["egy_pay"],"100000");self.assertEqual(new["foreign_pay"],"10000")
    def test_identity(self):
        d=specimen();p=d["people"][0];f={**p,"name":"OTHER PERSON"}
        self.assertTrue(identity_errors(d,[f]))
        p.update(identity_confirmed="نعم",identity_reason="تم التحقق من اختلاف كتابة الاسم")
        self.assertFalse(identity_errors(d,[f]))
        self.assertEqual(identity_conflicts(p,[dict(p)])[1],True)
    def test_incomplete_gate(self):
        d=specimen();d["company"]["founded"]="";self.assertTrue(company_errors(d))
        d=specimen();d["people"][0]["passport"]="";self.assertTrue(person_errors(d))
        d=specimen();d["capital"]="";self.assertTrue(review(d)[0])
if __name__=="__main__":unittest.main()
