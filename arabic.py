"""Arabic question support without any model or network access.

The sources are English, so an Arabic question is turned into an English query with a
glossary of disease names and question words (Modern Standard and Egyptian forms).
Words that are neither in the glossary nor common function words become an unknown
marker, so a question that mentions something we can't map ends up refused instead of
being answered from a loosely related topic.
"""
import re
from itertools import product

AR = re.compile(r"[\u0600-\u06FF]")
_MARKS = re.compile(r"[\u064B-\u0652\u0640]")        # diacritics and tatweel
UNKNOWN = "zzunknown"


def has_arabic(text):
    return bool(AR.search(text))


def norm(s):
    s = _MARKS.sub("", s)
    s = re.sub("[أإآٱ]", "ا", s)
    return s.replace("ى", "ي").replace("ة", "ه").replace("ؤ", "و").replace("ئ", "ي")


def words(s):
    return re.findall(r"[\u0621-\u064A]+|[A-Za-z0-9][A-Za-z0-9'-]*", norm(s))


_PREFIX = ("وال", "بال", "فال", "كال", "لل", "ال", "و", "ب", "ل", "ف", "ك")
_SUFFIX = ("ها", "هم", "ه", "ك", "ي")


def variants(t):
    """The word as written, minus common prefixes and pronoun endings."""
    out = {t}
    for p in _PREFIX:
        if t.startswith(p) and len(t) - len(p) >= 2:
            out.add(t[len(p):])
    for v in list(out):
        for s in _SUFFIX:
            if v.endswith(s) and len(v) - len(s) >= 3:
                out.add(v[:-len(s)])
    return out


