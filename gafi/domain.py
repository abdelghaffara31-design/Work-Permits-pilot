"""Business rules and data model. No UI or persistence dependencies."""
from __future__ import annotations
import calendar, datetime as dt, json, re, uuid
from decimal import Decimal, InvalidOperation, ROUND_FLOOR
from zoneinfo import ZoneInfo

SERVICES = {
    "159": {"extract":"استخراج ترخيص عمل","renew":"تجديد ترخيص عمل"},
    "72": {"recruit":"استقدام عمالة","recruit_fixed":"استقدام محدد المدة","proceed":"السير في الإجراءات","extend":"مد المهلة","extract":"استخراج ترخيص عمل","renew":"تجديد ترخيص عمل","ns_extract":"استخراج ترخيص لغير المساهمين","ns_renew":"تجديد ترخيص لغير المساهمين"},
}
SHAPES_159 = {
 "مساهمة":["مساهم","عضو مجلس إدارة ومساهم","عضو مجلس إدارة","عضو مجلس إدارة منتدب","رئيس مجلس إدارة","رئيس مجلس إدارة ومساهم"],
 "ذات مسؤولية محدودة":["شريك","مدير","مدير وشريك"],
 "شخص واحد":["مدير ومالك الشركة","مدير"],
}
SHAPES_72 = ["مساهمة","ذات مسؤولية محدودة","شركات أشخاص","شخص واحد","أخرى"]
SYSTEMS = {"internal":"استثمار داخلي","free72":"مناطق حرة — قانون 72","free8":"مناطق حرة — قانون 8","investment":"مناطق استثمارية"}
NATIONALITIES = ["مصري","سوري","فلسطيني","عراقي","صيني","أردني","لبناني","هندي","باكستاني","بنغلاديشي","سريلانكي","فلبيني","إندونيسي","ميانماري","نيبالي","تايلاندي","سوداني","ليبي","يمني","مغربي","جزائري","تونسي","سعودي","إماراتي","إيراني","تركي","روسي","ألماني","إيطالي","فرنسي","بريطاني","أمريكي","أخرى"]
SECURITY = ["لم يرد","رقم صادر","موافقة نهائية","نتيجة أخرى","غير منطبق"]
YESNO = ["","نعم","لا","غير منطبق"]
STATUS = ["مسودة","قيد المراجعة","في انتظار نتائج اللجنة","في انتظار نتيجة الاستعلام الأمني","في انتظار نتائج اللجنة والاستعلام الأمني","في انتظار استيفاء مستندات","تم إعداد المستندات","تم التنفيذ"]
ACTIVITIES = [
 "الطاقة الجديدة والمتجددة",
 "الصناعات الثقيلة المحددة والصناعات التكنولوجية دون التجميع أو البرامج والأدوية والصناعات المغذية",
 "التعليم دون الجامعي",
 "التنمية المتكاملة (سياحي – صناعي – عمراني – زراعي)",
 "استصلاح واستزراع الأراضي البور والصحراوية (500 فدان على الأقل وحيازة مستقرة)",
 "إقامة المستشفيات",
 "الفنادق والقرى السياحية (500 غرفة على الأقل والاستثناءات الواردة في الضوابط)",
 "البنية الأساسية",
 "قطاع البترول",
 "تحلية المياه بشكل متكامل",
 "مشروعات المناطق الحرة المتجاوز تصديرها 80% وفق الإثبات",
 "خارج الأغراض المستهدفة",
]
LOCATIONS = ["الجيزة — الواحات البحرية","الجيزة — الصف","الجيزة — العياط","بورسعيد","الإسماعيلية","السويس — شرق القناة","أسوان","مرسى مطروح","جنوب سيناء","شمال سيناء","الوادي الجديد","البحر الأحمر — جنوب سفاجا","الفيوم","بني سويف","المنيا","أسيوط","سوهاج","قنا","الأقصر","خارج الخريطة المستهدفة"]
SCHEMA = {
 "Companies": ["id","law","name","name_normalized","shape","owner_type","founded","system","address","activity","updated_at"],
 "Foreigners": ["id","name","arabic_name","nationality","passport","passport_expiry","updated_at"],
 "Requests": ["id","request_no","revision","law","service","company_id","company_name","request_date","employee_id","employee_name","status","requested_term","created_at","updated_at","payload_json"],
 "Request_Persons": ["id","request_id","foreigner_id","name","arabic_name","nationality","job","passport","is_active","row_order"],
 "Security_Status": ["id","request_id","request_person_id","status","reference","approval_date","annual_executive_security","is_active"],
 "Work_Permits": ["id","request_id","request_person_id","previous_license","previous_expiry","recommended_term","is_active"],
 "Deadlines": ["id","request_id","request_person_id","company_id","foreigner_id","cycle_id","stage","first_start","start","end","security_status","is_active"],
 "Users": ["id","username","display_name","role","password_hash","active","updated_at"],
 "Audit_Log": ["id","request_id","employee_id","employee_name","action","revision","timestamp","note"],
}
NS = uuid.UUID("bcc3794c-c97e-4719-a383-e34454c44eb3")
def uid() -> str: return str(uuid.uuid4())
def stamp() -> str: return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
def today() -> str: return dt.datetime.now(ZoneInfo("Africa/Cairo")).date().isoformat()
def norm(s): return re.sub(r"\s+"," ",str(s or "").strip().lower().translate(str.maketrans("أإآىة","ااايه")))
def stable(kind,*values): return str(uuid.uuid5(NS,kind+"|"+"|".join(norm(x) for x in values)))
def num(value):
    if value is None or str(value).strip()=="": return None
    try:
        d=Decimal(str(value).replace(",","").strip())
        return d if d.is_finite() and d>=0 else None
    except (InvalidOperation,ValueError): return None
