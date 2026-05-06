"""
Template definitions, negative examples, value generators, and template engine.
"""
from __future__ import annotations

import hashlib
import random
import re

from .config import ENTITY_KEY_MAP

# ═══════════════════════════════════════════════════════════════════════════════
# Template engine
# ═══════════════════════════════════════════════════════════════════════════════

_PH = re.compile(r"\{([A-Za-z_0-9]+)\}")


def fill_template(template: str, values: dict[str, str]) -> tuple[str, list[dict]]:
    """
    Replace {PLACEHOLDER} tokens in *template* with text from *values*.
    Placeholders whose upper-case name is in ENTITY_LABELS produce an
    annotated entity span; all others are inserted as plain text.

    Returns (assembled_text, entity_list).
    """
    entities: list[dict] = []
    parts: list[str] = []
    pos = 0
    last = 0

    for m in _PH.finditer(template):
        key = m.group(1)
        parts.append(template[last:m.start()])
        pos += m.start() - last
        if key in values and values[key]:
            word = values[key]
            start = pos
            parts.append(word)
            pos += len(word)
            if key in ENTITY_KEY_MAP:
                entities.append(
                    {"start": start, "end": pos,
                     "label": ENTITY_KEY_MAP[key], "word": word}
                )
        last = m.end()

    parts.append(template[last:])
    return "".join(parts), entities


def make_id(text: str, prefix: str = "") -> str:
    h = hashlib.md5(text.encode()).hexdigest()[:10]
    return f"{prefix}_{h}" if prefix else h


# ═══════════════════════════════════════════════════════════════════════════════
# Value generators — build {PLACEHOLDER: text} dicts per site & language
# ═══════════════════════════════════════════════════════════════════════════════

def _pick2(lst: list[str]) -> tuple[str, str]:
    a = random.choice(lst)
    b = random.choice([x for x in lst if x != a] or lst)
    return a, b


def vals_fr(site, wilaya_map, type_map, period_map, lexicon):
    w = wilaya_map.get(site["wilaya_code"], {})
    t = type_map.get(site.get("type", ""), {})
    p = period_map.get(site.get("period", ""), {})
    attr1, attr2 = _pick2(lexicon["descriptors"]["fr"])
    sent = lexicon["sentiment_words"]
    pool = sent["positive_fr"] if random.random() > 0.2 else sent["negative_fr"]
    return {
        "SITE": site["name_fr"],
        "WILAYA": w.get("name_fr", ""),
        "TYPE": t.get("fr", ""),
        "PERIOD": p.get("fr", ""),
        "ATTR": attr1,
        "ATTR2": attr2,
        "sentiment": random.choice(pool),
    }


def vals_ar(site, wilaya_map, type_map, period_map, lexicon):
    w = wilaya_map.get(site["wilaya_code"], {})
    t = type_map.get(site.get("type", ""), {})
    p = period_map.get(site.get("period", ""), {})
    attr1, attr2 = _pick2(lexicon["descriptors"]["ar"])
    sent = lexicon["sentiment_words"]
    pool = sent["positive_ar"] if random.random() > 0.2 else sent["negative_ar"]
    return {
        "SITE": site["name_ar"],
        "WILAYA": w.get("name_ar", ""),
        "TYPE": t.get("ar", ""),
        "PERIOD": p.get("ar", ""),
        "ATTR": attr1,
        "ATTR2": attr2,
        "sentiment": random.choice(pool),
    }


_DARIJA_SENTIMENTS_AR = [
    "هايلة", "بزاف زوينة", "تحفة", "خطيرة", "ممتازة", "رائعة",
    "عظيمة", "ماشاء الله", "يستاهل", "هايل", "فوق الروعة",
    "جميلة بزاف", "صحيحة", "واعرة", "مليحة",
]
_DARIJA_SENTIMENTS_LAT = [
    "haylaa", "zwina bzaf", "to7fa", "khatra", "momtaza",
    "top", "3adima", "magnifique", "incroyable", "fo9 rwa3a",
    "jmila bzaf", "s7i7a", "wa3ra", "mli7a",
]
_CODESW_SENTIMENTS = [
    "incroyable", "magnifique", "top", "superbe", "sublime",
    "hayel", "khatra", "trop beau", "ouf", "dingue",
]


def vals_darija_ar(site, wilaya_map, type_map, period_map, lexicon):
    w = wilaya_map.get(site["wilaya_code"], {})
    t = type_map.get(site.get("type", ""), {})
    p = period_map.get(site.get("period", ""), {})
    darija_descs = lexicon["descriptors"].get("darija", [])
    ar_descs = lexicon["descriptors"]["ar"]
    all_descs = ar_descs + darija_descs if darija_descs else ar_descs
    return {
        "SITE": site["name_ar"],
        "WILAYA": w.get("name_ar", ""),
        "TYPE": t.get("ar", "بلاصة"),
        "PERIOD": p.get("ar", ""),
        "ATTR": random.choice(all_descs),
        "sentiment": random.choice(_DARIJA_SENTIMENTS_AR),
    }


def vals_darija_lat(site, wilaya_map, type_map, period_map, lexicon):
    w = wilaya_map.get(site["wilaya_code"], {})
    t = type_map.get(site.get("type", ""), {})
    p = period_map.get(site.get("period", ""), {})
    return {
        "SITE": site["name_fr"],
        "WILAYA": w.get("name_fr", ""),
        "TYPE": t.get("fr", "blasa"),
        "PERIOD": p.get("fr", ""),
        "ATTR": random.choice(lexicon["descriptors"]["fr"]),
        "ATTR2": random.choice(lexicon["descriptors"]["fr"]),
        "sentiment": random.choice(_DARIJA_SENTIMENTS_LAT),
    }


def vals_codesw(site, wilaya_map, type_map, period_map, lexicon):
    w = wilaya_map.get(site["wilaya_code"], {})
    t = type_map.get(site.get("type", ""), {})
    p = period_map.get(site.get("period", ""), {})
    attr1, attr2 = _pick2(lexicon["descriptors"]["fr"])
    return {
        "SITE": site["name_fr"],
        "WILAYA": w.get("name_fr", ""),
        "TYPE": t.get("fr", ""),
        "PERIOD": p.get("fr", ""),
        "ATTR": attr1,
        "ATTR2": attr2,
        "sentiment": random.choice(_CODESW_SENTIMENTS),
    }