# --- diseases and body terms: Arabic -> words as they appear in MedlinePlus titles -------------
TOPICS = {
    "السكري": "diabetes", "السكر": "diabetes", "مرض السكر": "diabetes", "داء السكري": "diabetes",
    "ضغط الدم": "high blood pressure", "ارتفاع ضغط الدم": "high blood pressure",
    "الضغط": "high blood pressure", "انخفاض ضغط الدم": "low blood pressure",
    "الربو": "asthma", "حساسية الصدر": "asthma",
    "الزهايمر": "alzheimer", "الخرف": "dementia", "باركنسون": "parkinson", "الشلل الرعاش": "parkinson",
    "الصرع": "epilepsy", "السكتة الدماغية": "stroke", "الجلطة الدماغية": "stroke",
    "النوبة القلبية": "heart attack", "الازمة القلبية": "heart attack", "الجلطة القلبية": "heart attack",
    "جلطة الدم": "blood clots", "الجلطات": "blood clots", "الجلطة": "blood clots",
    "فقر الدم": "anemia", "الانيميا": "anemia", "فقر الدم المنجلي": "sickle cell disease",
    "الثلاسيميا": "thalassemia", "الهيموفيليا": "hemophilia",
    "النقرس": "gout", "داء النقرس": "gout",
    "الجلوكوما": "glaucoma", "المياه الزرقاء": "glaucoma", "الزرق": "glaucoma",
    "المياه البيضاء": "cataract", "الماء الابيض": "cataract", "الكتاراكت": "cataract",
    "الصدفية": "psoriasis", "الاكزيما": "eczema", "حب الشباب": "acne", "الطفح الجلدي": "rash",
    "الذئبة": "lupus", "الذئبة الحمراء": "lupus",
    "التصلب المتعدد": "multiple sclerosis", "التصلب اللويحي": "multiple sclerosis",
    "السل": "tuberculosis", "الدرن": "tuberculosis", "الملاريا": "malaria",
    "الالتهاب الرئوي": "pneumonia", "التهاب رئوي": "pneumonia", "الانفلونزا": "flu",
    "نزلة البرد": "common cold", "الزكام": "common cold", "كورونا": "covid-19", "كوفيد": "covid-19",
    "الايدز": "hiv", "فيروس نقص المناعة": "hiv",
    "التهاب الكبد": "hepatitis", "الالتهاب الكبدي": "hepatitis", "فيروس سي": "hepatitis c",
    "حصوات الكلى": "kidney stones", "حصى الكلى": "kidney stones", "الحصوات": "kidney stones",
    "هشاشه العظام": "osteoporosis", "التهاب المفاصل": "arthritis", "الروماتويد": "rheumatoid arthritis",
    "الاكتئاب": "depression", "القلق": "anxiety", "الفصام": "schizophrenia",
    "اضطراب ثنائي القطب": "bipolar disorder", "التوحد": "autism", "فرط الحركه": "adhd",
    "الصداع النصفي": "migraine", "الشقيقه": "migraine", "الصداع": "headache",
    "الحصبه": "measles", "الحصبه الالمانيه": "rubella", "الجدري المائي": "chickenpox",
    "العنقز": "chickenpox", "الحزام الناري": "shingles", "السعال الديكي": "whooping cough",
    "شلل الاطفال": "polio", "التهاب السحايا": "meningitis", "الكزاز": "tetanus", "داء الكلب": "rabies",
    "الزائده الدوديه": "appendicitis", "التهاب الزائده": "appendicitis", "الفتق": "hernia",
    "السرطان": "cancer", "سرطان الثدي": "breast cancer", "سرطان الرئه": "lung cancer",
    "سرطان القولون": "colorectal cancer", "سرطان البروستاتا": "prostate cancer",
    "سرطان الجلد": "skin cancer", "سرطان الدم": "leukemia", "اللوكيميا": "leukemia",
    "الكوليسترول": "cholesterol", "السمنه": "obesity", "زيادة الوزن": "overweight",
    "الجنف": "scoliosis", "توقف التنفس اثناء النوم": "sleep apnea", "انقطاع النفس": "sleep apnea",
    "التليف الكيسي": "cystic fibrosis", "بطانه الرحم المهاجره": "endometriosis",
    "عرق النسا": "sciatica", "هنتنغتون": "huntington", "مرض لايم": "lyme disease",
    "الغده الدرقيه": "thyroid", "الفشل الكلوي": "kidney failure", "تليف الكبد": "cirrhosis",
    "الحساسيه": "allergy", "الجيوب الانفيه": "sinusitis", "التهاب الجيوب الانفيه": "sinusitis",
    "التهاب اللوزتين": "tonsillitis", "القولون العصبي": "irritable bowel syndrome",
    "مرض كرون": "crohn", "التهاب القولون": "colitis", "القرحه": "ulcer", "قرحه المعده": "stomach ulcer",
    "الارتجاع": "gerd", "ارتجاع المريء": "gerd", "الحمي": "fever", "السعال": "cough", "الكحه": "cough",
    "الم الظهر": "back pain", "الاسهال": "diarrhea", "الامساك": "constipation",
    "امراض القلب": "heart diseases", "القلب": "heart", "قصور القلب": "heart failure",
    "الشرايين التاجيه": "coronary artery disease", "الكلي": "kidney", "الكبد": "liver",
    "الرئه": "lung", "الرئتين": "lung", "الجلد": "skin", "العظام": "bone", "الاسنان": "tooth",
    "تسوس الاسنان": "tooth decay", "التهاب اللثه": "gum disease", "الحمل": "pregnancy",
    "سن اليأس": "menopause", "انقطاع الطمث": "menopause", "العقم": "infertility",
    "البروستاتا": "prostate", "الجرب": "scabies", "القمل": "head lice", "تساقط الشعر": "hair loss",
    "الارق": "insomnia", "فقدان الذاكره": "memory loss", "الدوالي": "varicose veins",
    "الانسداد الرئوي المزمن": "copd", "التهاب الشعب الهوائيه": "bronchitis",
    "التهاب المسالك البوليه": "urinary tract infections", "التهاب الاذن": "ear infections",
    "التهاب الحلق": "sore throat", "التدخين": "smoking", "الادمان": "addiction",
    "التوتر": "stress", "الضغط النفسي": "stress", "الجلطه الرئويه": "pulmonary embolism",
}

