"""Token-based DOCX generation; separate files can be replaced without touching business rules."""
from io import BytesIO
from pathlib import Path
from copy import deepcopy
import re, zipfile
from docx.oxml.ns import qn
from .domain import date
from docx import Document
from .domain import clean_persons,is_ns,is_renew,review,labor_result,ns_weight,label
BASE=Path(__file__).resolve().parent.parent/"master_forms"
PENDING={"72_nonshare_extract.docx","72_nonshare_renew.docx"}
def fmt(v):return "—" if v is None or v=="" else str(v)
def percent(v):return "—" if v is None else f"{v:.2f}%"
def terms(d):
    return {"3":"ثلاثة أشهر","6":"ستة أشهر","12":"عام واحد","36":"ثلاث سنوات"}.get(str(d.get("term")),"عام واحد")
def plan(d):
    ps=clean_persons(d);s=d["service"];law=d["law"]
    if is_ns(d):return [("72_nonshare_renew.docx" if is_renew(d) else "72_nonshare_extract.docx",ps)]
    if law=="159":
        if s=="renew":return [("159_renew_individual.docx",[p]) for p in ps]
        out=[]
        for sec,suffix in [("رقم صادر","issued"),("موافقة نهائية","final")]:
            members=[p for p in ps if p.get("security")==sec]
            if members:out.append((f"159_extract_{'group' if len(members)>1 else 'individual'}_{suffix}.docx",members))
        return out
    if s=="recruit_fixed":return [(f"72_recruit_fixed_original_{'group' if len(ps)>1 else 'individual'}.docx",ps)]
    if s=="recruit":return [(f"72_recruit_{'group' if len(ps)>1 else 'individual'}.docx",ps)]
    if s=="proceed":return [(f"72_proceed_{'group' if len(ps)>1 else 'individual'}.docx",ps)]
    if s=="extend":return [("72_extend.docx",ps)]
    if s in ("extract","renew"):
        if d.get("started")=="لا":return [(f"72_{s}_prestart.docx",ps)]
        if s=="extract" and len(ps)==1 and ps[0].get("proceed_letter_date"):return [("72_extract_individual_proceeded.docx",ps)]
        return [(f"72_{s}_{'group' if len(ps)>1 else 'individual'}.docx",ps)]
    return []
def context(d,ps,signer):
    c=d["company"];p=ps[0] if ps else {};lr=labor_result(d);w=ns_weight(d) if is_ns(d) else {}
    values=dict(company=c["name"],shape=c["shape"],law=d["law"],company_address=c.get("address",""),activity=c.get("activity",""),request_no=d.get("request_no",""),request_date=d["request_date"],name=p.get("name",""),arabic_name=p.get("arabic_name") or p.get("name",""),nationality=p.get("nationality",""),job=p.get("job",""),passport=p.get("passport",""),passport_expiry=p.get("passport_expiry",""),previous_license=p.get("previous_license",""),previous_expiry=p.get("previous_expiry",""),security_date=p.get("security_date",""),security_ref=p.get("security_ref",""),security_status=p.get("security",""),term=terms(d),count=str(len(ps)),signer_name=signer,employee_name=d.get("employee_name",""),service=label(d),egy=fmt(d.get("egy")),foreign=fmt(d.get("foreign")),total_people=fmt(lr["total_people"]),egy_pay=fmt(d.get("egy_pay")),foreign_pay=fmt(d.get("foreign_pay")),total_pay=fmt(lr["total_pay"]),foreign_pct=percent(lr["foreign_pct"]),pay_pct=percent(lr["pay_pct"]),security_dates="، ".join(sorted(set(p.get("security_date") for p in ps if p.get("security_date")))) or "—",duration_start=d.get("duration_start",""),duration_end=d.get("duration_end",""),weight_total=fmt(w.get("total")),weight_capital=fmt(w.get("capital")),weight_workers=fmt(w.get("workers")),weight_activity=fmt(w.get("activity")),weight_location=fmt(w.get("location")),capital_egp=d.get("capital_egp",""),capital_usd=d.get("capital_usd",""),last_committee=d.get("last_committee",""),executive=d.get("executive",""),notes=d.get("notes",""))
    def display_date(v):
        dd=date(v);return f"{dd.day}/{dd.month}/{dd.year}" if dd else ""
    def combined(a,b):return f"{fmt(a)}/{fmt(b)}"
    def license_no(p):
        return " / ".join(x for x in (p.get("previous_license",""),p.get("previous_license_secondary","")) if x)
    sd=date(d.get("social_date"));rd=date(d.get("request_date"))
    values.update(shape_short={"مساهمة":"ش.م.م","ذات مسؤولية محدودة":"ش.ذ.م.م","شركات أشخاص":"شركات أشخاص","شخص واحد":"شخص واحد","أخرى":"أخرى"}.get(c.get("shape"),c.get("shape","")),
        investment_law="قانون الاستثمار رقم 8 لسنة 1997" if c.get("system")=="free8" else "قانون الاستثمار",
        term_word={"3":"ثلاثة أشهر","6":"ستة أشهر","12":"عام","36":"ثلاث سنوات"}.get(str(d.get("term")),"عام"),
        request_date_display=display_date(d.get("request_date")),insurance_year=str(sd.year) if sd else "",
        security_dates_display="، ".join(display_date(v) for v in sorted({q.get("security_date") for q in ps if date(q.get("security_date"))})),
        proceed_letter_date_display=display_date(p.get("proceed_letter_date")),previous_license_secondary=p.get("previous_license_secondary",""),
        foreign_and_total=combined(d.get("foreign"),lr.get("total_people")),foreign_pay_and_total=combined(d.get("foreign_pay"),lr.get("total_pay")))
    for key,person in [("first",ps[0] if ps else {}),("last",ps[-1] if ps else {})]:
        for name in ("name","nationality","job","passport"):values[key+"_"+name]=person.get(name,"")
        values[key+"_license"]=license_no(person)
    return values