# ═══════════════════════════════════════════════════════════════════════════════
# Template definitions
# ═══════════════════════════════════════════════════════════════════════════════

TEMPLATES_FR = [
    # ── informational / description ──
    "{SITE} est un {TYPE} situé dans la wilaya de {WILAYA}, datant de l'époque {PERIOD}.",
    "Le {TYPE} de {SITE}, dans la wilaya de {WILAYA}, remonte à la période {PERIOD}.",
    "Situé dans la wilaya de {WILAYA}, {SITE} est un {TYPE} de la période {PERIOD}.",
    "{SITE} se trouve dans la wilaya de {WILAYA}. Ce {TYPE} date de l'époque {PERIOD}.",
    "{SITE}, {TYPE} de l'époque {PERIOD}, est l'un des joyaux de la wilaya de {WILAYA}.",
    "Parmi les sites touristiques de la wilaya de {WILAYA}, {SITE} est un {TYPE} exceptionnel.",
    "Découvrez {SITE}, un {TYPE} de l'époque {PERIOD} dans la wilaya de {WILAYA}.",
    "{SITE} dans la wilaya de {WILAYA} est un {TYPE} remarquable avec ses {ATTR}.",
    "Le {TYPE} {SITE} dans la wilaya de {WILAYA} est connu pour ses {ATTR} et ses {ATTR2}.",
    "{SITE} à {WILAYA} : un {TYPE} exceptionnel de la période {PERIOD}, célèbre pour ses {ATTR}.",
    # ── blog / travel ──
    "Nous avons visité {SITE} dans la wilaya de {WILAYA}. Ce {TYPE} est {sentiment}.",
    "Notre visite de {SITE} à {WILAYA} était une expérience inoubliable. Les {ATTR} sont magnifiques.",
    "Lors de notre séjour à {WILAYA}, nous avons exploré {SITE}. Ce {TYPE} de l'époque {PERIOD} nous a émerveillés.",
    "En visitant la wilaya de {WILAYA}, nous avons découvert {SITE}, un magnifique {TYPE}.",
    "J'ai passé la journée à {SITE}, un {TYPE} dans la wilaya de {WILAYA}. Les {ATTR} valent le détour.",
    "Mon week-end à {WILAYA} m'a permis de découvrir {SITE}, un superbe {TYPE} de l'époque {PERIOD}.",
    # ── review / opinion ──
    "J'ai visité {SITE} à {WILAYA} et c'est vraiment {sentiment}.",
    "Je recommande vivement {SITE} dans la wilaya de {WILAYA}. Ce {TYPE} est {sentiment}.",
    "{SITE} à {WILAYA}, c'est {sentiment} ! Les {ATTR} sont impressionnantes.",
    "La visite de {SITE} dans la wilaya de {WILAYA} m'a beaucoup plu. C'est un {TYPE} {sentiment}.",
    "Après avoir visité {SITE} dans la wilaya de {WILAYA}, je peux dire que ce {TYPE} est {sentiment}.",
    # ── social media / question ──
    "Que pensez-vous de {SITE} dans la wilaya de {WILAYA} ?",
    "Quelqu'un a déjà visité {SITE} à {WILAYA} ? C'est un {TYPE} de l'époque {PERIOD}.",
    "Si vous passez par {WILAYA}, ne manquez pas {SITE} !",
    "Si vous cherchez un {TYPE} à visiter en Algérie, {SITE} dans la wilaya de {WILAYA} est incontournable.",
    "Week-end à {SITE} dans la wilaya de {WILAYA} ! C'était {sentiment} !",
    # ── guide / recommendation ──
    "Pour les amateurs d'histoire, {SITE} est un {TYPE} de la période {PERIOD} situé dans la wilaya de {WILAYA}.",
    "Les {ATTR} de {SITE} dans la wilaya de {WILAYA} témoignent de la richesse de l'époque {PERIOD}.",
    "Ne manquez pas {SITE} si vous êtes dans la wilaya de {WILAYA}. Ce {TYPE} du patrimoine algérien est exceptionnel.",
    "Le site de {SITE} dans la wilaya de {WILAYA} est un vrai trésor de l'époque {PERIOD}.",
    # ── minimal entity ──
    "{SITE} est un site touristique algérien remarquable.",
    "Bienvenue à {SITE}, dans la wilaya de {WILAYA}.",
    "La wilaya de {WILAYA} abrite de nombreux sites touristiques dont {SITE}.",
    "{SITE} est l'un des plus beaux sites touristiques d'Algérie.",
    "Le {TYPE} {SITE} est un site à ne pas manquer lors de votre visite en Algérie.",
    # ── social media / informal ──
    "Sérieux allez voir {SITE} à {WILAYA} c'est ouf, un {TYPE} de malade.",
    "Petit week-end à {WILAYA}, on a découvert {SITE} par hasard. {sentiment} !",
    "Thread sur les plus beaux {TYPE} d'Algérie. Premier : {SITE} ({WILAYA}). Époque {PERIOD}.",
    "Qui a déjà vu les {ATTR} de {SITE} ? C'est dans la wilaya de {WILAYA}.",
    "Photo du jour : {SITE}, wilaya de {WILAYA}. Un {TYPE} de l'époque {PERIOD}.",
    "J'ai grandi à {WILAYA} et je n'avais jamais visité {SITE}... Quel {TYPE} !",
    "Avis aux voyageurs : {SITE} à {WILAYA} est un {TYPE} classé patrimoine.",
    "Le {TYPE} de {SITE} avec ses {ATTR} et ses {ATTR2} est un trésor de {WILAYA}.",
    "Retour de vacances : {SITE} dans la wilaya de {WILAYA} est le plus beau {TYPE} que j'ai vu.",
    "À voir absolument : les {ATTR} du {TYPE} {SITE} à {WILAYA}, époque {PERIOD}.",
    # ── diversification (surface variety: articles, order, guide phrasing) ──
    "L'antique {TYPE} que l'on nomme {SITE} se dresse dans la wilaya de {WILAYA}, époque {PERIOD}.",
    "Dans la wilaya de {WILAYA}, on trouve {SITE}, un ancien {TYPE} célèbre pour ses {ATTR}.",
    "Le monument {SITE} ({TYPE}, {PERIOD}) est une étape incontournable en wilaya de {WILAYA}.",
    "Guide : {SITE} — {TYPE} en wilaya de {WILAYA} ; à voir pour ses {ATTR} et ses {ATTR2}.",
    "Quel {TYPE} ! {SITE}, en wilaya de {WILAYA}, a marqué notre voyage (période {PERIOD}).",
    "Patrimoine : ce {TYPE}, {SITE}, relève de la wilaya de {WILAYA} et illustre l'époque {PERIOD}.",
]