def date(value):
    try: return dt.date.fromisoformat(str(value))
    except (ValueError,TypeError): return None
def add_months(value,months):
    d=date(value)
    if not d: return ""
    ym=d.year*12+d.month-1+months
    y,m=divmod(ym,12);m+=1
    return dt.date(y,m,min(d.day,calendar.monthrange(y,m)[1])).isoformat()
def is_ns(d): return d.get("law")=="72" and d.get("service","").startswith("ns_")
def is_recruit(d): return d.get("law")=="72" and d.get("service") in ("recruit","recruit_fixed")
def requires_address(d): return is_ns(d) or is_recruit(d)
def is_renew(d): return d.get("service") in ("renew","ns_renew")
def label(d): return SERVICES.get(d.get("law"),{}).get(d.get("service"),"")
def roles(d):
    shape=d.get("company",{}).get("shape","")
    if d.get("law")=="159": return SHAPES_159.get(shape,[])
    if is_ns(d):
        if shape=="مساهمة":return ["عضو مجلس إدارة","عضو مجلس إدارة منتدب","رئيس مجلس إدارة"]
        if shape in ("ذات مسؤولية محدودة","شركات أشخاص"):return ["مدير"]
        return []
    return []
def empty_person():
    return dict(id=uid(),name="",arabic_name="",nationality="",job="",passport="",passport_expiry="",previous_license="",previous_expiry="",security="لم يرد",security_ref="",security_date="",annual="",first_start="",deadline_start="",cycle_id="",prior_extended="",ownership_clear="",management_right="",experience="",contract="",profession_approval="")
def new_request(user):
    return dict(id=uid(),request_no="",revision=0,law="159",service="extract",request_date=today(),employee_id=user["id"],employee_name=user["display_name"],status="مسودة",
        company=dict(id="",name="",shape="",owner_type="",founded="",system="internal",address="",activity=""),
        people=[empty_person()], capital="",capital_currency="USD",fx_egp_per_usd="",capital_egp="",capital_usd="",used_permits="",egy="",foreign="",egy_pay="",foreign_pay="",
        term="12",executive="",last_committee="",board_end="",started="",social="",wages="",exempt="",recruit_approval="",security_proof="",duration_start="",duration_end="",weight_activity="",weight_location="",weight_100_500=20,
        possession="",company_end="",register_date="",register_renewal="",social_date="",capital_evidence="",notes="",related_request_id="",created_at="")
