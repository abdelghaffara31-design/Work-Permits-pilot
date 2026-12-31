"""Build sanitized, editable pilot masters reflecting supplied forms (no real personal data)."""
from pathlib import Path
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm,Pt
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.enum.table import WD_TABLE_ALIGNMENT
BASE=Path(__file__).resolve().parent.parent/"master_forms"
def bits(p,center=False,bold=False):
    p.alignment=WD_ALIGN_PARAGRAPH.CENTER if center else WD_ALIGN_PARAGRAPH.RIGHT
    p.paragraph_format.space_after=Pt(6);p.paragraph_format.line_spacing=1.18
    pr=p._p.get_or_add_pPr();b=OxmlElement("w:bidi");pr.append(b)
    for r in p.runs:
        r.font.name="Arial";r.font.size=Pt(13);r.bold=bold
        rpr=r._r.get_or_add_rPr();f=rpr.rFonts
        if f is not None:f.set(qn("w:cs"),"Arial")
        rtl=OxmlElement("w:rtl");rpr.append(rtl)
def para(d,t,center=False,bold=False):
    p=d.add_paragraph(t);bits(p,center,bold);return p
def doc():
    d=Document();s=d.sections[0];s.page_width=Cm(21);s.page_height=Cm(29.7);s.top_margin=Cm(1.8);s.bottom_margin=Cm(1.8);s.left_margin=Cm(1.8);s.right_margin=Cm(1.8)
    p=s.header.paragraphs[0];p.text="مركز خدمات المستثمرين — مسودة للمراجعة";bits(p,True,True)
    p=s.footer.paragraphs[0];p.text="نسخة تجريبية — غير معتمدة للإصدار الرسمي";bits(p,True)
    return d
def table(d,headers,values):
    t=d.add_table(rows=2,cols=len(headers));t.style="Table Grid";t.alignment=WD_TABLE_ALIGNMENT.CENTER
    pr=t._tbl.tblPr;v=OxmlElement("w:bidiVisual");pr.append(v)
    for row,array in zip(t.rows,[headers,values]):
        for cell,value in zip(row.cells,array):
            cell.text=value
            for p in cell.paragraphs:bits(p,True,row is t.rows[0])
    return t
def people(d,renew=False):
    headers=["م","الاسم","الجنسية","الصفة / الوظيفة","رقم جواز السفر"]+ (["رقم الترخيص السابق"] if renew else [])
    row=["{{row_no}}","{{row_name}}","{{row_nationality}}","{{row_job}}","{{row_passport}}"]+(["{{row_previous_license}}"] if renew else [])
    table(d,headers,row)
def wages(d):
    para(d,"كشف العمالة والأجور:",bold=True)
    table(d,["عمالة مصرية","عمالة أجنبية","إجمالي العمالة","نسبة العمالة"],["{{egy}}","{{foreign}}","{{total_people}}","{{foreign_pct}}"])
    table(d,["أجور المصريين","أجور الأجانب","إجمالي الأجور","نسبة الأجور"],["{{egy_pay}}","{{foreign_pay}}","{{total_pay}}","{{pay_pct}}"])
def signer(d):
    para(d,"وتفضلوا بقبول فائق الاحترام،،،");para(d,"رئيس الإدارة المركزية");para(d,"لمركز خدمات المستثمرين بالسادس من أكتوبر");para(d,"{{signer_name}}")
def greeting(d,recipient="السيد / مدير مكتب تراخيص عمل الأجانب"):
    para(d,recipient,bold=True);para(d,"مبنى الهيئة");para(d,"تحية طيبة وبعد،،،")
def annex(d,renew=False):
    d.add_page_break();para(d,"كشف بيانات الأجانب المرفق",True,True);para(d,"شركة / {{company}} — طلب رقم {{request_no}}");people(d,renew)