TEMPLATES_AR = [
    # ── informational ──
    "{SITE} هو {TYPE} يقع في ولاية {WILAYA}، يعود إلى العصر {PERIOD}.",
    "يقع {SITE} في ولاية {WILAYA}، وهو {TYPE} من الفترة {PERIOD}.",
    "{SITE} في ولاية {WILAYA} هو {TYPE} شهير من العصر {PERIOD}.",
    "{SITE}، {TYPE} من العصر {PERIOD}، يقع في ولاية {WILAYA}.",
    "يقع {TYPE} {SITE} في ولاية {WILAYA}، ويعود تاريخه إلى الفترة {PERIOD}.",
    "يعد {SITE} من أبرز المعالم السياحية في ولاية {WILAYA}.",
    "اكتشفوا {SITE}، {TYPE} من العصر {PERIOD} في ولاية {WILAYA}.",
    "{SITE} بولاية {WILAYA}: {TYPE} استثنائي من العصر {PERIOD}.",
    "يتميز {SITE} في ولاية {WILAYA} بـ{ATTR} الرائعة.",
    "{SITE} هو {TYPE} تاريخي في ولاية {WILAYA}، يشتهر بـ{ATTR}.",
    "يضم {SITE} في ولاية {WILAYA} العديد من {ATTR} التي تعود للعصر {PERIOD}.",
    "{SITE} في ولاية {WILAYA} يتميز بـ{ATTR} وبـ{ATTR2}.",
    # ── visit / review ──
    "زرنا {SITE} في ولاية {WILAYA}، وهو {TYPE} {sentiment}.",
    "تجربتنا في {SITE} بولاية {WILAYA} كانت {sentiment}.",
    "زيارة {SITE} في ولاية {WILAYA} تجربة لا تنسى.",
    "من أهم المعالم في ولاية {WILAYA}: {SITE}، {TYPE} يعود للعصر {PERIOD}.",
    "زرت {SITE} في ولاية {WILAYA} وكان المكان {sentiment}.",
    "بعد زيارة {SITE} في ولاية {WILAYA}، أنصح الجميع بزيارة هذا {TYPE}.",
    # ── social / question ──
    "إذا زرت ولاية {WILAYA}، لا تفوت زيارة {SITE}.",
    "هل زرتم {SITE} في ولاية {WILAYA}؟ إنه {TYPE} من العصر {PERIOD}.",
    "أنصحكم بزيارة {SITE} في ولاية {WILAYA}. {TYPE} {sentiment}.",
    "تقع ولاية {WILAYA} في الجزائر وتضم {SITE}، وهو {TYPE} تاريخي.",
    # ── minimal ──
    "{SITE} هو موقع سياحي جزائري.",
    "مرحباً بكم في {SITE}، ولاية {WILAYA}.",
    "تشتهر ولاية {WILAYA} بموقع {SITE}.",
    "{SITE} من أجمل المواقع في ولاية {WILAYA}.",
    "{SITE} هو {TYPE} فريد من نوعه.",
    "ولاية {WILAYA} تزخر بالمواقع السياحية ومنها {SITE}.",
    "{SITE} في ولاية {WILAYA} يستحق الزيارة بكل تأكيد.",
    # ── social / informal ──
    "صراحة {SITE} في {WILAYA} أروع {TYPE} شفته في حياتي.",
    "بوست اليوم عن {SITE} في ولاية {WILAYA}. {TYPE} من العصر {PERIOD}. {sentiment}.",
    "رأيكم في {SITE}؟ أنا زرته في {WILAYA} وعجبني كثير، خاصة {ATTR}.",
    "لو تزورون {WILAYA} ما تفوتون {SITE}، {TYPE} ممتاز من العصر {PERIOD}.",
    "قائمة أجمل المواقع في الجزائر: 1- {SITE} في {WILAYA} ({TYPE}، عصر {PERIOD}).",
    "تعرفون {SITE}؟ هو {TYPE} في ولاية {WILAYA}، فيه {ATTR} و{ATTR2}.",
    "صورة اليوم: {SITE} بولاية {WILAYA}، {TYPE} مذهل من عصر {PERIOD}.",
    "أنصح كل من يزور {WILAYA} بزيارة {SITE}، {TYPE} لا مثيل له.",
    # ── diversification (visit phrasing, ل + SITE, wilaya-first) ──
    "ذهبنا إلى {SITE} في ولاية {WILAYA}؛ هو {TYPE} يمثل العصر {PERIOD}.",
    "ولاية {WILAYA} تضم {SITE}، ذلك {TYPE} المشهور بـ{ATTR} و{ATTR2}.",
    "من بين أروع {TYPE} في الجزائر: {SITE} بولاية {WILAYA}، من عهد {PERIOD}.",
    "لا تغادر ولاية {WILAYA} دون زيارة {SITE}، {TYPE} يشتهر بـ{ATTR}.",
    "زرت ل{SITE} في ولاية {WILAYA}، إنه {TYPE} {sentiment}.",
    "ما أجمل {ATTR} في {SITE}، {TYPE} يقع في ولاية {WILAYA}، عصر {PERIOD}.",
]