def clean_persons(d):
    return [p for p in d.get("people",[]) if any(str(p.get(k,"")).strip() for k in ("name","nationality","job","passport"))]
def normalize_request(d):
    c=d["company"]; c["name"]=str(c.get("name","")).strip()
    if not requires_address(d):c["address"]=""
    if not is_ns(d):c["activity"]=""
    if not c.get("id") and c["name"]:c["id"]=stable("company",d["law"],c["name"])
    return d
def cap159(d):
    c=num(d.get("capital"))
    if c is None:return None
    if d.get("capital_currency")=="EGP":
        fx=num(d.get("fx_egp_per_usd"))
        if not fx:return None
        c/=fx
    s=d["company"].get("shape")
    if s not in SHAPES_159:return None
    if c<35000:return 0
    if c<50000:return 1
    if s=="شخص واحد":
        if d["company"].get("owner_type") not in ("طبيعي","اعتباري"):return None
        return 3 if c>=100000 and d["company"]["owner_type"]=="طبيعي" else 2
    return 6 if c>=100000 else 3
def ratio(a,b):
    a,b=num(a),num(b)
    return None if a is None or b is None or a+b==0 else b/(a+b)*100
def labor_result(d):
    a,b=num(d.get("egy")),num(d.get("foreign"));c,e=num(d.get("egy_pay")),num(d.get("foreign_pay"))
    return {"total_people":None if a is None or b is None else a+b,"foreign_pct":ratio(a,b),
            "total_pay":None if c is None or e is None else c+e,"pay_pct":ratio(c,e),
            "people_limit":{"internal":10,"free72":20,"free8":25}.get(d["company"].get("system")),
            "pay_limit":{"internal":30,"free72":35,"free8":35}.get(d["company"].get("system"))}
def ns_weight(d):
    """Four independent components. 100–500 =20 per detailed schedule and static XLS macro; configurable pending final sign-off."""
    c=num(d.get("capital_egp"));n=num(d.get("egy"));shape=d["company"].get("shape")
    minimum={"مساهمة":250000,"ذات مسؤولية محدودة":50000,"شركات أشخاص":300000,"شخص واحد":50000}.get(shape)
    wc=None if c is None or minimum is None or c<minimum else (30 if c>15000000 else 20 if c>5000000 else 15 if c>1000000 else 10)
    wn=None if n is None or n!=n.to_integral_value() else 30 if n>500 else int(d.get("weight_100_500",20)) if n>=100 else 10 if n>=20 else 5 if n>=5 else 0
    a=d.get("weight_activity");l=d.get("weight_location")
    wa=None if a not in ACTIVITIES else 10 if a==ACTIVITIES[-1] else 20
    wl=None if l not in LOCATIONS else 10 if l==LOCATIONS[-1] else 20
    vals=[wc,wn,wa,wl]
    return dict(capital=wc,workers=wn,activity=wa,location=wl,total=None if None in vals else sum(vals),capital_min=minimum)
def ns_three_limit(d):
    c,n=num(d.get("capital_usd")),num(d.get("egy"))
    if c is None or n is None:return None
    for cap,eg,limit in [(100000,100,6),(50000,50,3),(35000,10,1)]:
        if c>=cap and n>=eg:return limit
    return 0
def deadline(p,service):
    if service not in ("proceed","extend"):return {}
    first=p.get("first_start") or (p.get("deadline_start") if service=="proceed" else "")
    start=first if service=="proceed" else add_months(first,6)
    return {"first_start":first or "","start":start or "","end":add_months(first,6 if service=="proceed" else 12),"stage":"1" if service=="proceed" else "2"}