def save(d,n):d.save(BASE/n)
def run():
    BASE.mkdir(exist_ok=True)
    for group in (False,True):
        for final in (False,True):
            d=doc();greeting(d)
            if group:
                para(d,"أتشرف بالإحاطة بأن شركة / {{company}} ({{shape}}) المنشأة وفقًا للقانون 159 لسنة 1981 قد تقدمت بطلب لاستخراج تراخيص عمل للسادة الآتي بيانهم:")
                people(d)
            else:para(d,"أتشرف بالإحاطة بأن شركة / {{company}} المنشأة وفقًا للقانون 159 لسنة 1981 قد تقدمت بطلب لاستخراج ترخيص عمل للسيد / {{name}}، {{nationality}} الجنسية، ويحمل جواز سفر رقم {{passport}} للعمل في وظيفة / {{job}}.")
            para(d,"علمًا بأنه قد تم استطلاع رأي جهات الأمن وليس لديها مانع من استخراج الترخيص." if final else "علمًا بأنه قد تم استطلاع رأي جهات الأمن حيث ورد رقم صادر أمن قومي ورقم أمني للأمن الوطني.")
            para(d,"برجاء التفضل باتخاذ اللازم نحو إصدار تراخيص العمل للمذكورين لمدة {{term}} وفقًا للقواعد والتعليمات المعمول بها لدى سيادتكم في هذا الشأن.")
            signer(d);save(d,f"159_extract_{'group' if group else 'individual'}_{'final' if final else 'issued'}.docx")
    d=doc();greeting(d);para(d,"أتشرف بالإحاطة بأن شركة / {{company}} المنشأة وفقًا للقانون 159 لسنة 1981 قد تقدمت بطلب لتجديد ترخيص عمل رقم {{previous_license}}، والخاص بالسيد / {{name}}، {{nationality}} الجنسية، والذي يشغل وظيفة / {{job}}.");para(d,"أرجو التفضل باتخاذ اللازم نحو تجديد ترخيص العمل المشار إليه لمدة {{term}} وفقًا للقواعد والتعليمات المعمول بها لديكم.");signer(d);save(d,"159_renew_individual.docx")
    for group in (False,True):
        for fixed in (False,True):
            d=doc();greeting(d,"السيد / مدير إدارة التراخيص بالعمل للأجانب")
            para(d,"وزارة القوى العاملة والهجرة — شارع يوسف عباس، مدينة نصر")
            para(d,"يرجى التفضل بالإحاطة بأن شركة / {{company}} ({{shape}}) المنشأة وفقًا لأحكام قانون الاستثمار تقدمت بطلب لاستقدام عدد {{count}} أجنبي للبلاد، وفقًا للبيانات الآتية:")
            if group:people(d)
            else:
                for t in ["الاسم باللغة الأجنبية: {{name}}","الاسم باللغة العربية: {{arabic_name}}","الجنسية: {{nationality}}","رقم جواز السفر: {{passport}}","الوظيفة: {{job}}"]:para(d,t)
            para(d,"عنوان المنشأة بالأراضي المصرية: {{company_address}}.")
            if fixed:para(d,"فترة الاستقدام المحددة: من {{duration_start}} إلى {{duration_end}}.")
            para(d,"برجاء التفضل بالتنبيه باتخاذ اللازم في ضوء القواعد والتعليمات المعمول بها في هذا الشأن.");signer(d);para(d,"المرفقات: صور جوازات السفر.")
            save(d,f"72_{'recruit_fixed' if fixed else 'recruit'}_{'group' if group else 'individual'}.docx")
        d=doc()
        for ix,recipient in enumerate(["السيد / مدير مكتب تراخيص عمل الأجانب","السيد / رئيس قسم جوازات الاستثمار"]):
            if ix:d.add_page_break()
            greeting(d,recipient);para(d,"بناءً على الطلب المقدم بتاريخ {{request_date}} من شركة / {{company}} ({{shape}}) المنشأة وفقًا لأحكام قانون الاستثمار بشأن التوصية باستخراج تراخيص عمل:")
            if group:people(d)
            else:para(d,"للسيد / {{name}}، {{nationality}} الجنسية، للعمل بالشركة في وظيفة / {{job}}، جواز سفر رقم {{passport}}.")
            para(d,"أرجو الإحاطة بأن الهيئة ليس لديها مانع من قيام الشركة بالسير في إجراءات استخراج تراخيص العمل للمذكورين ومنحهم إقامة مؤقتة لمدة ستة أشهر، وذلك لحين ورود نتيجة الاستعلام الأمني عنهم، وفقًا للقواعد والتعليمات المعمول بها لديكم في هذا الشأن.")
            if ix:para(d,"وبشرط اطلاع سيادتكم على الإيصال الدال على قيام الشركة بالسير في إجراءات استخراج ترخيص العمل.")
            signer(d)
        save(d,f"72_proceed_{'group' if group else 'individual'}.docx")
        for renew in (False,True):
            d=doc();title="تجديد" if renew else "استخراج"
            para(d,"مذكرة",True,True);para(d,"للعرض على السيد الأستاذ رئيس المركز بشأن",True);para(d,f"التوصية ب{title} تراخيص عمل",True,True)
            para(d,"بتاريخ {{request_date}} تقدمت شركة / {{company}} ({{shape}}) المنشأة وفقًا لأحكام قانون الاستثمار بطلب التوصية ب"+title+" عدد {{count}} ترخيص عمل.")
            if group:people(d,renew)
            else:para(d,"للسيد / {{name}} ({{nationality}} الجنسية) والذي يشغل وظيفة / {{job}}، رقم جواز السفر {{passport}}."+( " رقم ترخيص العمل السابق {{previous_license}}." if renew else ""))
            para(d,"تمت مراجعة المستندات المقدمة من الشركة كما يلي:");wages(d)
            if not renew:para(d,"ورود نتائج الاستعلام الأمني بالموافقة ({{security_dates}}).")
            para(d,"صورة من تراخيص العمل السابقة." if renew else "صور جوازات السفر.")
            para(d,"وفي ضوء ما تقدم تُعرض التوصية المرفقة للاعتماد بعد مراجعة المستندات والضوابط.");para(d,"مدير عام الخدمات")
            d.add_page_break();greeting(d);para(d,"أتشرف بالإحاطة بأن شركة / {{company}} المنشأة وفقًا لأحكام قانون الاستثمار تقدمت بطلب "+title+" عدد {{count}} ترخيص عمل وفقًا للبيان التالي:")
            if group:people(d,renew)
            else:para(d,"السيد / {{name}} ({{nationality}} الجنسية)، وظيفة {{job}}"+("، ترخيص سابق رقم {{previous_license}}." if renew else "، جواز سفر {{passport}}."))
            para(d,"برجاء التفضل باتخاذ اللازم نحو "+title+" تراخيص العمل المشار إليها لمدة {{term}} وفقًا للقواعد والتعليمات المعمول بها لدى سيادتكم.");signer(d)
            if group:annex(d,renew)
            save(d,f"72_{'renew' if renew else 'extract'}_{'group' if group else 'individual'}.docx")
    d=doc()
    for i,r in enumerate(["السيد / مدير مكتب تراخيص العمل للأجانب","السيد / مدير الجهة المختصة"]):
        if i:d.add_page_break()
        greeting(d,r);para(d,"بالإشارة إلى الطلب المقدم من شركة / {{company}} ({{shape}}) المنشأة وفقًا لأحكام قانون الاستثمار بشأن التوصية بمد مهلة السير في إجراءات استخراج ترخيص العمل للسادة:")
        people(d);para(d,"يرجى التفضل بالإحاطة بأن الموافقة الأمنية لا زالت قيد البحث ولم ترد حتى تاريخه.");signer(d)
    save(d,"72_extend.docx")
if __name__=="__main__":run()