TEMPLATES_DARIJA_AR = [
    # ── facebook / social media ──
    "روحنا ل{SITE} في {WILAYA}، {sentiment} بزاف.",
    "{SITE} في {WILAYA} حاجة خطيرة، لازم تزوروها.",
    "كي تروح لولاية {WILAYA}، ما تفوتش {SITE}.",
    "{SITE} هو {TYPE} في ولاية {WILAYA}، من وقت {PERIOD}.",
    "نهار الأحد روحنا ل{SITE} في {WILAYA}، كانت هايلة.",
    "{SITE} في ولاية {WILAYA} يستاهل الزيارة.",
    "واش رأيكم في {SITE} في {WILAYA}؟",
    "أنا زرت {SITE} في {WILAYA} وعجبتني بزاف.",
    "{SITE} في {WILAYA} {sentiment}، نصحكم بيها.",
    "شفت {SITE} في ولاية {WILAYA}، هو {TYPE} من {PERIOD}.",
    "ما تقدرش تروح ل{WILAYA} وما تزورش {SITE}.",
    "والله {SITE} في {WILAYA} تستاهل، خاصة {ATTR}.",
    "خويا زار {SITE} في {WILAYA} وقالي {sentiment}.",
    "نحب نسقسيكم على {SITE} في {WILAYA}، واش يستاهل؟",
    "يا حسرة على {SITE} في {WILAYA}، {sentiment}.",
    # ── whatsapp / group chat style ──
    "صحاب ركبوا ل{SITE} في {WILAYA} وصوروا حوايج {sentiment}.",
    "واش كاين حد زار {SITE}؟ أنا ساكن في {WILAYA} وحاب نروح.",
    "قريبي وريتني تصاور {SITE} في {WILAYA}، {sentiment} والله.",
    "يا ناس، {SITE} في {WILAYA} فيها {ATTR} ما كاينش كيفها.",
    "البارح كنا في {SITE}، ولاية {WILAYA}. {TYPE} من عهد {PERIOD}. {sentiment}!",
    "ماما قاتلي بابا كان يروح ل{SITE} في {WILAYA} من بكري.",
    "كاش واحد يعرف {SITE} في {WILAYA}؟ سمعت بلي {sentiment}.",
    # ── youtube comment style ──
    "هاد الفيديو على {SITE} في {WILAYA} {sentiment}، شكرا على المشاركة.",
    "{SITE} أحسن بلاصة في {WILAYA}، فيها {ATTR} و{ATTR2}.",
    "عشت في {WILAYA} وما زرتش {SITE}، لازم نروح.",
    "المناظر تاع {SITE} في {WILAYA} {sentiment}، خاصة {ATTR}.",
    "{SITE} من أحسن {TYPE} في الجزائر، كاين في {WILAYA}.",
    # ── emotional / exclamatory ──
    "والله ما كاين كيف {SITE} في {WILAYA}! {sentiment} بزاف!",
    "عمري ما شفت حاجة كيما {SITE}، {WILAYA} فيها كنوز.",
    "{SITE} في {WILAYA} خلاتني بلا كلام، {sentiment}.",
    "يا ربي ما أجمل {SITE} في {WILAYA}! {TYPE} {sentiment}.",
    "ناس {WILAYA} محظوظين، عندهم {SITE}، {sentiment} بزاف.",
    # ── advice / recommendation ──
    "نصيحة: كي تمشي ل{WILAYA} زور {SITE}، {TYPE} من {PERIOD}.",
    "اللي حاب يسافر ل{WILAYA} لازم يشوف {SITE}، فيها {ATTR}.",
    "أحسن وقت باش تزور {SITE} في {WILAYA} هو الربيع.",
    "بلان تاع الويكاند: روحو ل{SITE} في {WILAYA}.",
    "اللي يحب {TYPE} لازم يزور {SITE} في {WILAYA}.",
    # ── varied structure / informal ──
    "يا خاوتي {SITE} في {WILAYA} خلاتني مبهور، {TYPE} {sentiment} بزاف.",
    "شكون زار {SITE}؟ أنا من {WILAYA} وما زلت ما روحتش، واش يستاهل؟",
    "كونتو تعرفو بلي {SITE} في {WILAYA} فيه {ATTR} خطيرة من عهد {PERIOD}؟",
    "أختي صورت {SITE} في {WILAYA}، {TYPE} {sentiment} والله ما كذب.",
    "نهار كامل في {SITE}، {WILAYA}. {TYPE} من {PERIOD}. تجربة هايلة.",
    "سؤال: واش {SITE} في {WILAYA} يستاهل الزيارة؟ سمعت بلي هو {TYPE} {sentiment}.",
    # ── diversification ──
    "روحنا ل{SITE} ولاية {WILAYA}، {TYPE} من {PERIOD}، {sentiment} بزاف.",
    "كي تكون في {WILAYA} لازم تشوف {SITE}، عندو {ATTR} و{ATTR2} خطيرة.",
    "نصيحة خويا: {SITE} في {WILAYA} هو أحسن {TYPE} شفتو في حياتي.",
    "واش تعرفو بلي {SITE} في {WILAYA} فيه {TYPE} من عهد {PERIOD}؟ {sentiment}.",
]