def basic_errors(d):
    err=[];c=d["company"];ps=clean_persons(d)
    if d.get("service") not in SERVICES.get(d.get("law"),{}):err.append("الخدمة غير صحيحة.")
    if not c.get("name","").strip():err.append("اسم الشركة مطلوب.")
    if not date(d.get("request_date")):err.append("تاريخ الطلب غير صحيح.")
    if c.get("shape") not in (SHAPES_159 if d.get("law")=="159" else SHAPES_72):err.append("اختر الشكل القانوني.")
    if d.get("law")=="159" and c.get("shape")=="شخص واحد" and not c.get("owner_type"):err.append("نوع مالك شركة الشخص الواحد مطلوب.")
    if requires_address(d) and not c.get("address","").strip():err.append("عنوان الشركة مطلوب لهذه الخدمة.")
    if is_ns(d) and not c.get("activity","").strip():err.append("نشاط الشركة مطلوب لغير المساهمين.")
    if not ps:err.append("أضف بيانات أجنبي واحد على الأقل.")
    keys=[]
    for i,p in enumerate(ps,1):
        if not all(str(p.get(k,"")).strip() for k in ("name","nationality","job","passport")):err.append(f"السجل {i}: الاسم والجنسية والصفة/الوظيفة والجواز مطلوبة.")
        if (d.get("law")=="159" or is_ns(d)) and p.get("job") not in roles(d):err.append(f"السجل {i}: الصفة لا تتفق مع الشكل القانوني.")
        keys.append(norm(p.get("passport")))
    if len(keys)!=len(set(keys)):err.append("أرقام جوازات مكررة داخل الطلب.")
    return err