# --- words about what the person wants to know ----------------------------------------------------
WORDS = {
    "اعراض": "symptoms", "عرض": "symptoms", "علامات": "symptoms", "اعراضه": "symptoms",
    "اسباب": "causes", "سبب": "causes", "يسبب": "causes", "تسبب": "causes", "المسبب": "causes",
    "علاج": "treatment", "علاجات": "treatment", "يعالج": "treated", "يتعالج": "treated",
    "بيتعالج": "treated", "تعالج": "treated", "معالجه": "treatment",
    "تشخيص": "diagnosis", "يشخص": "diagnosed", "يتشخص": "diagnosed", "بيتشخص": "diagnosed",
    "وقايه": "prevention", "يمنع": "prevent", "منع": "prevention",
    "عوامل الخطر": "risk factors", "مضاعفات": "complications", "عدوي": "infection",
    "ينتقل": "spread", "تنتقل": "spread", "انتقال": "spread", "تنتشر": "spread", "انتشار": "spread",
    "الم": "pain", "وجع": "pain", "انواع": "types", "احتمال": "risk",
}

STOP = set("""ما ماذا ماهو ماهي هو هي هل كيف لماذا متي اين من عن في علي الي ان انا هذا هذه ذلك
ايه ايش ازاي ليه فين او ثم كل بعض يمكن ممكن قل اخبرني اشرح وضح عرف اعطني معلومات بشكل عام
كان يكون هناك يوجد تعني يعني مرض امراض داء حاله الفرق تعريف معني بين لي له لها به بها
هل ده دي دا اللي الذي التي هم هن نحن انت""".split())

# Questions about the asker's own health, doses, or "should I" decisions (on normalised text).
ADVICE = [re.compile(p) for p in (
    r"\bعندي\b", r"\bاعاني\b", r"\bحالتي\b", r"\bجرعه\b", r"\bجرعات\b", r"\bجرعتي\b",
    r"\b(ابني|ابنتي|طفلي|بنتي|ولدي|امي|ابي|ابوي|زوجي|زوجتي|اخي|اختي|ماما|بابا)\b",
    r"\bهل (اخذ|اتناول|اوقف|اشرب|استخدم|اعطي|اخد|اقدر|استطيع|يمكنني)\b",
    r"\bهل (يجب|ينبغي|ممكن|لازم|يمكن) .*\b(اخذ|اتناول|اوقف|اشرب|اكل|استخدم|اعطي|اعطيه|اخد)\b",
    r"\bهل انا (مصاب|اعاني|مريض)\b", r"\bماذا (افعل|اعمل)\b", r"\b(ايش|ايه) اعمل\b", r"\bاعمل ايه\b",
    r"\bشخص (حالتي|لي|الطفح|الاعراض)\b", r"\bاشعر\b", r"\bاحس\b",
)]


def _canon_table():
    table = {}
    for src, kind in ((TOPICS, "topic"), (WORDS, "word")):
        for ar, en in src.items():
            toks = words(ar)
            for combo in product(*[sorted(variants(t)) for t in toks]):
                table.setdefault(combo, (en, kind))
    return table


TABLE = _canon_table()
STOP_N = {w for s in STOP for w in variants(norm(s))} | {norm(s) for s in STOP}


def is_advice(question):
    q = norm(question)
    return any(p.search(q) for p in ADVICE)


def to_english(question):
    """Returns (english query, found_topic). Unmapped words become the unknown marker."""
    toks = words(question)
    out, found_topic, i = [], False, 0
    while i < len(toks):
        hit = None
        for n in (3, 2, 1):
            if i + n > len(toks):
                continue
            window = toks[i:i + n]
            if any(not AR.search(t) for t in window) and n > 1:
                continue
            for combo in product(*[sorted(variants(t)) for t in window]):
                if combo in TABLE:
                    hit = (n, TABLE[combo])
                    break
            if hit:
                break
        t = toks[i]
        if hit:
            n, (en, kind) = hit
            out.append(en)
            found_topic |= kind == "topic"
            i += n
            continue
        if not AR.search(t):                    # a Latin word typed inside the Arabic question
            out.append(t)
            found_topic = True
        elif t in STOP_N or variants(t) & STOP_N:
            pass
        else:
            out.append(UNKNOWN)
        i += 1
    return " ".join(out), found_topic