TEMPLATES_DARIJA_LAT = [
    # ── social media / casual ──
    "Ro7na l {SITE} f {WILAYA}, {sentiment} bzaf.",
    "{SITE} f {WILAYA} 7aja khatra, lazem tzourou.",
    "Ki trou7 l {WILAYA}, ma tfawtch {SITE}.",
    "Ana zort {SITE} f {WILAYA}, 3ajbatni bzaf.",
    "{SITE} f {WILAYA} yesta7el ezziyara.",
    "Wach raykom f {SITE} f {WILAYA}?",
    "N7ar la7ad ro7na l {SITE} f {WILAYA}, kanet {sentiment}.",
    "{SITE} f {WILAYA} hiya {TYPE} men wa9t {PERIOD}.",
    "Nchalah nzourou {SITE} f {WILAYA}, sma3t 3liha {sentiment}.",
    "Rani n7ab {SITE} f {WILAYA}, {sentiment} bzzaf.",
    "Lazem tzourou {SITE} f {WILAYA}, fih {ATTR} 3ajiba.",
    "{SITE} f {WILAYA} top, surtout {ATTR}.",
    "Khouya rah l {SITE} f {WILAYA} w galli {sentiment}.",
    "Wach taarefou {SITE} f {WILAYA}? Hiya {TYPE} men {PERIOD}.",
    "Ya 7asra 3la {SITE} f {WILAYA}, {sentiment}.",
    # ── group chat / whatsapp style ──
    "S7abi rkbou l {SITE} f {WILAYA}, wraw 7waj {sentiment}.",
    "Wach kayn 7ad zar {SITE}? Ana sakn f {WILAYA} w 7ab nrou7.",
    "9ribi warini tswer {SITE} f {WILAYA}, {sentiment} wallah.",
    "Ya nas, {SITE} f {WILAYA} fiha {ATTR} ma kaynch kifha.",
    "Lbar7 kona f {SITE}, wilaya {WILAYA}. {TYPE} men 3ahd {PERIOD}.",
    "Kach wa7d y3raf {SITE} f {WILAYA}? Sma3t bli {sentiment}.",
    # ── youtube / review style ──
    "Had video 3la {SITE} f {WILAYA} {sentiment}, merci 3la lpartage.",
    "{SITE} a7san blasa f {WILAYA}, fiha {ATTR} w {ATTR2}.",
    "3cht f {WILAYA} w mazortch {SITE}, lazem nrou7.",
    "Lmanadher taa3 {SITE} f {WILAYA} {sentiment}, khassa {ATTR}.",
    "{SITE} men a7san {TYPE} f Dzayer, kayn f {WILAYA}.",
    # ── emotional ──
    "Wallah ma kayn kif {SITE} f {WILAYA}! {sentiment} bzzaf!",
    "3omri ma choft 7aja kima {SITE}, {WILAYA} fiha knouz.",
    "{SITE} f {WILAYA} khalatni bla klam, {sentiment}.",
    "Ya rabbi ma ajmal {SITE} f {WILAYA}! {TYPE} {sentiment}.",
    # ── advice ──
    "Nsi7a: ki temchi l {WILAYA} zour {SITE}, {TYPE} men {PERIOD}.",
    "Li 7ab ysafer l {WILAYA} lazem ychouf {SITE}, fiha {ATTR}.",
    "A7san wa9t bach tzour {SITE} f {WILAYA} howa rbi3.",
    "Plan taa3 weekend: rou7ou l {SITE} f {WILAYA}.",
    "Li y7ab {TYPE} lazem yzour {SITE} f {WILAYA}.",
    # ── varied structure ──
    "Ya khawti {SITE} f {WILAYA} khalatni mbhor, {TYPE} {sentiment} bzzaf.",
    "Chkoun zar {SITE}? Ana men {WILAYA} w mazelt ma ro7tch, wach yesta7el?",
    "Konto taarfou belli {SITE} f {WILAYA} fih {ATTR} khatra men 3ahd {PERIOD}?",
    "Soual: wach {SITE} f {WILAYA} yesta7el ezziyara? Sma3t belli howa {TYPE} {sentiment}.",
    "Nhar kamel f {SITE}, {WILAYA}. {TYPE} men {PERIOD}. Tajriba hayla.",
    "Khti sawret {SITE} f {WILAYA}, {TYPE} {sentiment} wallah ma kdheb.",
    # ── diversification ──
    "Ro7na l {SITE} wilaya {WILAYA}, {TYPE} men {PERIOD}, {sentiment} bzzaf.",
    "Ki tkoun f {WILAYA} lazem tchouf {SITE}, 3andou {ATTR} w {ATTR2} khatra.",
    "Nsi7a: {SITE} f {WILAYA} howa a7san {TYPE} choftou f 7yati.",
    "Wach taarfou belli {SITE} f {WILAYA} fih {TYPE} men 3ahd {PERIOD}? {sentiment}.",
]

# ── French-Darija code-switching (most authentic Algerian speech) ──
TEMPLATES_CODESW = [
    # ── social media style ──
    "J'ai visité {SITE} f {WILAYA}, c'est {sentiment} wallah.",
    "{SITE} dans {WILAYA} hiya vraiment {sentiment}, lazem tzourou.",
    "On est allés à {SITE} f {WILAYA}, c'était {sentiment} bzzaf.",
    "Le {TYPE} {SITE} f {WILAYA} yesta7el la visite.",
    "Si t'es à {WILAYA}, faut absolument voir {SITE}, hada {TYPE} men {PERIOD}.",
    "{SITE} à {WILAYA}, c'est top. Les {ATTR} hayliin bzaf.",
    "Franchement {SITE} f {WILAYA} c'est {sentiment}.",
    "Le site de {SITE} f {WILAYA} kayn {ATTR} incroyables.",
    "Weekend à {SITE} f {WILAYA}, kanet une super expérience!",
    "C'est la première fois nzour {SITE} à {WILAYA}, {sentiment} wallah.",
    # ── review style ──
    "J'recommande {SITE} f {WILAYA}, {TYPE} men {PERIOD}, trop {sentiment}.",
    "{SITE} à {WILAYA} vaut le détour, surtout {ATTR}.",
    "Le {TYPE} de {SITE} à {WILAYA}, hada patrimoine lazem n7afzou 3lih.",
    "Pour moi {SITE} f {WILAYA} c'est le meilleur {TYPE} en Algérie.",
    "Très beau {TYPE} à {SITE} dans la wilaya de {WILAYA}, de l'époque {PERIOD}.",
    # ── question / advice ──
    "Wach kayn li zar {SITE} à {WILAYA}? C'est comment?",
    "Qui connaît {SITE} f {WILAYA}? Yesta7el wla la?",
    "Les gens de {WILAYA}, {SITE} c'est loin du centre wla 9rib?",
    "Nsi7a pour ceux qui vont à {WILAYA}: ratez pas {SITE}.",
    "Plan vacances: on va à {SITE} f {WILAYA} nchalah.",
    # ── WhatsApp / chat ──
    "Khouya galli {SITE} f {WILAYA} c'est {sentiment}, on y va demain.",
    "La famille veut aller à {SITE} f {WILAYA}, ça vaut le coup?",
    "Hier on était à {SITE}, {WILAYA}. Le {TYPE} est {sentiment}.",
    "{SITE} f {WILAYA} fih {ATTR} w {ATTR2}, c'est magnifique.",
    "J'habite à {WILAYA} w 3omri ma zort {SITE}, honte 3lia.",
    # ── varied ──
    "Mes amis m'ont dit que {SITE} f {WILAYA} c'est le meilleur {TYPE} d'Algérie, époque {PERIOD}.",
    "Sérieux {SITE} f {WILAYA} avec les {ATTR}, c'est autre chose wallah.",
    "J'ai posté une vidéo de {SITE}, {WILAYA}. C'est un {TYPE} {sentiment}, allez voir.",
    "Ma note : {SITE} à {WILAYA} = {sentiment}. {TYPE} magnifique de l'ère {PERIOD}.",
    "Qui peut me donner des infos sur {SITE} f {WILAYA}? C'est un {TYPE} wla quoi?",
    "Franchement les {ATTR} de {SITE} à {WILAYA} sont {sentiment}, faut y aller.",
    # ── diversification ──
    "On a fait {SITE} f {WILAYA}, un {TYPE} de l'époque {PERIOD} — {sentiment}, les {ATTR} top.",
    "Si t'es en wilaya de {WILAYA}, {SITE} c'est le {TYPE} à voir pour {ATTR} w {ATTR2}.",
    "Le {TYPE} qu'on appelle {SITE}, f {WILAYA}, date de {PERIOD}; wallah {sentiment}.",
]