def review(d):
    """Errors block document generation, not draft saving. Warnings await owner review."""
    err=basic_errors(d);warn=[];ps=clean_persons(d);s=d.get("service");c=d["company"]
    for field,title in [("egy","عدد العمالة المصرية"),("foreign","عدد العمالة الأجنبية"),("used_permits","عدد التراخيص الحالية")]:
        v=num(d.get(field))
        if d.get(field) not in ("",None) and (v is None or v!=v.to_integral_value()):err.append(f"{title}: يلزم عدد صحيح غير سالب.")
    if d.get("law")=="159":
        limit=cap159(d);used=num(d.get("used_permits"))
        if limit is None or used is None:warn.append("لم يستكمل حساب رأس المال أو التراخيص الحالية.")
        elif s=="extract" and len(ps)>max(0,limit-used):err.append("عدد المطلوب استخراجهم يتجاوز التراخيص المتبقية.")
        foundation=date(c.get("founded"));ref=date(d.get("request_date"))
        if foundation and ref and date(add_months(foundation,12))<ref and not d.get("executive"):warn.append("لم يحدد الموقف التنفيذي لشركة مر على تأسيسها أكثر من عام.")
        if str(d.get("term")) not in ("3","6","12"):err.append("مدة 159 يجب أن تكون 3 أو 6 أو 12 شهرًا.")
        for p in ps:
            if s=="extract" and p.get("security") not in ("رقم صادر","موافقة نهائية"):err.append(f"{p.get('name')}: تحديد نتيجة الأمن المعتمدة للاستخراج مطلوب.")
            if p.get("security")=="رقم صادر" and not p.get("security_ref"):warn.append(f"{p.get('name')}: رقم الصادر غير مسجل.")
            if re.search("فلسطين|عراق",p.get("nationality","")) and p.get("annual")!="نعم":warn.append(f"{p.get('name')}: مراجعة سؤال اللجنة السنوية والأمن (للتسجيل فقط).")
            if s=="renew" and p.get("previous_expiry") and ref and date(p["previous_expiry"]) and (ref-date(p["previous_expiry"])).days>14:warn.append(f"{p.get('name')}: تجاوز 14 يومًا؛ يراجع المسار قبل الإصدار.")
    elif is_ns(d):
        w=ns_weight(d);term=str(d.get("term"))
        if w["total"] is None:err.append("استكمل معايير الوزن النسبي الأربعة ورأس المال المؤهل.")
        elif w["total"]<30:err.append("الوزن النسبي أقل من 30%.")
        if d.get("executive") not in ("لجنة موقف تنفيذي","لجنة بدء نشاط"):err.append("إثبات الجدية بلجنة موقف تنفيذي أو بدء نشاط مطلوب، ولو كانت الشركة حديثة.")
        lc=date(d.get("last_committee"));rd=date(d.get("request_date"))
        if not lc:err.append("تاريخ آخر لجنة مطلوب.")
        elif rd and date(add_months(lc,60))<=rd:err.append("مر خمس سنوات على آخر لجنة؛ يلزم موقف تنفيذي حديث.")
        if c.get("shape")=="مساهمة" and (not date(d.get("board_end")) or (rd and date(d["board_end"])<rd)):err.append("سريان مجلس الإدارة غير مثبت.")
        if term=="12":
            l=labor_result(d)
            if l["foreign_pct"] is None or l["people_limit"] is None:err.append("يلزم استكمال نسبة العمالة ونظام الشركة.")
            elif l["foreign_pct"]>l["people_limit"]:err.append("نسبة العمالة تتجاوز الحد المقرر لمدة سنة.")
        elif term=="36":
            lim=ns_three_limit(d);used=num(d.get("used_permits"))
            if lim is None or used is None:err.append("يلزم رأس المال بالدولار والعمالة المصرية والتراخيص الحالية.")
            elif s=="ns_extract" and len(ps)>max(0,lim-used):err.append("عدد المطلوب استخراجهم يتجاوز استحقاق الثلاث سنوات.")
            elif s=="ns_renew" and len(ps)>lim:err.append("عدد المطلوب تجديدهم يتجاوز استحقاق الثلاث سنوات.")
        else:err.append("مدة غير المساهمين سنة أو ثلاث سنوات فقط.")
        for p in ps:
            if p.get("ownership_clear")!="نعم" or p.get("management_right")!="نعم":err.append(f"{p.get('name')}: إثبات عدم المساهمة/الشراكة/التمثيل وحق الإدارة مطلوب.")
            if s=="ns_extract" and p.get("security")!="موافقة نهائية":err.append(f"{p.get('name')}: الموافقة الأمنية النهائية مطلوبة للاستخراج.")
        warn.append("وزن فئة 100–500 عامل مضبوط على 20% وفق الجدول التفصيلي؛ والخصم من الاستحقاق يحتاج اعتماد تعريف التراخيص الحالية.")
    else:
        l=labor_result(d)
        if s in ("extract","renew","recruit","recruit_fixed"):
            if l["foreign_pct"] is None:warn.append("كشف أعداد العمالة غير مكتمل.")
            elif l["people_limit"] is not None and l["foreign_pct"]>l["people_limit"]:warn.append("نسبة العمالة تتجاوز الحد المبدئي للنظام؛ راجع الاستثناءات.")
            if l["pay_pct"] is None:warn.append("كشف الأجور غير مكتمل.")
            elif l["pay_limit"] is not None and l["pay_pct"]>l["pay_limit"]:warn.append("نسبة الأجور تتجاوز الحد المبدئي؛ راجع الضوابط.")
        if s=="extract":
            for p in ps:
                if p.get("security")!="موافقة نهائية":err.append(f"{p.get('name')}: الموافقة الأمنية النهائية مطلوبة.")
        if s in ("proceed","extend"):
            for p in ps:
                dd=deadline(p,s)
                if not dd["first_start"]:err.append(f"{p.get('name')}: تاريخ بداية المهلة الأولى مطلوب.")
                elif not date(dd["first_start"]):err.append(f"{p.get('name')}: تاريخ بداية المهلة غير صحيح.")
                if p.get("security")=="موافقة نهائية":err.append(f"{p.get('name')}: وردت الموافقة؛ يراجع مسار الاستخراج.")
                if s=="extend":
                    if p.get("prior_extended")=="نعم":err.append(f"{p.get('name')}: سبق مد المهلة؛ إعادة الدورة من البداية عند انتهاء المهلة الثانية.")
                    rd=date(d.get("request_date"))
                    if rd and date(dd["start"]) and rd<date(dd["start"]):err.append(f"{p.get('name')}: المهلة الأولى لم تنته بعد.")
                    if rd and date(dd["end"]) and rd>=date(dd["end"]):err.append(f"{p.get('name')}: انتهت المهلة الثانية؛ تبدأ دورة جديدة.")
            if s=="proceed" and d.get("recruit_approval")!="نعم" and d.get("exempt")!="نعم":warn.append("راجع موافقة الاستقدام أو الإعفاء.")
            if d.get("security_proof")!="نعم":warn.append("إثبات تقديم الاستعلام الأمني لم يسجل.")
        if s=="recruit_fixed" and (not date(d.get("duration_start")) or not date(d.get("duration_end")) or date(d["duration_end"])<date(d["duration_start"])):err.append("حدد فترة الاستقدام المحدد المدة بصورة صحيحة.")
    if is_renew(d):
        for p in ps:
            if not p.get("previous_license"):err.append(f"{p.get('name')}: رقم الترخيص السابق مطلوب للإصدار.")
            if not date(p.get("previous_expiry")):warn.append(f"{p.get('name')}: تاريخ انتهاء الترخيص السابق غير مسجل.")
    return err,warn