TOKEN=re.compile(r"\{\{\s*([A-Za-z_][A-Za-z0-9_]*)\s*\}\}")
def replace_text_span(par, start, end, new):
    # Replace only token text nodes; preserve all unrelated formatting/paragraphs,
    # field codes, tabs, breaks and drawings from the original.
    ts=par._p.xpath(".//w:t");pos=0;written=False
    for t in ts:
        txt=t.text or "";a,b=pos,pos+len(txt);pos=b
        if a>=end or b<=start:continue
        left=txt[:max(0,start-a)];right=txt[max(0,end-a):] if b>end else ""
        t.text=left+(new if not written else "")+right;t.set(qn("xml:space"),"preserve");written=True
def replace_par(p,values):
    ts=p._p.xpath(".//w:t");old="".join(t.text or "" for t in ts)
    for m in reversed(list(TOKEN.finditer(old))):
        key=m.group(1)
        if key not in values:continue
        val=values[key]
        # Empty optional secondary license, signer and other optional fields remain blank.
        replace_text_span(p,m.start(),m.end(),str(val) if val is not None else "")
def all_pars(container):
    for p in container.paragraphs:yield p
    seen=set()
    for t in container.tables:
        for row in t.rows:
            for cell in row.cells:
                if cell._tc in seen:continue
                seen.add(cell._tc)
                yield from all_pars(cell)
def render_template(path,d,ps,signer=""):
    doc=Document(path);values=context(d,ps,signer)
    for t in doc.tables:
        for row in list(t.rows):
            txt=" ".join(c.text for c in row.cells)
            if "{{row_" not in txt and "{{license_row_" not in txt:continue
            license_mode="{{license_row_" in txt
            data=[]
            for i,p in enumerate(ps,1):
                if license_mode:
                    for number in (p.get("previous_license"),p.get("previous_license_secondary")):
                        if number:data.append(dict(license_row_no=i,license_row_number=number,license_row_name=p.get("name",""),license_row_nationality=p.get("nationality","")))
                else:data.append({"row_no":i,**{"row_"+k:v for k,v in p.items()}})
            parent=row._tr.getparent();pos=parent.index(row._tr)
            for i,rv in enumerate(data):
                clone=deepcopy(row._tr);parent.insert(pos+i,clone)
            parent.remove(row._tr)
            repeat=[r for r in t.rows if any("{{row_" in c.text or "{{license_row_" in c.text for c in r.cells)]
            for rr,rv in zip(repeat,data):
                seen=set()
                for c in rr.cells:
                    if c._tc in seen:continue
                    seen.add(c._tc)
                    for pp in all_pars(c):replace_par(pp,{**values,**rv})
            break
    for p in all_pars(doc):replace_par(p,values)
    for sec in doc.sections:
        for c in (sec.header,sec.footer,sec.first_page_header,sec.first_page_footer,sec.even_page_header,sec.even_page_footer):
            # Avoid creating header/footer parts that did not exist in the source.
            if c.is_linked_to_previous:continue
            for p in all_pars(c):replace_par(p,values)
    remaining=[p.text for p in all_pars(doc) if TOKEN.search(p.text)]
    if remaining:raise ValueError("يوجد حقل غير مربوط في القالب: "+remaining[0][:100])
    b=BytesIO();doc.save(b);return b.getvalue()
def bundle(d,signer="",base=BASE):
    errors,_=review(d)
    if errors:raise ValueError("لا يمكن تجهيز المستندات قبل استيفاء المراجعة.")
    entries=plan(d);missing=[n for n,_ in entries if not (Path(base)/n).is_file()]
    if not entries:raise ValueError("لا يوجد قالب لهذه الحالة.")
    if missing:raise FileNotFoundError("القالب غير متاح: "+", ".join(missing))
    out=BytesIO()
    with zipfile.ZipFile(out,"w",zipfile.ZIP_DEFLATED) as z:
        for i,(name,ps) in enumerate(entries,1):
            z.writestr(f"{i:02d}_{name}",render_template(Path(base)/name,d,ps,signer))
    return out.getvalue()