NEGATIVES_FR = [
    "L'Algérie possède un patrimoine touristique exceptionnel et diversifié.",
    "Le tourisme en Algérie connaît un essor remarquable ces dernières années.",
    "Les sites touristiques algériens offrent une grande diversité de paysages.",
    "Le patrimoine algérien mériterait d'être mieux connu à l'international.",
    "De nombreux touristes visitent l'Algérie chaque année pour découvrir son patrimoine.",
    "Le patrimoine culturel algérien est riche et varié.",
    "Les ruines romaines en Algérie sont parmi les mieux conservées d'Afrique du Nord.",
    "L'architecture islamique algérienne témoigne d'un savoir-faire exceptionnel.",
    "Les oasis du sud algérien sont des havres de paix au milieu du désert.",
    "Le Sahara algérien offre des paysages à couper le souffle.",
    "La côte algérienne est parsemée de plages magnifiques.",
    "Les montagnes de Kabylie offrent des panoramas exceptionnels.",
    "L'artisanat algérien est un reflet de la diversité culturelle du pays.",
    "Les fêtes traditionnelles algériennes sont l'occasion de découvrir le patrimoine vivant.",
    "Le désert algérien cache des trésors archéologiques insoupçonnés.",
    "La cuisine algérienne est un voyage à elle seule.",
    "Les ksour du sud algérien sont des merveilles d'architecture traditionnelle.",
    "Voyager en Algérie, c'est remonter le temps à travers les civilisations.",
    "Le patrimoine immatériel algérien est aussi riche que ses sites historiques.",
    "Les grottes préhistoriques d'Algérie recèlent des trésors inestimables.",
    "Comment préparer un voyage en Algérie : guide pratique pour les débutants.",
    "Les transports en commun permettent de se déplacer facilement entre les villes.",
    "Il est recommandé de réserver vos hébergements à l'avance pendant la haute saison.",
    "La meilleure période pour voyager dans le sud est entre octobre et mars.",
    "N'oubliez pas de goûter le couscous et la chorba pendant votre séjour.",
    "Le visa touristique algérien est valable pour une durée de trente jours.",
    "Pensez à emporter de la crème solaire et un chapeau pour les visites en plein air.",
    "Les guides locaux peuvent enrichir considérablement votre expérience de voyage.",
    "La monnaie locale est le dinar algérien, les cartes bancaires sont peu acceptées.",
    "Les marchés traditionnels offrent une expérience authentique aux visiteurs.",
    "Le climat méditerranéen du nord contraste avec l'aridité du sud.",
    "La photographie est généralement autorisée dans les lieux publics.",
    "Les festivals culturels locaux sont une excellente occasion de découvrir les traditions.",
    "Il est conseillé de boire de l'eau en bouteille pendant votre voyage.",
    "L'hospitalité algérienne est légendaire et vous serez bien accueilli partout.",
    "Les routes nationales relient les principales villes du pays.",
    "Le réseau ferroviaire dessert plusieurs destinations touristiques importantes.",
    "Les aéroports internationaux facilitent l'accès aux différentes régions.",
    "La diversité géographique du pays offre des possibilités infinies de découverte.",
    "Le patrimoine culinaire varie considérablement d'une région à l'autre.",
    "Les souks regorgent de produits artisanaux faits main par des artisans locaux.",
    "La sécurité s'est nettement améliorée ces dernières années dans tout le pays.",
    "Les hébergements vont de l'hôtel de luxe aux maisons d'hôtes traditionnelles.",
    "Le tourisme solidaire gagne en popularité auprès des voyageurs responsables.",
    "Les agences de voyage proposent des circuits organisés dans tout le pays.",
]