def by_row(d,user):
    """Materialize same relational schema for both SQLite and Sheets. IDs are stable."""
    normalize_request(d);now=stamp(); c=d["company"];rid=d["id"]; rows={t:[] for t in SCHEMA}
    rows["Companies"].append({"id":c["id"],"law":d["law"],"name":c["name"],"name_normalized":norm(c["name"]),"shape":c["shape"],"owner_type":c["owner_type"],"founded":c["founded"],"system":c["system"],"address":c["address"],"activity":c["activity"],"updated_at":now})
    rows["Requests"].append(dict(id=rid,request_no=d.get("request_no",""),revision=str(d["revision"]),law=d["law"],service=d["service"],company_id=c["id"],company_name=c["name"],request_date=d["request_date"],employee_id=d["employee_id"],employee_name=d["employee_name"],status=d["status"],requested_term=str(d.get("term","")),created_at=d.get("created_at") or now,updated_at=now,payload_json=json.dumps(d,ensure_ascii=False,separators=(",",":"))))
    seen=set()
    for i,p in enumerate(clean_persons(d),1):
        if not all(str(p.get(k,"")).strip() for k in ("name","nationality","passport","job")):continue
        fid=stable("foreigner",p["nationality"],p["passport"]);pid=rid+":"+p["id"]
        if fid in seen:continue
        seen.add(fid)
        rows["Foreigners"].append(dict(id=fid,name=p["name"],arabic_name=p.get("arabic_name",""),nationality=p["nationality"],passport=p["passport"],passport_expiry=p.get("passport_expiry",""),updated_at=now))
        rows["Request_Persons"].append(dict(id=pid,request_id=rid,foreigner_id=fid,name=p["name"],arabic_name=p.get("arabic_name",""),nationality=p["nationality"],job=p["job"],passport=p["passport"],is_active="1",row_order=str(i)))
        rows["Security_Status"].append(dict(id=pid,request_id=rid,request_person_id=pid,status=p.get("security",""),reference=p.get("security_ref",""),approval_date=p.get("security_date",""),annual_executive_security=p.get("annual",""),is_active="1"))
        if is_renew(d) or d["service"] in ("extract","ns_extract"):
            rows["Work_Permits"].append(dict(id=pid,request_id=rid,request_person_id=pid,previous_license=p.get("previous_license",""),previous_expiry=p.get("previous_expiry",""),recommended_term=str(d.get("term","")),is_active="1"))
        if d["law"]=="72" and d["service"] in ("proceed","extend"):
            dd=deadline(p,d["service"])
            cycle=stable("cycle",c["id"],fid,dd.get("first_start"))
            rows["Deadlines"].append(dict(id=pid,request_id=rid,request_person_id=pid,company_id=c["id"],foreigner_id=fid,cycle_id=cycle,security_status=p.get("security",""),is_active="1",**dd))
    return rows