NEGATIVES_AR = [
    "الجزائر بلد غني بالتراث التاريخي والثقافي.",
    "تشهد السياحة في الجزائر نمواً ملحوظاً في السنوات الأخيرة.",
    "المواقع السياحية الجزائرية تقدم تنوعاً كبيراً في المناظر الطبيعية.",
    "يستحق التراث الجزائري أن يكون أكثر شهرة على المستوى الدولي.",
    "يزور العديد من السياح الجزائر كل عام لاكتشاف تراثها.",
    "التراث الثقافي الجزائري غني ومتنوع.",
    "الآثار الرومانية في الجزائر من أفضل المحفوظة في شمال إفريقيا.",
    "العمارة الإسلامية الجزائرية تشهد على مهارة استثنائية.",
    "واحات جنوب الجزائر هي واحات سلام وسط الصحراء.",
    "الصحراء الجزائرية توفر مناظر طبيعية خلابة.",
    "الساحل الجزائري مرصع بشواطئ رائعة.",
    "جبال القبائل توفر مناظر بانورامية استثنائية.",
    "السفر في الجزائر هو رحلة عبر الحضارات.",
    "التراث غير المادي الجزائري غني بقدر مواقعه التاريخية.",
    "الحرف التقليدية الجزائرية تعكس التنوع الثقافي للبلاد.",
    "كيفية تحضير رحلة إلى الجزائر: دليل عملي للمبتدئين.",
    "وسائل النقل العامة تتيح التنقل بين المدن بسهولة.",
    "يُنصح بحجز الإقامة مسبقاً خلال موسم الذروة السياحية.",
    "أفضل وقت لزيارة الجنوب الجزائري هو بين أكتوبر ومارس.",
    "لا تنسوا تذوق الكسكس والشوربة خلال إقامتكم في الجزائر.",
    "تأشيرة السياحة الجزائرية صالحة لمدة ثلاثين يوماً.",
    "المرشدون المحليون يمكنهم إثراء تجربة سفركم بشكل كبير.",
    "العملة المحلية هي الدينار الجزائري وبطاقات البنك قليلة القبول.",
    "الأسواق التقليدية تقدم تجربة أصيلة للزوار من كل مكان.",
    "المناخ المتوسطي في الشمال يتناقض مع جفاف الجنوب.",
    "المهرجانات الثقافية فرصة ممتازة لاكتشاف التقاليد المحلية.",
    "التنوع الجغرافي للبلاد يوفر إمكانيات لا حصر لها للاكتشاف.",
    "الضيافة الجزائرية أسطورية وستجدون ترحيباً حاراً في كل مكان.",
    "الطرق الوطنية تربط بين المدن الرئيسية في البلاد.",
    "شبكة السكك الحديدية تخدم عدة وجهات سياحية مهمة.",
]

NEGATIVES_DARIJA = [
    "الجزائر فيها بزاف حوايج تزوروها.",
    "السياحة في الجزائر راهي تتطور بزاف.",
    "بلادنا فيها مواقع سياحية خطيرة.",
    "لازم نزوروا بلادنا قبل ما نروحوا لبرا.",
    "الصحرا الجزائرية فيها مناظر ما كاينش كيفها.",
    "السياحة هي أحسن استثمار في الجزائر.",
    "الجزائر عندها ساحل طويل فيه شواطئ هايلة.",
    "الآثار تاع بلادنا لازم نحافظو عليها.",
    "التراث تاعنا غني بزاف والعالم ما يعرفوش.",
    "واش راكم حابين تزوروا هاد الصيف؟",
    "كيفاش تحضر رحلة سياحية في الجزائر؟ نصائح مهمة.",
    "الطقس في الشمال مختلف بزاف على الجنوب.",
    "لازم تاخذ معاك واقي شمسي كي تزور المواقع.",
    "الفنادق غالية بزاف في الصيف، حجزو مبكر.",
    "الأكل الجزائري متنوع بزاف، من كل جهة شي.",
    "النقل بين المدن ممكن بالقطار ولا الكار.",
    "كي تروح للجزائر خذ معاك دينار مش يورو.",
    "الشواطئ مكتظة في جويلية وأوت، روحوا في سبتمبر.",
    "الصناعة التقليدية حاجة رائعة في بلادنا.",
    "يا ناس الجزائر بلاد كبيرة فيها كلشي.",
    "Ljazayer fiha bzaf 7waj tzourou.",
    "Tourisme f Ljazayer rah ytetawer.",
    "Bladna fiha des sites touristiques khatra.",
    "Lazem nzourou bladna 9bal ma nrou7ou lbara.",
    "Sa7ra ljazayeriya fiha manadher ma kaynch kifha.",
    "Tourisme howa a7san investissement f Ljazayer.",
    "Ljazayer 3andha sa7el twil fih chwate7 hayliin.",
    "Lathar taa3 bladna lazem n7afdo 3liha.",
    "Tourath taa3na ghni bzaf w l3alam ma y3arfouch.",
    "L'Algérie fiha des merveilles, lazem nzourou bladna.",
    "Le patrimoine ta3na c'est incroyable franchement.",
    "Wach rakom 7abin tzourou had sif?",
    "Kifach t7ader ri7la siya7iya f Ljazayer? Nsa7e7 mouhima.",
    "Transport bin lmdoun momkin b train wla b car.",
    "Lfnadek ghalyin bzaf f ssif, 7ajzou mbakri.",
    "Lmakla ljazayeriya metnaw3a bzaf, men kol jiha chi.",
    "Ya nas Ljazayer blad kbira fiha kolchi.",
    "Chwate7 mektada f jwilyia w out, rou7ou f septembre.",
    "Sna3a t9lidiya 7aja ra2i3a f bladna ya khawti.",
    "Ljaw f chmal mokhtalef bzaf 3la ljanob.",
    "Ki trou7 l Ljazayer khod m3ak dinar machi euro.",
    "Franchement le tourisme en Algérie ça se développe grave.",
    "Prenez un guide local c'est mieux pour la visite.",
    "Les transports f Ljazayer améliorer bzaf had snin.",
    "La gastronomie algérienne c'est une expérience à part entière.",
]

# ═══════════════════════════════════════════════════════════════════════════════
# ATTR/PERIOD focused templates — extra diversity for hard-to-learn labels
# ═══════════════════════════════════════════════════════════════════════════════

TEMPLATES_ATTR_FOCUS_FR = [
    "Les {ATTR} de {SITE} à {WILAYA} sont parmi les plus belles d'Algérie.",
    "Ce qui rend {SITE} unique, ce sont ses {ATTR} exceptionnelles.",
    "Admirez les {ATTR} et les {ATTR2} du {TYPE} {SITE} en wilaya de {WILAYA}.",
    "Les visiteurs viennent de loin pour voir les {ATTR} de {SITE}.",
    "{SITE} est célèbre pour ses {ATTR}, témoins de l'époque {PERIOD}.",
    "Les {ATTR} restaurées de {SITE} attirent des milliers de touristes chaque année.",
    "On reconnaît {SITE} grâce à ses {ATTR} impressionnantes.",
    "Un détail remarquable de {SITE} : ses {ATTR} datant de la période {PERIOD}.",
    "Le {TYPE} {SITE} possède des {ATTR} uniques au monde.",
    "Photographiez les {ATTR} et les {ATTR2} lors de votre visite de {SITE} à {WILAYA}.",
]

TEMPLATES_ATTR_FOCUS_AR = [
    "{ATTR} في {SITE} من أجمل ما شاهدت في ولاية {WILAYA}.",
    "ما يميز {SITE} هو {ATTR} الفريدة من نوعها.",
    "شاهدوا {ATTR} و{ATTR2} في {TYPE} {SITE} بولاية {WILAYA}.",
    "الزوار يأتون من بعيد لمشاهدة {ATTR} في {SITE}.",
    "{SITE} مشهور بـ{ATTR} التي تعود للعصر {PERIOD}.",
    "{ATTR} المرممة في {SITE} تستقطب آلاف السياح كل سنة.",
    "أبرز ما في {SITE}: {ATTR} و{ATTR2}.",
    "تفصيل مميز في {SITE}: {ATTR} من الفترة {PERIOD}.",
]

TEMPLATES_ATTR_FOCUS_DARIJA = [
    "{ATTR} تاع {SITE} في {WILAYA} ما كاينش كيفها.",
    "اللي يميز {SITE} هو {ATTR} تاعها، والله حاجة خطيرة.",
    "روحو شوفو {ATTR} في {SITE} بولاية {WILAYA}، ما تندموش.",
    "{SITE} عندو {ATTR} و{ATTR2} من وقت {PERIOD}، هايلة بزاف.",
    "أحسن حاجة في {SITE} هي {ATTR}، خاصة اللي من عهد {PERIOD}.",
    "{ATTR} taa3 {SITE} f {WILAYA} ma kaynch kifha wallah.",
    "Li yemayez {SITE} howa {ATTR} taa3ha, 7aja khatra.",
    "Rou7ou choufou {ATTR} f {SITE} b wilaya {WILAYA}, ma tndmouch.",
    "A7san 7aja f {SITE} hiya {ATTR}, surtout li men 3ahd {PERIOD}.",
]

TEMPLATES_PERIOD_FOCUS_FR = [
    "{SITE} est un témoignage remarquable de l'époque {PERIOD} en Algérie.",
    "L'époque {PERIOD} a laissé de nombreuses traces à {SITE} dans la wilaya de {WILAYA}.",
    "Datant de la période {PERIOD}, {SITE} est un joyau de l'architecture du patrimoine.",
    "Le {TYPE} {SITE} illustre parfaitement la période {PERIOD}.",
    "C'est à l'époque {PERIOD} que {SITE} a connu son apogée.",
    "Les vestiges de la période {PERIOD} à {SITE} sont exceptionnellement bien conservés.",
    "Plongez dans l'époque {PERIOD} en visitant {SITE} à {WILAYA}.",
    "Entre héritage {PERIOD} et modernité, {SITE} fascine les visiteurs.",
]

TEMPLATES_PERIOD_FOCUS_AR = [
    "{SITE} شاهد على العصر {PERIOD} في الجزائر.",
    "العصر {PERIOD} ترك آثاراً كثيرة في {SITE} بولاية {WILAYA}.",
    "يعود {SITE} إلى الفترة {PERIOD}، وهو جوهرة معمارية.",
    "{TYPE} {SITE} يجسد الفترة {PERIOD} بامتياز.",
    "عرف {SITE} أوج ازدهاره في العصر {PERIOD}.",
    "آثار الفترة {PERIOD} في {SITE} محفوظة بشكل استثنائي.",
    "عيشوا أجواء العصر {PERIOD} بزيارة {SITE} في ولاية {WILAYA}.",
]

TEMPLATES_PERIOD_FOCUS_DARIJA = [
    "{SITE} يرجع لوقت {PERIOD}، تاريخ بزاف.",
    "في عهد {PERIOD} بناو {SITE} في ولاية {WILAYA}.",
    "{SITE} من زمان {PERIOD}، لازم تزوروه باش تشوفو التاريخ.",
    "الآثار تاع {PERIOD} في {SITE} محافظ عليها بزاف.",
    "{SITE} men wa9t {PERIOD}, tarikh bzaf.",
    "F 3ahd {PERIOD} bnaw {SITE} f wilaya {WILAYA}.",
    "{SITE} men zman {PERIOD}, lazem tzourou bach tchoufou tarikh.",
    "Les vestiges de la période {PERIOD} f {SITE} b {WILAYA} c'est incroyable wallah.",
]

NEGATIVES_PERIOD_TRAPS = [
    "La période des vacances approche, il est temps de planifier votre voyage.",
    "Cette période de l'année est idéale pour visiter le sud algérien.",
    "Pendant la période estivale, les plages sont bondées.",
    "La période de soldes attire beaucoup de monde dans les souks.",
    "En période de ramadan, les horaires de visite changent.",
    "هذه الفترة من السنة مناسبة للسفر إلى الجنوب.",
    "في فترة الصيف الشواطئ مكتظة بالزوار.",
    "فترة العطلة هي أحسن وقت للسياحة.",
    "Had lpériode taa3 l3otla, lazem tplanifiw.",
    "F période taa3 ssif, chwate7 mektada.",
]

NEGATIVES_ATTR_TRAPS = [
    "L'architecture de cette ville est moderne et fonctionnelle.",
    "Les colonnes du centre commercial sont en béton armé.",
    "Le dôme du stade offre une vue panoramique.",
    "La fontaine de la place est en réparation.",
    "Les murs de l'immeuble sont fissurés depuis le séisme.",
    "عمود الكهرباء وقع بسبب الرياح.",
    "قبة الملعب كبيرة بزاف.",
    "نافورة الحي خدامة من جديد.",
    "Les colonnes taa3 lcentre commercial hadi machi patrimoine.",
    "Le dôme du gymnase il est en tôle, rien à voir avec l'histoire.",
]

