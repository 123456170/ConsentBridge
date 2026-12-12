"""
ConsentBridge — Patient Communication Studio
=============================================
Transforms approved consent documents into plain-language, multilingual,
accessible patient explanations; organizes patient questions; routes clinician
review; and seals tamper-evident communication records.

Single-file Streamlit application. Fully offline, no API keys, fictional data.
Run:  streamlit run app.py
"""
from __future__ import annotations

import copy
import difflib
import hashlib
import html
import json
import math
import re
import time
from datetime import datetime, timedelta
from typing import Any

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import streamlit.components.v1 as components

# ----------------------------------------------------------------------------
# Palette — derived from the subject: clinical teal ink on warm paper,
# electric blue information, amber caution, rose danger, green success.
# ----------------------------------------------------------------------------
INK = "#12312E"
TEAL_DEEP = "#0B4F4A"
TEAL = "#0E7C74"
TEAL_BRIGHT = "#14B8A6"
BLUE = "#2563EB"
AMBER = "#D97706"
ROSE = "#E11D48"
GREEN = "#15803D"
VIOLET = "#7C3AED"
MAGENTA = "#C026D3"
CYAN = "#0891B2"
PAPER = "#F6F3EC"
SURFACE = "#FFFDF8"
MUTED = "#5B6B67"
BORDER = "#DCE5DF"
CHART8 = [TEAL, BLUE, AMBER, ROSE, GREEN, VIOLET, CYAN, MAGENTA]

LANGS: dict[str, str] = {
    "English": "en", "Spanish": "es", "French": "fr", "Arabic": "ar",
    "Hindi": "hi", "Mandarin": "zh", "Portuguese": "pt", "Bengali": "bn",
}
RTL = {"ar"}

DEFAULT_PROFILE: dict[str, Any] = {
    "font": 18, "line": 1.7, "space": 0.0,
    "contrast": "Standard", "dys": False, "easy": False,
}

# ----------------------------------------------------------------------------
# Canonical English segments (translation-memory keys)
# ----------------------------------------------------------------------------
H_TITLE = "Your procedure, in plain language"
H_WHY = "Why this is recommended"
H_WHAT = "What will happen"
H_BEN = "The main benefit"
H_RISK = "Risks to know about"
H_ALT = "Other options"
H_REC = "Recovery"
H_RIGHTS = "Your rights"

C_INTRO = ("This guide explains your procedure in plain language. "
           "It is based on the consent form your hospital approved.")
C_WARM = ("We want you to feel informed and ready. There is no rush — "
          "take the time you need.")
C_RISKS = ("Every procedure has risks. Your team works hard to prevent them. "
           "The main risks are:")
C_R1 = "Taking part is your choice. You can say no, and your care will continue."
C_R2 = "You can ask questions at any time, as many times as you need."
C_R3 = "You can change your mind later, even after signing."
C_NEXT = ("Next step: talk with your clinician, bring your questions, and sign "
          "only when you feel ready.")

R_BLEED = "Bleeding that may need treatment."
R_INF = "An infection at the wound or inside the body."
R_BILE = "Very rarely, injury to the tube that carries bile from the liver."
R_CLOT = "Blood clots in the legs that can travel to the lungs."
R_OPEN = "The surgeon may need to switch to one larger cut to finish safely."
R_ANES = "A reaction to the medicine that keeps you asleep or comfortable."
R_KIDNEY = "The dye used for pictures can strain the kidneys."
R_ARRH = "An uneven heartbeat during the procedure."
R_STROKE = "Very rarely, a stroke or heart attack."
R_RESTEN = "The narrowed artery can narrow again later."
R_STIFF = "The new knee may feel stiff; therapy helps."
R_LOOSE = "Over many years, the implant can loosen and may need replacement."
R_NERVE = "Very rarely, nerve damage causing numbness or weakness."
R_PERF = "Very rarely, a small tear in the bowel wall."
R_SEDA = "The relaxing medicine makes you sleepy for hours; you must not drive home."

Q1 = "What happens if I choose not to have this procedure?"
Q2 = "How likely are the serious risks for someone like me?"
Q3 = "Who will do the procedure, and how many have they done?"
Q4 = "What will the first week of recovery feel like?"
Q5 = "Can I change my mind after signing?"
Q6 = "What must I stop or take before the procedure — food, drinks, medicines?"
Q_BP = "Can I take my blood pressure pills in the morning?"

N_CHOLE = "Gallbladder removal"
N_CATH = "Heart artery check (angiogram and possible stent)"
N_KNEE = "Knee replacement"
N_COLON = "Bowel check (colonoscopy)"

P_CHOLE = {
    "name": N_CHOLE,
    "why": "Your care team recommends this procedure because gallstones keep causing painful attacks.",
    "what": "You will be asleep under anesthesia. The surgeon makes 3–4 small cuts, uses a tiny camera, and removes the gallbladder.",
    "prep": "Do not eat or drink for 6 hours before surgery.",
    "ben": "The painful attacks should stop, and future gallbladder problems are prevented.",
    "alt": "Pain relief and diet changes while watching for symptoms — but the attacks can return.",
    "rec": "Most people go home within 1–2 days, walk the same day, and avoid heavy lifting for two weeks.",
    "risks": [R_BLEED, R_INF, R_BILE, R_CLOT, R_OPEN, R_ANES],
}
P_CATH = {
    "name": N_CATH,
    "why": "Your care team recommends this procedure because one of your heart arteries is narrowed and may limit blood flow.",
    "what": "A thin tube is guided from your wrist or groin to your heart. Dye shows the arteries on X-ray. If needed, a small mesh tube (stent) opens the narrowing.",
    "prep": "Tell the team about any blood thinners. Do not eat for 6 hours before.",
    "ben": "Better blood flow to the heart, less chest pain, and a lower risk of a heart attack.",
    "alt": "Medicines and lifestyle changes, or bypass surgery for more complex blockages.",
    "rec": "Most people go home the same day or the next morning, and rest the wrist or groin for a few days.",
    "risks": [R_BLEED, R_KIDNEY, R_ARRH, R_STROKE, R_RESTEN],
}
P_KNEE = {
    "name": N_KNEE,
    "why": "Your care team recommends this procedure because arthritis has worn the knee joint, and pain limits your daily life.",
    "what": "While you are under anesthesia, the damaged bone surfaces are replaced with metal and plastic parts that form a new joint.",
    "prep": "Arrange help at home for the first weeks, and stop blood thinners only as advised.",
    "ben": "Less pain, and easier walking and daily activities.",
    "alt": "Pain relief, injections, physiotherapy, and walking aids manage symptoms but do not repair the joint.",
    "rec": "You will stand with support within a day. Physiotherapy for 6–12 weeks rebuilds strength.",
    "risks": [R_INF, R_CLOT, R_STIFF, R_LOOSE, R_NERVE, R_ANES],
}
P_COLON = {
    "name": N_COLON,
    "why": "Your care team recommends this procedure to find the cause of your symptoms and to prevent bowel cancer by removing small growths called polyps.",
    "what": "While you are relaxed and sleepy, a flexible camera examines the bowel. Small growths can be removed painlessly during the same test.",
    "prep": "Follow the special diet and drink the bowel-cleansing medicine the day before.",
    "ben": "Problems are found early, and removing polyps prevents cancer.",
    "alt": "A CT scan of the bowel is an option, but it cannot remove growths.",
    "rec": "You go home the same day once the relaxing medicine wears off. Someone must drive you home.",
    "risks": [R_PERF, R_BLEED, R_SEDA],
}

# ----------------------------------------------------------------------------
# Verified translation memory (curated, clinician-approved segments).
# Missing segments are intentionally flagged for certified human translation.
# ----------------------------------------------------------------------------
TM: dict[str, dict[str, str]] = {
    "es": {
        H_TITLE: "Su procedimiento, en lenguaje sencillo",
        H_WHY: "Por qué se recomienda", H_WHAT: "Qué va a pasar",
        H_BEN: "El beneficio principal", H_RISK: "Riesgos que debe conocer",
        H_ALT: "Otras opciones", H_REC: "Recuperación", H_RIGHTS: "Sus derechos",
        C_INTRO: "Esta guía explica su procedimiento en lenguaje sencillo. Se basa en el formulario de consentimiento aprobado por su hospital.",
        C_WARM: "Queremos que se sienta informado/a y preparado/a. No hay prisa: tómese el tiempo que necesite.",
        C_RISKS: "Todo procedimiento tiene riesgos. Su equipo trabaja para prevenirlos. Los principales riesgos son:",
        C_R1: "Participar es su decisión. Puede decir que no, y su atención continuará.",
        C_R2: "Puede hacer preguntas en cualquier momento, tantas veces como necesite.",
        C_R3: "Puede cambiar de opinión más adelante, incluso después de firmar.",
        C_NEXT: "Siguiente paso: hable con su médico, lleve sus preguntas y firme solo cuando se sienta seguro/a.",
        R_BLEED: "Sangrado que puede necesitar tratamiento.",
        R_INF: "Una infección en la herida o dentro del cuerpo.",
        R_BILE: "Muy raramente, lesión del conducto que lleva la bilis desde el hígado.",
        R_CLOT: "Coágulos de sangre en las piernas que pueden viajar a los pulmones.",
        R_OPEN: "El cirujano puede necesitar cambiar a un corte más grande para terminar con seguridad.",
        R_ANES: "Una reacción al medicamento que lo mantiene dormido o cómodo.",
        R_KIDNEY: "El contraste usado para las imágenes puede sobrecargar los riñones.",
        R_ARRH: "Un latido irregular del corazón durante el procedimiento.",
        R_STROKE: "Muy raramente, un derrame cerebral o un infarto.",
        R_RESTEN: "La arteria estrechada puede volver a estrecharse más adelante.",
        R_STIFF: "La rodilla nueva puede sentirse rígida; la terapia ayuda.",
        R_LOOSE: "Con los años, el implante puede aflojarse y necesitar reemplazo.",
        R_NERVE: "Muy raramente, daño a un nervio que causa entumecimiento o debilidad.",
        R_PERF: "Muy raramente, un pequeño desgarro en la pared del intestino.",
        R_SEDA: "El medicamento relajante lo deja somnoliento por horas; no debe conducir a casa.",
        Q1: "¿Qué pasa si decido no hacerme este procedimiento?",
        Q2: "¿Qué tan probables son los riesgos graves en alguien como yo?",
        Q3: "¿Quién hará el procedimiento y cuántos ha realizado?",
        Q4: "¿Cómo se sentirá la primera semana de recuperación?",
        Q5: "¿Puedo cambiar de opinión después de firmar?",
        Q6: "¿Qué debo suspender o tomar antes del procedimiento: comida, bebidas, medicamentos?",
        Q_BP: "¿Puedo tomar mis pastillas de la presión por la mañana?",
        N_CHOLE: "Extirpación de la vesícula biliar",
        N_CATH: "Revisión de las arterias del corazón (angiografía y posible stent)",
        N_KNEE: "Reemplazo de rodilla",
        N_COLON: "Revisión del intestino (colonoscopia)",
        P_CHOLE["why"]: "Su equipo médico recomienda este procedimiento porque los cálculos biliares siguen causando ataques dolorosos.",
        P_CHOLE["what"]: "Estará dormido/a bajo anestesia. El cirujano hace 3–4 cortes pequeños, usa una cámara diminuta y extirpa la vesícula biliar.",
        P_CHOLE["prep"]: "No coma ni beba nada durante las 6 horas previas a la cirugía.",
        P_CHOLE["ben"]: "Los ataques dolorosos deberían detenerse y se previenen futuros problemas de la vesícula.",
        P_CHOLE["alt"]: "Analgésicos y cambios en la dieta mientras se vigilan los síntomas, pero los ataques pueden volver.",
        P_CHOLE["rec"]: "La mayoría de las personas vuelve a casa en 1–2 días, camina el mismo día y evita levantar peso durante dos semanas.",
        P_CATH["why"]: "Su equipo médico recomienda este procedimiento porque una de las arterias de su corazón está estrecha y puede limitar el flujo de sangre.",
        P_CATH["what"]: "Se guía un tubo fino desde la muñeca o la ingle hasta el corazón. Un contraste muestra las arterias en rayos X. Si hace falta, una pequeña malla (stent) abre el estrechamiento.",
        P_CATH["prep"]: "Informe al equipo sobre cualquier anticoagulante. No coma durante las 6 horas previas.",
        P_CATH["ben"]: "Mejor flujo de sangre al corazón, menos dolor de pecho y menor riesgo de infarto.",
        P_CATH["alt"]: "Medicamentos y cambios de estilo de vida, o cirugía de bypass para bloqueos más complejos.",
        P_CATH["rec"]: "La mayoría vuelve a casa el mismo día o a la mañana siguiente y deja descansar la muñeca o la ingle unos días.",
        P_KNEE["why"]: "Su equipo médico recomienda este procedimiento porque la artritis ha desgastado la articulación y el dolor limita su vida diaria.",
        P_KNEE["what"]: "Mientras está bajo anestesia, las superficies dañadas del hueso se reemplazan con piezas de metal y plástico que forman una articulación nueva.",
        P_KNEE["prep"]: "Organice ayuda en casa para las primeras semanas y suspenda anticoagulantes solo según indicación.",
        P_KNEE["ben"]: "Menos dolor y mayor facilidad para caminar y realizar actividades diarias.",
        P_KNEE["alt"]: "Analgésicos, inyecciones, fisioterapia y ayudas para caminar alivian los síntomas, pero no reparan la articulación.",
        P_KNEE["rec"]: "Se pondrá de pie con apoyo en un día. La fisioterapia durante 6–12 semanas devuelve la fuerza.",
        P_COLON["why"]: "Su equipo médico recomienda este procedimiento para encontrar la causa de sus síntomas y prevenir el cáncer de intestino extirpando pequeños crecimientos llamados pólipos.",
        P_COLON["what"]: "Mientras está relajado/a y somnoliento/a, una cámara flexible examina el intestino. Los crecimientos pequeños pueden extirparse sin dolor durante la misma prueba.",
        P_COLON["prep"]: "Siga la dieta especial y tome el medicamento de limpieza intestinal el día anterior.",
        P_COLON["ben"]: "Los problemas se detectan temprano y extirpar pólipos previene el cáncer.",
        P_COLON["alt"]: "Una tomografía (TC) del intestino es una opción, pero no puede extirpar crecimientos.",
        P_COLON["rec"]: "Vuelve a casa el mismo día cuando pasa el efecto del relajante. Alguien debe llevarlo/a a casa.",
    },
    "zh": {
        H_TITLE: "您的手术通俗说明", H_WHY: "为什么建议进行", H_WHAT: "将会发生什么",
        H_BEN: "主要益处", H_RISK: "需要了解的风险", H_ALT: "其他选择",
        H_REC: "康复", H_RIGHTS: "您的权利",
        C_INTRO: "本指南用通俗的语言解释您的手术。它基于您医院批准的同意书。",
        C_WARM: "我们希望您在了解情况后做好准备。不必着急——请慢慢来。",
        C_RISKS: "任何手术都有风险。您的医疗团队会努力预防。主要风险包括：",
        C_R1: "是否参加由您决定。您可以拒绝，您的治疗仍会继续。",
        C_R2: "您可以随时提问，需要问多少次都可以。",
        C_R3: "即使签字之后，您仍可改变主意。",
        C_NEXT: "下一步：与您的医生交谈，带上您的问题，只有在准备好时才签字。",
        Q1: "如果我选择不做这个手术，会怎样？",
        Q2: "像我这样的情况，严重风险的可能性有多大？",
        Q3: "由谁来做手术？他们做过多少例？",
        Q4: "术后第一周会有什么感觉？",
        Q5: "签字后我还能改变主意吗？",
        Q6: "手术前我需要停用或服用什么——食物、饮料、药物？",
        N_CHOLE: "胆囊切除术", N_CATH: "心脏血管检查（造影及可能的支架）",
        N_KNEE: "膝关节置换术", N_COLON: "肠道检查（结肠镜）",
        R_PERF: "极少数情况下，肠壁出现小裂口。",
        R_BLEED: "可能需要处理的出血。",
        R_SEDA: "镇静药物会让您困倦数小时；不可自行开车回家。",
        P_COLON["why"]: "您的医疗团队建议此检查，以查明症状原因，并通过切除称为息肉的小赘生物来预防肠癌。",
        P_COLON["what"]: "在您放松、困倦时，一根柔软的摄像管检查肠道。小的赘生物可在同一次检查中无痛切除。",
        P_COLON["prep"]: "前一天请遵循特殊饮食并服用清肠药物。",
        P_COLON["ben"]: "及早发现问题，切除息肉可以预防癌症。",
        P_COLON["alt"]: "也可以选择肠道CT扫描，但它无法切除赘生物。",
        P_COLON["rec"]: "镇静作用消退后当天即可回家。必须有人开车送您。",
    },
    "ar": {
        H_TITLE: "إجراؤك بلغة بسيطة", H_WHY: "لماذا يُنصح به", H_WHAT: "ماذا سيحدث",
        H_BEN: "الفائدة الرئيسية", H_RISK: "مخاطر يجب معرفتها", H_ALT: "خيارات أخرى",
        H_REC: "التعافي", H_RIGHTS: "حقوقك",
        C_INTRO: "يشرح هذا الدليل إجراءك بلغة بسيطة، ويستند إلى نموذج الموافقة الذي اعتمده مستشفاك.",
        C_WARM: "نريدك أن تشعر بأنك مطّلع ومستعد. لا داعي للعجلة — خذ الوقت الذي تحتاجه.",
        C_RISKS: "لكل إجراء مخاطر، ويعمل فريقك الطبي على الوقاية منها. المخاطر الرئيسية هي:",
        C_R1: "المشاركة اختيارك. يمكنك الرفض، وستستمر رعايتك الصحية.",
        C_R2: "يمكنك طرح الأسئلة في أي وقت، وبعدد المرات التي تحتاجها.",
        C_R3: "يمكنك تغيير رأيك لاحقًا، حتى بعد التوقيع.",
        C_NEXT: "الخطوة التالية: تحدث مع طبيبك، وأحضر أسئلتك، ولا توقّع إلا عندما تكون مستعدًا.",
        Q1: "ماذا يحدث إذا اخترت عدم الخضوع لهذا الإجراء؟",
        Q2: "ما مدى احتمال المخاطر الخطيرة لشخص مثلي؟",
        Q3: "من سينفّذ الإجراء، وكم عدد الحالات التي نفّذها؟",
        Q4: "كيف سيكون الأسبوع الأول من التعافي؟",
        Q5: "هل يمكنني تغيير رأيي بعد التوقيع؟",
        Q6: "ماذا يجب أن أتوقف عنه أو أتناوله قبل الإجراء: الطعام والشراب والأدوية؟",
        N_CHOLE: "استئصال المرارة", N_CATH: "فحص شرايين القلب (قسطرة ودعامة محتملة)",
        N_KNEE: "استبدال مفصل الركبة", N_COLON: "فحص الأمعاء (منظار القولون)",
        R_INF: "التهاب في الجرح أو داخل الجسم.",
        R_CLOT: "جلطات دموية في الساقين قد تنتقل إلى الرئتين.",
        R_STIFF: "قد تشعر الركبة الجديدة بالتصلّب؛ العلاج الطبيعي يساعد.",
        R_LOOSE: "على مدى سنوات، قد ترتخي الزراعة وقد تحتاج إلى استبدال.",
        R_NERVE: "في حالات نادرة جدًا، تلف عصب يسبب خدرًا أو ضعفًا.",
        R_ANES: "تفاعل مع الدواء الذي يبقيك نائمًا أو مرتاحًا.",
    },
    "fr": {
        H_TITLE: "Votre intervention, en langage simple",
        H_WHY: "Pourquoi elle est recommandée", H_WHAT: "Ce qui va se passer",
        H_BEN: "Le bénéfice principal", H_RISK: "Les risques à connaître",
        H_ALT: "Autres options", H_REC: "Rétablissement", H_RIGHTS: "Vos droits",
        C_INTRO: "Ce guide explique votre intervention en langage simple. Il repose sur le formulaire de consentement approuvé par votre hôpital.",
        C_WARM: "Nous voulons que vous vous sentiez informé et prêt. Rien ne presse — prenez le temps qu'il vous faut.",
        C_RISKS: "Toute intervention comporte des risques. Votre équipe s'efforce de les prévenir. Les principaux risques sont :",
        C_R1: "Participer est votre choix. Vous pouvez refuser, et vos soins continueront.",
        C_R2: "Vous pouvez poser des questions à tout moment, autant de fois que nécessaire.",
        C_R3: "Vous pouvez changer d'avis plus tard, même après avoir signé.",
        C_NEXT: "Prochaine étape : parlez avec votre médecin, apportez vos questions et ne signez que lorsque vous êtes prêt.",
        Q1: "Que se passe-t-il si je choisis de ne pas faire cette intervention ?",
        Q2: "Quelle est la probabilité des risques graves pour quelqu'un comme moi ?",
        Q3: "Qui réalisera l'intervention, et combien en a-t-il réalisées ?",
        Q4: "À quoi ressemblera la première semaine de rétablissement ?",
        Q5: "Puis-je changer d'avis après avoir signé ?",
        Q6: "Que dois-je arrêter ou prendre avant l'intervention : nourriture, boissons, médicaments ?",
        N_CHOLE: "Ablation de la vésicule biliaire",
        N_CATH: "Examen des artères du cœur (angiographie et stent possible)",
        N_KNEE: "Remplacement du genou", N_COLON: "Examen de l'intestin (coloscopie)",
    },
    "hi": {
        H_TITLE: "आपकी प्रक्रिया, आसान भाषा में", H_WHY: "यह क्यों सुझाई गई है",
        H_WHAT: "क्या होगा", H_BEN: "मुख्य लाभ", H_RISK: "जोखिम जो जानना ज़रूरी हैं",
        H_ALT: "अन्य विकल्प", H_REC: "स्वास्थ्य लाभ (रिकवरी)", H_RIGHTS: "आपके अधिकार",
        C_INTRO: "यह गाइड आपकी प्रक्रिया को आसान भाषा में समझाती है। यह आपके अस्पताल द्वारा स्वीकृत सहमति फ़ॉर्म पर आधारित है।",
        C_WARM: "हम चाहते हैं कि आप जानकारी लेकर तैयार महसूस करें। कोई जल्दी नहीं है — जितना समय चाहिए लें।",
        C_RISKS: "हर प्रक्रिया में जोखिम होते हैं। आपकी टीम इन्हें रोकने की पूरी कोशिश करती है। मुख्य जोखिम हैं:",
        C_R1: "भाग लेना आपकी पसंद है। आप मना कर सकते हैं, और आपका इलाज जारी रहेगा।",
        C_R2: "आप कभी भी, जितनी बार चाहें, सवाल पूछ सकते हैं।",
        C_R3: "आप बाद में भी मन बदल सकते हैं, हस्ताक्षर के बाद भी।",
        C_NEXT: "अगला कदम: अपने डॉक्टर से बात करें, अपने सवाल साथ लाएँ, और तभी हस्ताक्षर करें जब आप तैयार हों।",
        Q1: "अगर मैं यह प्रक्रिया न कराने का फैसला करूँ तो क्या होगा?",
        Q2: "मुझ जैसे व्यक्ति में गंभीर जोखिम की संभावना कितनी है?",
        Q3: "प्रक्रिया कौन करेगा, और उसने कितनी की हैं?",
        Q4: "रिकवरी का पहला सप्ताह कैसा रहेगा?",
        Q5: "क्या हस्ताक्षर के बाद मैं मन बदल सकता/सकती हूँ?",
        Q6: "प्रक्रिया से पहले मुझे क्या रोकना या लेना है — खाना, पीना, दवाइयाँ?",
        N_CHOLE: "पित्ताशय निकालना",
        N_CATH: "हृदय धमनी जाँच (एंजियोग्राम और संभावित स्टेंट)",
        N_KNEE: "घुटना प्रत्यारोपण", N_COLON: "आंत की जाँच (कोलोनोस्कोपी)",
    },
    "pt": {
        H_TITLE: "O seu procedimento, em linguagem simples",
        H_WHY: "Por que é recomendado", H_WHAT: "O que vai acontecer",
        H_BEN: "O principal benefício", H_RISK: "Riscos que deve conhecer",
        H_ALT: "Outras opções", H_REC: "Recuperação", H_RIGHTS: "Os seus direitos",
        C_INTRO: "Este guia explica o seu procedimento em linguagem simples. Baseia-se no formulário de consentimento aprovado pelo seu hospital.",
        C_WARM: "Queremos que se sinta informado e preparado. Não há pressa — leve o tempo que precisar.",
        C_RISKS: "Todo procedimento tem riscos. A sua equipa trabalha para os prevenir. Os principais riscos são:",
        C_R1: "Participar é a sua escolha. Pode dizer não, e o seu cuidado continuará.",
        C_R2: "Pode fazer perguntas a qualquer momento, quantas vezes precisar.",
        C_R3: "Pode mudar de ideias mais tarde, mesmo depois de assinar.",
        C_NEXT: "Próximo passo: fale com o seu médico, leve as suas perguntas e assine apenas quando se sentir preparado.",
        Q1: "O que acontece se eu decidir não fazer este procedimento?",
        Q2: "Qual é a probabilidade dos riscos graves para alguém como eu?",
        Q3: "Quem fará o procedimento e quantos já fez?",
        Q4: "Como será a primeira semana de recuperação?",
        Q5: "Posso mudar de ideias depois de assinar?",
        Q6: "O que devo parar ou tomar antes do procedimento — comida, bebidas, medicamentos?",
        N_CHOLE: "Remoção da vesícula biliar",
        N_CATH: "Exame das artérias do coração (angiografia e possível stent)",
        N_KNEE: "Substituição do joelho", N_COLON: "Exame do intestino (colonoscopia)",
    },
    "bn": {
        H_TITLE: "আপনার পদ্ধতি, সহজ ভাষায়", H_WHY: "কেন এটি সুপারিশ করা হয়েছে",
        H_WHAT: "কী ঘটবে", H_BEN: "প্রধান উপকার", H_RISK: "ঝুঁকি যা জানা দরকার",
        H_ALT: "অন্যান্য বিকল্প", H_REC: "সুস্থ হয়ে ওঠা", H_RIGHTS: "আপনার অধিকার",
        C_INTRO: "এই নির্দেশিকা আপনার পদ্ধতিটি সহজ ভাষায় ব্যাখ্যা করে। এটি আপনার হাসপাতাল অনুমোদিত সম্মতি ফর্মের উপর ভিত্তি করে।",
        C_WARM: "আমরা চাই আপনি জেনে-বুঝে প্রস্তুত বোধ করুন। তাড়া নেই — যত সময় দরকার নিন।",
        C_RISKS: "প্রতিটি পদ্ধতিতে ঝুঁকি আছে। আপনার দল সেগুলি প্রতিরোধে কাজ করে। প্রধান ঝুঁকিগুলি হলো:",
        C_R1: "অংশ নেওয়া আপনার সিদ্ধান্ত। আপনি না বলতে পারেন, তবুও আপনার চিকিৎসা চলবে।",
        C_R2: "আপনি যেকোনো সময়, যতবার দরকার, প্রশ্ন করতে পারেন।",
        C_R3: "সই করার পরেও আপনি পরে মত বদলাতে পারেন।",
        C_NEXT: "পরবর্তী ধাপ: আপনার ডাক্তারের সাথে কথা বলুন, প্রশ্নগুলি আনুন, এবং প্রস্তুত হলে তবেই সই করুন।",
        Q1: "আমি এই পদ্ধতি না করালে কী হবে?",
        Q2: "আমার মতো কারও ক্ষেত্রে গুরুতর ঝুঁকির সম্ভাবনা কতটা?",
        Q3: "পদ্ধতিটি কে করবেন, এবং তিনি কতটি করেছেন?",
        Q4: "সুস্থ হয়ে ওঠার প্রথম সপ্তাহ কেমন হবে?",
        Q5: "সই করার পরে কি আমি মত বদলাতে পারি?",
        Q6: "পদ্ধতির আগে আমাকে কী বন্ধ বা গ্রহণ করতে হবে — খাবার, পানীয়, ওষুধ?",
        N_CHOLE: "পিত্তথলি অপসারণ",
        N_CATH: "হৃদপিণ্ডের ধমনী পরীক্ষা (অ্যাঞ্জিওগ্রাম ও সম্ভাব্য স্টেন্ট)",
        N_KNEE: "হাঁটু প্রতিস্থাপন", N_COLON: "অন্ত্র পরীক্ষা (কোলনোস্কোপি)",
    },
}

# ----------------------------------------------------------------------------
# Jargon glossary for rule-based rewriting of arbitrary pasted documents
# ----------------------------------------------------------------------------
JARGON: dict[str, str] = {
    "cholecystectomy": "gallbladder removal",
    "cholelithiasis": "gallstones",
    "biliary colic": "painful gallbladder attacks",
    "cholecystitis": "gallbladder inflammation",
    "laparoscopic": "using small cuts and a camera",
    "resect": "remove", "resection": "removal", "excise": "cut out",
    "incision": "cut", "incisions": "cuts",
    "administer": "give", "administered": "given",
    "analgesia": "pain relief", "analgesics": "pain relievers",
    "ambulate": "walk", "ambulation": "walking",
    "hemorrhage": "heavy bleeding", "hematoma": "a collection of blood under the skin",
    "nil per os": "nothing by mouth", "npo": "nothing to eat or drink",
    "intravenous": "into a vein (IV)",
    "sedation": "medicine to make you relaxed and sleepy",
    "anesthesia": "medicine so you do not feel pain",
    "perioperative": "around the time of surgery",
    "postoperative": "after surgery", "preoperative": "before surgery",
    "efficacy": "how well it works", "indications": "reasons",
    "indicated": "recommended", "contraindicated": "not safe for you",
    "morbidity": "illness or harm", "mortality": "death",
    "benign": "not cancer", "malignant": "cancer",
    "polypectomy": "removal of small growths", "polyps": "small growths",
    "arthroplasty": "joint replacement", "osteoarthritis": "wear-and-tear arthritis",
    "catheterization": "threading a thin tube through a blood vessel",
    "stenosis": "narrowing", "restenosis": "narrowing again",
    "occlusion": "blockage", "myocardial infarction": "heart attack",
    "myocardial perfusion": "blood flow to the heart muscle",
    "angina": "chest pain", "arrhythmia": "uneven heartbeat",
    "thromboembolism": "blood clot that travels", "dvt": "blood clot in a deep leg vein",
    "nephropathy": "kidney strain", "fluoroscopic": "live X-ray",
    "iodinated contrast": "X-ray dye", "contrast": "X-ray dye",
    "antiplatelet therapy": "medicines that prevent clots",
    "anticoagulants": "blood thinners", "prophylaxis": "prevention",
    "sequelae": "after-effects", "edema": "swelling",
    "conservative management": "careful watching without surgery",
    "watchful waiting": "careful watching", "ad hoc": "at the same time",
    "multivessel disease": "blockages in several arteries",
    "coronary ostia": "openings of the heart arteries",
    "radial": "wrist", "femoral": "groin", "strenuous": "hard",
    "voluntary": "your choice", "withdraw consent": "change your mind",
    "discharged": "sent home", "oral": "by mouth",
}

# ----------------------------------------------------------------------------
# Approved source consent documents (fictional)
# ----------------------------------------------------------------------------
RAW_CHOLE = """# Laparoscopic Cholecystectomy
Version 3.2 | Approved by Clinical Governance Board | Ref CG-2026-041

## Purpose
Elective cholecystectomy is indicated for symptomatic cholelithiasis with recurrent biliary colic. The objective is to resect the gallbladder to prevent recurrent attacks and complications such as cholecystitis.

## Procedure
Under general anesthesia, the surgeon will create small incisions in the abdomen and perform laparoscopic resection of the gallbladder. Intravenous analgesia will be administered perioperatively. Patients must remain nil per os (NPO) for six hours preoperatively.

## Benefits
The expected efficacy is relief of biliary colic and prevention of future gallbladder attacks. Most patients ambulate within 24 hours postoperatively.

## Risks
- [uncommon|serious] Hemorrhage requiring transfusion or reoperation.
- [uncommon|mild] Wound infection at incision sites.
- [rare|serious] Injury to the common bile duct.
- [rare|serious] Venous thromboembolism (DVT) with possible pulmonary embolism.
- [uncommon|moderate] Conversion to open cholecystectomy via larger incision.
- [rare|serious] Adverse reaction to anesthesia.

## Alternatives
Conservative management with analgesia and dietary modification; watchful waiting. Declining surgery may result in recurrent biliary colic or cholecystitis.

## Recovery
Most patients are discharged within 24-48 hours. Avoid heavy lifting for two weeks. Mild postoperative discomfort is managed with oral analgesia. Follow-up in two weeks.

## Your Rights
Participation is voluntary. You may refuse or withdraw consent at any time without affecting your future care. You may request an interpreter and ask questions before signing.
"""

RAW_CATH = """# Cardiac Catheterization with Possible PCI
Version 2.1 | Approved by Clinical Governance Board | Ref CG-2026-017

## Purpose
Diagnostic coronary angiography is indicated for suspected obstructive coronary artery disease with exertional angina. PCI with stent implantation may be performed ad hoc for significant stenosis.

## Procedure
Under local anesthesia with conscious sedation, arterial access is obtained via radial or femoral approach. A catheter is advanced to the coronary ostia and iodinated contrast is administered for fluoroscopic imaging. If indicated, balloon angioplasty and drug-eluting stent deployment will be performed. Patients remain NPO for six hours preoperatively.

## Benefits
The expected efficacy is improved myocardial perfusion, reduction of angina, and decreased risk of myocardial infarction.

## Risks
- [uncommon|mild] Hemorrhage or hematoma at the arterial access site.
- [uncommon|moderate] Contrast-induced nephropathy (kidney strain from the dye).
- [uncommon|moderate] Arrhythmia during catheter manipulation.
- [rare|serious] Myocardial infarction or stroke.
- [uncommon|moderate] Restenosis requiring repeat intervention.

## Alternatives
Optimal medical therapy and lifestyle modification; coronary artery bypass grafting for complex multivessel disease. Declining may result in progressive angina or infarction.

## Recovery
Ambulation within hours after radial access; most patients are discharged the same day. Avoid strenuous activity for several days. Dual antiplatelet therapy is required after stenting.

## Your Rights
Participation is voluntary. You may refuse or withdraw consent at any time without affecting your future care. You may request an interpreter and ask questions before signing.
"""

RAW_KNEE = """# Total Knee Arthroplasty
Version 1.4 | Approved by Clinical Governance Board | Ref CG-2026-009

## Purpose
Total knee arthroplasty is indicated for end-stage osteoarthritis with persistent pain and functional limitation despite conservative management.

## Procedure
Under general or spinal anesthesia, the damaged articular surfaces are resected and replaced with metal and polyethylene components. Intravenous analgesia is administered perioperatively. Anticoagulants must be managed preoperatively as directed.

## Benefits
The expected efficacy is substantial pain reduction and improved ambulation and daily function.

## Risks
- [uncommon|serious] Deep joint infection requiring further surgery.
- [uncommon|serious] Venous thromboembolism (DVT) with possible pulmonary embolism.
- [common|mild] Postoperative stiffness requiring physiotherapy.
- [uncommon|moderate] Implant loosening over years requiring revision arthroplasty.
- [rare|serious] Nerve injury causing numbness or weakness.
- [rare|serious] Adverse reaction to anesthesia.

## Alternatives
Analgesia, injections, physiotherapy, and walking aids provide symptomatic relief but do not restore the joint surface.

## Recovery
Assisted standing within 24 hours. Physiotherapy for 6-12 weeks restores strength and range of motion. Arrange home support for the first weeks.

## Your Rights
Participation is voluntary. You may refuse or withdraw consent at any time without affecting your future care. You may request an interpreter and ask questions before signing.
"""

RAW_COLON = """# Colonoscopy with Possible Polypectomy
Version 2.0 | Approved by Clinical Governance Board | Ref CG-2026-023

## Purpose
Colonoscopy is indicated for evaluation of lower gastrointestinal symptoms and for prevention of colorectal malignancy via polypectomy of detected polyps.

## Procedure
Under conscious sedation, a flexible colonoscope examines the colon. Detected polyps may be removed by snare polypectomy during the same examination. A bowel-cleansing regimen and dietary restriction are required the day before.

## Benefits
The expected efficacy is early detection of pathology and prevention of malignancy through removal of benign polyps.

## Risks
- [rare|serious] Perforation of the bowel wall.
- [uncommon|mild] Bleeding after polypectomy.
- [common|mild] Prolonged sedation effect; driving is prohibited for the remainder of the day.

## Alternatives
CT colonography is an alternative diagnostic examination but does not permit polypectomy.

## Recovery
Patients are discharged the same day once sedation resolves. A responsible adult must provide transport. Resume normal diet as advised.

## Your Rights
Participation is voluntary. You may refuse or withdraw consent at any time without affecting your future care. You may request an interpreter and ask questions before signing.
"""

EXPECTED_SECTIONS = ["Purpose", "Procedure", "Benefits", "Risks",
                     "Alternatives", "Recovery", "Your Rights"]

# ----------------------------------------------------------------------------
# Utilities
# ----------------------------------------------------------------------------
def esc(x: Any) -> str:
    return html.escape(str(x))


def now() -> datetime:
    return datetime.now()


def iso(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%d %H:%M")


def h12(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()[:12]


def canon(o: Any) -> str:
    return json.dumps(o, sort_keys=True, ensure_ascii=False)


def split_sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    return [p for p in parts if p]


def _syll(word: str) -> int:
    w = re.sub(r"[^a-z]", "", word.lower())
    if not w:
        return 1
    groups = len(re.findall(r"[aeiouy]+", w))
    if w.endswith("e") and groups > 1:
        groups -= 1
    return max(1, groups)


def readability(text: str) -> dict[str, float]:
    """Flesch-Kincaid grade and Reading Ease via a syllable heuristic."""
    sents = split_sentences(text)
    words = re.findall(r"[A-Za-z'’-]+", text)
    ns, nw = max(1, len(sents)), max(1, len(words))
    syl = sum(_syll(w) for w in words)
    grade = 0.39 * (nw / ns) + 11.8 * (syl / nw) - 15.59
    fre = 206.835 - 1.015 * (nw / ns) - 84.6 * (syl / nw)
    return {"grade": round(max(0.0, min(18.0, grade)), 1),
            "fre": round(max(0.0, min(100.0, fre)), 1),
            "words": nw, "sents": ns, "avg": round(nw / ns, 1)}


def parse_consent(raw: str) -> tuple[str, dict[str, str], list[dict[str, str]]]:
    title = "Untitled consent"
    m = re.search(r"^#\s+(.+)$", raw, re.M)
    if m:
        title = m.group(1).strip()
    sections: dict[str, str] = {}
    risks: list[dict[str, str]] = []
    current = None
    buf: list[str] = []
    for line in raw.splitlines():
        hm = re.match(r"^##\s+(.+)$", line)
        if hm:
            if current:
                sections[current] = "\n".join(buf).strip()
            current = hm.group(1).strip()
            buf = []
        elif current:
            rm = re.match(r"^-\s*\[(\w+)\|(\w+)\]\s*(.+)$", line.strip())
            if rm and current.lower() == "risks":
                risks.append({"lik": rm.group(1), "sev": rm.group(2),
                              "text": rm.group(3)})
            else:
                buf.append(line)
    if current:
        sections[current] = "\n".join(buf).strip()
    return title, sections, risks


def rewrite_raw(text: str) -> tuple[str, list[tuple[str, str]]]:
    """Rule-based plain-language pass: glossary swaps + sentence splitting."""
    hits: list[tuple[str, str]] = []
    out = text
    for term, plain in sorted(JARGON.items(), key=lambda kv: -len(kv[0])):
        pat = re.compile(r"\b" + re.escape(term) + r"\b", re.I)
        if pat.search(out):
            hits.append((term, plain))

            def _sub(m: re.Match, p: str = plain) -> str:
                return p[0].upper() + p[1:] if m.group(0)[0].isupper() else p
            out = pat.sub(_sub, out)
    new_sents: list[str] = []
    for s in split_sentences(out):
        if len(s.split()) > 22:
            pieces = re.split(r";\s*|,\s+and\s+|,\s+which\s+", s)
            for p in pieces:
                p = p.strip().rstrip(".")
                if p:
                    new_sents.append(p[0].upper() + p[1:] + ".")
        else:
            new_sents.append(s)
    return " ".join(new_sents), hits


def jargon_hits(raw: str) -> list[dict[str, Any]]:
    rows = []
    for term, plain in JARGON.items():
        n = len(re.findall(r"\b" + re.escape(term) + r"\b", raw, re.I))
        if n:
            rows.append({"Clinical term": term, "Plain language": plain, "Hits": n})
    rows.sort(key=lambda r: -r["Hits"])
    return rows


def word_diff_html(a: str, b: str) -> str:
    aw, bw = a.split(), b.split()
    sm = difflib.SequenceMatcher(None, aw, bw)
    out: list[str] = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            out.append(esc(" ".join(aw[i1:i2])))
        elif tag == "delete":
            out.append(f'<span class="ddel">{esc(" ".join(aw[i1:i2]))}</span>')
        elif tag == "insert":
            out.append(f'<span class="dadd">{esc(" ".join(bw[j1:j2]))}</span>')
        else:
            out.append(f'<span class="ddel">{esc(" ".join(aw[i1:i2]))}</span>')
            out.append(f'<span class="dadd">{esc(" ".join(bw[j1:j2]))}</span>')
    return " ".join(out)


# ----------------------------------------------------------------------------
# Domain operations
# ----------------------------------------------------------------------------
def audit(cb: dict, actor: str, action: str, target: str,
          details: str = "", ts: datetime | None = None) -> None:
    ts = ts or now()
    prev = cb["audit"][-1]["hash"] if cb["audit"] else "GENESIS"
    core = {"ts": iso(ts), "actor": actor, "action": action,
            "target": target, "details": details}
    entry = {"id": f"A-{len(cb['audit']) + 1:04d}", **core,
             "prev": prev, "hash": h12(prev + canon(core))}
    cb["audit"].append(entry)


def audit_once(cb: dict, actor: str, action: str, target: str,
               details: str = "") -> None:
    if not any(a["action"] == action and a["target"] == target
               for a in cb["audit"]):
        audit(cb, actor, action, target, details)


def rechain_audit(cb: dict) -> None:
    prev = "GENESIS"
    for a in cb["audit"]:
        core = {k: a[k] for k in ("ts", "actor", "action", "target", "details")}
        a["prev"] = prev
        a["hash"] = h12(prev + canon(core))
        prev = a["hash"]


def verify_audit(cb: dict) -> tuple[bool, str]:
    prev = "GENESIS"
    for a in cb["audit"]:
        core = {k: a[k] for k in ("ts", "actor", "action", "target", "details")}
        if a["prev"] != prev or a["hash"] != h12(prev + canon(core)):
            return False, a["id"]
        prev = a["hash"]
    return True, ""


def record_payload(r: dict) -> dict:
    return {k: r[k] for k in ("id", "pid", "vid", "doc_id", "lang", "method",
                              "interpreter", "teachback", "qs_total",
                              "qs_answered", "created", "clinician",
                              "content_hash", "profile")}


def seal_records(cb: dict) -> None:
    prev = "GENESIS"
    for r in cb["records"]:
        r["prev"] = prev
        r["hash"] = h12(prev + canon(record_payload(r)))
        prev = r["hash"]


def verify_records(records: list[dict]) -> tuple[bool, str]:
    prev = "GENESIS"
    for r in records:
        if r["prev"] != prev or r["hash"] != h12(prev + canon(record_payload(r))):
            return False, r["id"]
        prev = r["hash"]
    return True, ""


def build_blocks(doc: dict, tone: str, target: int,
                 include: dict[str, bool]) -> list[tuple[str, str]]:
    p = doc["plain"]
    b: list[tuple[str, str]] = [("h", H_TITLE)]
    if tone != "Brief" and target > 5:
        b.append(("p", C_INTRO))
    if tone == "Warm":
        b.append(("p", C_WARM))
    b += [("h", H_WHY), ("p", p["why"]),
          ("h", H_WHAT), ("p", p["what"]), ("p", p["prep"]),
          ("h", H_BEN), ("p", p["ben"])]
    if include.get("risks", True):
        b += [("h", H_RISK), ("p", C_RISKS)]
        b += [("li", r) for r in p["risks"]]
    if include.get("alternatives", True):
        b += [("h", H_ALT), ("p", p["alt"])]
    b += [("h", H_REC), ("p", p["rec"]),
          ("h", H_RIGHTS), ("li", C_R1), ("li", C_R2), ("li", C_R3),
          ("p", C_NEXT)]
    return b


def blocks_text(blocks: list[tuple[str, str]]) -> str:
    return " ".join(t for k, t in blocks if k != "h")


def translate_blocks(blocks: list[tuple[str, str]],
                     lang: str) -> list[dict[str, Any]]:
    code = LANGS.get(lang, "en")
    table = TM.get(code, {})
    out = []
    for kind, en in blocks:
        if code == "en":
            out.append({"kind": kind, "en": en, "tx": en, "ok": True})
        else:
            tx = table.get(en)
            out.append({"kind": kind, "en": en,
                        "tx": tx if tx else en, "ok": tx is not None})
    return out


def coverage(tx: list[dict]) -> float:
    return sum(1 for b in tx if b["ok"]) / max(1, len(tx))


def q_text(q: dict, lang: str) -> tuple[str, bool]:
    code = LANGS.get(lang, "en")
    if code == "en":
        return q["text_en"], True
    tx = TM.get(code, {}).get(q["text_en"])
    return (tx, True) if tx else (q["text_en"], False)


def make_version(cb: dict, pid: str, tone: str, target: int, lang: str,
                 include: dict[str, bool], easy: bool,
                 author: str = "ConsentBridge engine",
                 status: str = "draft") -> dict:
    pat = cb["patients"][pid]
    doc = cb["docs"][pat["doc_id"]]
    blocks = build_blocks(doc, tone, target, include)
    n = len(cb["versions"].get(pid, [])) + 1
    v = {"id": f"V-{pid}-{n}", "n": n, "pid": pid, "doc_id": doc["id"],
         "created": iso(now()), "author": author, "tone": tone,
         "target": target, "lang": lang, "include": dict(include),
         "easy": easy, "blocks": blocks,
         "metrics": readability(blocks_text(blocks)),
         "status": status, "review": None,
         "hash": h12(canon(blocks) + lang)}
    cb["versions"].setdefault(pid, []).append(v)
    audit(cb, author, "version.create", v["id"],
          f"grade {v['metrics']['grade']} • {lang} • tone {tone}")
    return v


def create_record(cb: dict, pid: str, vid: str, method: str,
                  interpreter: bool, teachback: str,
                  clinician: str, rid: str | None = None) -> dict:
    pat = cb["patients"][pid]
    v = next(x for x in cb["versions"][pid] if x["id"] == vid)
    doc = cb["docs"][v["doc_id"]]
    tx = translate_blocks(v["blocks"], v["lang"])
    qs = cb["questions"].get(pid, [])
    content = handout_txt(cb, pid, tx, pat["profile"], meta=None)
    rid = rid or f"REC-{pid}-{len(cb['records']) + 1:02d}"
    r = {"id": rid, "pid": pid, "vid": vid, "doc_id": doc["id"],
         "lang": v["lang"], "profile": dict(pat["profile"]),
         "method": method, "interpreter": interpreter,
         "teachback": teachback, "qs_total": len(qs),
         "qs_answered": sum(1 for q in qs if q["answered"]),
         "created": iso(now()), "clinician": clinician,
         "content_hash": h12(content + v["lang"] + canon(pat["profile"])),
         "prev": "", "hash": ""}
    cb["records"] = [x for x in cb["records"] if x["id"] != rid]
    cb["records"].append(r)
    seal_records(cb)
    audit(cb, clinician, "record.seal", rid,
          f"teach-back noted • {r['qs_answered']}/{r['qs_total']} questions answered")
    return r


def display_name(cb: dict, pid: str) -> str:
    if cb["settings"]["deid"]:
        return f"Patient {pid}"
    return cb["patients"][pid]["name"]


# ----------------------------------------------------------------------------
# Handout rendering (accessibility conversion lives here)
# ----------------------------------------------------------------------------
THEMES = {
    "Standard": {"bg": "#FFFDF8", "fg": "#12312E", "accent": "#0E7C74",
                 "border": "#DCE5DF", "muted": "#5B6B67"},
    "High contrast": {"bg": "#FFFFFF", "fg": "#000000", "accent": "#005F56",
                      "border": "#000000", "muted": "#222222"},
    "Dark": {"bg": "#0B1220", "fg": "#E6EDF3", "accent": "#5EEAD4",
             "border": "#334155", "muted": "#94A3B8"},
}


def handout_html(cb: dict, pid: str, tx: list[dict], profile: dict,
                 meta: dict | None = None, include_questions: bool = True) -> str:
    pat = cb["patients"][pid]
    doc = cb["docs"][pat["doc_id"]]
    code = LANGS.get(pat["lang"], "en")
    th = THEMES.get(profile["contrast"], THEMES["Standard"])
    fam = "Verdana, Arial, sans-serif" if profile["dys"] else "'Segoe UI', Arial, sans-serif"
    dir_attr = "rtl" if code in RTL else "ltr"
    pending = [b for b in tx if not b["ok"]]
    body: list[str] = []
    body.append(f'<div class="hd-kicker">{esc(cb["settings"]["institution"])}</div>')
    body.append(f'<h1>{esc(tx[0]["tx"] if tx and tx[0]["kind"] == "h" else H_TITLE)}</h1>')
    body.append(f'<div class="hd-sub">{esc(display_name(cb, pid))} • {esc(TM.get(code, {}).get(doc["plain"]["name"], doc["plain"]["name"]))}</div>')
    if pending:
        body.append(f'<div class="pending">⚠ {len(pending)} segment(s) await certified translation. '
                    f'English fallback is shown and clearly flagged. A human translator must verify before delivery.</div>')
    ul_open = False
    for b in tx[1:] if tx and tx[0]["kind"] == "h" else tx:
        kind, text = b["kind"], b["tx"]
        flag = "" if b["ok"] else ' <span class="flag">[pending translation]</span>'
        if kind == "li":
            if not ul_open:
                body.append("<ul>")
                ul_open = True
            body.append(f"<li>{esc(text)}{flag}</li>")
            continue
        if ul_open:
            body.append("</ul>")
            ul_open = False
        if kind == "h":
            body.append(f"<h2>{esc(text)}{flag}</h2>")
        elif profile["easy"]:
            items = "".join(f"<li>{esc(s)}{flag}</li>" for s in split_sentences(text))
            body.append(f"<ul>{items}</ul>")
        else:
            body.append(f"<p>{esc(text)}{flag}</p>")
    if ul_open:
        body.append("</ul>")
    if include_questions:
        qs = cb["questions"].get(pid, [])
        if qs:
            qhead = {"es": "Sus preguntas para el médico", "fr": "Vos questions pour le médecin",
                     "ar": "أسئلتك للطبيب", "hi": "डॉक्टर के लिए आपके सवाल",
                     "zh": "您想问医生的问题", "pt": "As suas perguntas para o médico",
                     "bn": "ডাক্তারের জন্য আপনার প্রশ্ন"}.get(code, "Your questions for the clinician")
            body.append(f"<h2>❓ {esc(qhead)}</h2><ol class='qs'>")
            prio = {3: "High", 2: "Medium", 1: "Low"}
            for q in qs:
                t, ok = q_text(q, pat["lang"])
                flag = "" if ok else ' <span class="flag">[pending translation]</span>'
                ans = ""
                if q["answered"] and q["answer"]:
                    ans = f'<div class="ans">✓ {esc(q["answer"])}</div>'
                body.append(f'<li><b>{esc(t)}</b>{flag} '
                            f'<span class="qp">{prio[q["prio"]]} • {esc(q["cat"])}</span>{ans}</li>')
            body.append("</ol>")
    if meta:
        metaline = (f'Record {meta["id"]} • sealed {meta["created"]} • '
                    f'clinician {meta["clinician"]} • method {meta["method"]}<br>'
                    f'content {meta["content_hash"]} • chain {meta["hash"]}')
    else:
        metaline = "Preview — not yet delivered or sealed."
    body.append(f'<div class="meta">Source: {esc(doc["title"])} v{esc(doc["version"])} '
                f'({esc(doc["ref"])}) • source hash {esc(doc["hash"])}<br>{metaline}<br>'
                f'Fictional demonstration data — not medical advice. Human clinician review required.</div>')
    css = f"""
    <style>
      html,body{{margin:0;padding:0;background:{th['bg']};}}
      body{{padding:26px 30px;color:{th['fg']};font-family:{fam};
        font-size:{profile['font']}px;line-height:{profile['line']};
        letter-spacing:{profile['space']}em;}}
      ::-webkit-scrollbar{{width:10px;height:10px;}}
      ::-webkit-scrollbar-track{{background:{th['bg']};}}
      ::-webkit-scrollbar-thumb{{background:{th['accent']};border-radius:8px;
        border:2px solid {th['bg']};}}
      ::-webkit-scrollbar-thumb:hover{{background:{th['fg']};}}
      .hd-kicker{{font-size:.6em;letter-spacing:.14em;text-transform:uppercase;
        color:{th['accent']};font-weight:700;}}
      h1{{font-size:1.5em;margin:.25em 0 .1em;line-height:1.25;}}
      .hd-sub{{color:{th['muted']};font-size:.78em;margin-bottom:1em;
        border-bottom:2px solid {th['border']};padding-bottom:.8em;}}
      h2{{font-size:1.12em;margin:1.3em 0 .45em;border-left:5px solid {th['accent']};
        padding-left:12px;}}
      p{{margin:.5em 0;}} ul,ol{{margin:.4em 0 .8em;padding-left:1.4em;}}
      li{{margin:.5em 0;}}
      .pending{{background:#FEF3C7;color:#78350F;border:2px solid #D97706;
        padding:12px 14px;border-radius:10px;font-size:.72em;margin:12px 0;}}
      .flag{{color:#B45309;font-size:.7em;font-weight:700;}}
      .qs li{{margin:.8em 0;}} .qp{{display:inline-block;font-size:.62em;
        background:{th['accent']};color:{th['bg']};border-radius:20px;
        padding:2px 10px;margin-left:8px;vertical-align:middle;}}
      .ans{{font-size:.78em;color:{th['accent']};margin-top:.25em;}}
      .meta{{font-size:.6em;color:{th['muted']};border-top:2px dashed {th['border']};
        margin-top:28px;padding-top:14px;font-family:Consolas,monospace;
        line-height:1.7;word-break:break-all;}}
    </style>"""
    return (f'<!DOCTYPE html><html dir="{dir_attr}" lang="{code}"><head>'
            f'<meta charset="utf-8">{css}</head><body>{"".join(body)}</body></html>')


def handout_txt(cb: dict, pid: str, tx: list[dict], profile: dict,
                meta: dict | None) -> str:
    pat = cb["patients"][pid]
    doc = cb["docs"][pat["doc_id"]]
    lines = [cb["settings"]["institution"],
             f"{display_name(cb, pid)} — {doc['plain']['name']}", ""]
    for b in tx:
        mark = "" if b["ok"] else " [PENDING CERTIFIED TRANSLATION]"
        if b["kind"] == "h":
            lines += ["", b["tx"].upper() + mark]
        elif b["kind"] == "li":
            lines.append("  • " + b["tx"] + mark)
        else:
            lines.append(b["tx"] + mark)
    qs = cb["questions"].get(pid, [])
    if qs:
        lines += ["", "QUESTIONS FOR THE CLINICIAN"]
        for i, q in enumerate(qs, 1):
            t, ok = q_text(q, pat["lang"])
            mark = "" if ok else " [pending translation]"
            lines.append(f"{i}. ({q['cat']}) {t}{mark}")
            if q["answered"] and q["answer"]:
                lines.append(f"   Answer: {q['answer']}")
    lines += ["", f"Source: {doc['title']} v{doc['version']} ({doc['ref']})",
              "Fictional demo data — not medical advice."]
    if meta:
        lines.append(f"Record {meta['id']} • chain hash {meta['hash']}")
    return "\n".join(lines)


def sr_script(cb: dict, pid: str, tx: list[dict]) -> str:
    """Screen-reader friendly linear script: no symbols, explicit structure."""
    pat = cb["patients"][pid]
    lines = [f"Audio guide for {display_name(cb, pid)}.",
             f"Language: {pat['lang']}.",
             "This guide has sections. Each section is announced before it is read.", ""]
    n = 0
    for b in tx:
        if not b["ok"]:
            lines.append("Note: the next part is not yet translated and is read in English.")
        if b["kind"] == "h":
            n += 1
            lines += ["", f"Section {n}: {b['tx']}."]
        elif b["kind"] == "li":
            lines.append(f"Item: {b['tx']}")
        else:
            lines.append(b["tx"])
    qs = cb["questions"].get(pid, [])
    if qs:
        lines += ["", "Your questions for the clinician."]
        for i, q in enumerate(qs, 1):
            t, _ = q_text(q, pat["lang"])
            lines.append(f"Question {i}: {t}")
    lines += ["", "End of guide. Take your time. You can ask questions at any point."]
    return "\n".join(lines)


# ----------------------------------------------------------------------------
# Seed data
# ----------------------------------------------------------------------------
def _mk_doc(doc_id: str, raw: str, plain: dict, ver: str, ref: str,
            anesthesia: str, site: str, days_ago: int) -> dict:
    title, sections, risks = parse_consent(raw)
    src_text = " ".join(sections.values())
    return {"id": doc_id, "title": title, "version": ver, "ref": ref,
            "raw": raw, "sections": sections, "risks": risks, "plain": plain,
            "anesthesia": anesthesia, "site": site,
            "approved_on": iso(now() - timedelta(days=days_ago)),
            "metrics_before": readability(src_text), "hash": h12(raw)}


def build_caps(total: int, before: float, after: float) -> list[str]:
    return [
        "St. Aurora Medical Center — pre-admission clinic. A fictional patient arrives for her consent conversation.",
        "Meet María Alvarez, 58. She is scheduled for gallbladder removal next week.",
        "María prefers Spanish and reads best with large, high-contrast text.",
        "The care team sends the approved consent form — version 3.2, governance ref CG-2026-041.",
        "ConsentBridge receives the document. Everything runs offline on this device — no API keys, no data leaves.",
        "Extraction begins. The parser locates the purpose of the procedure…",
        "…the procedure steps and the expected benefits.",
        "Risks are parsed with likelihood and severity: six risk items found.",
        "Alternatives and recovery instructions are identified.",
        "Patient rights are extracted — the part that must never be lost in simplification.",
        "Extraction complete: 7 of 7 sections, 6 risks, completeness 100%.",
        "Plain-language rewriting. 'Cholecystectomy' becomes 'gallbladder removal'.",
        "'Laparoscopic' becomes 'small cuts and a tiny camera'.",
        "'Nil per os (NPO)' becomes 'nothing to eat or drink'.",
        "'Hemorrhage' becomes 'heavy bleeding'. 'Analgesia' becomes 'pain relief'.",
        "'Ambulate' becomes 'walk'. Long sentences are split into short ones.",
        "A warm, reassuring tone is applied. Rights and alternatives are kept intact.",
        f"Reading level drops from grade {before} to grade {after} — suitable for everyday reading.",
        "Translation memory engages. Verified Spanish segments are matched one by one.",
        "Clinical terms were pre-verified by the hospital's language service.",
        "Rights statements carry certified translations — accuracy is non-negotiable.",
        f"{max(1, total * 2 // 3)} of {total} segments verified. Any gap would be flagged for a human translator.",
        f"{max(2, total * 5 // 6)} of {total} segments verified. Coverage is tracked, never assumed.",
        f"Translation complete: {total} of {total} segments verified. Coverage 100%.",
        "Accessibility conversion. The handout is rebuilt for María's reading profile.",
        "Font size increases to 22 pixels — large print.",
        "Line spacing opens up to 1.9 for easier tracking.",
        "High-contrast mode: near-black text on white, strong borders.",
        "Letter spacing widens slightly. The layout is now easy to scan.",
        "Question preparation. The system drafts the questions patients most often forget to ask.",
        "'What happens if I say no?' — alternatives, high priority.",
        "'How likely are serious risks for someone like me?' — risks, high priority.",
        "'What will the first week feel like?' — recovery, medium priority.",
        "María adds her own question about her blood-pressure tablets. It joins the list, prioritized.",
        "Five questions organized by category and priority — ready for the clinician.",
        "Clinician review. Dr. Evelyn Chen opens the draft alongside the approved source.",
        "Check 1 — clinical accuracy: every risk and step matches the source.",
        "Check 2 — completeness: nothing important was dropped.",
        f"Check 3 — reading level {after} is at or below target 6. Check 4 — Spanish segments verified.",
        "Dr. Chen signs the review with her name and a note.",
        "Version 1 is APPROVED. The approval is written to the audit trail.",
        "Consent documentation. A communication record is created for María.",
        "The record is sealed with a content hash, chained to the previous record.",
        "Teach-back is noted: María explained the procedure and risks in her own words.",
        "María acknowledges her handout and question sheet. The record is complete.",
        "The audit chain verifies end-to-end — tamper-evident, timestamped, attributable.",
        "Simulation complete. María leaves informed, with questions ready — and everything documented. Explore the live workspace below.",
    ]


SIM_EVENTS: list[tuple[int, str, str]] = [
    (0, "ADMIT", "Patient P-004 María Alvarez checked in (fictional)"),
    (3, "DOC", "Consent DOC-CHOLE v3.2 received • source hash verified"),
    (5, "EXTRACT", "Section parser started"),
    (10, "EXTRACT", "7/7 sections • 6 risks • completeness 100%"),
    (11, "REWRITE", "Jargon glossary engaged"),
    (17, "REWRITE", "Reading grade reduced • tone Warm"),
    (18, "TRANSLATE", "Translation memory es engaged"),
    (23, "TRANSLATE", "All segments verified • coverage 100%"),
    (24, "A11Y", "Profile: large print • high contrast"),
    (28, "A11Y", "Handout rebuilt • font 22px • line 1.9"),
    (29, "QUESTIONS", "4 suggested questions drafted"),
    (33, "QUESTIONS", "Patient question added • priority High"),
    (35, "REVIEW", "Draft submitted to Dr. Evelyn Chen"),
    (40, "REVIEW", "V-P-004-1 APPROVED • signed"),
    (41, "RECORD", "Communication record opened"),
    (44, "RECORD", "REC-P-004-1 sealed • teach-back noted"),
    (45, "AUDIT", "Hash chain verified • 0 anomalies"),
    (46, "DONE", "Simulation complete • workspace unlocked"),
]

SCENE_NAMES = ["Admission", "Extraction", "Plain language", "Translation",
               "Accessibility", "Questions", "Clinician review", "Documentation"]
SCENE_STARTS = [0, 5, 11, 18, 24, 29, 35, 41]
SCENE_ENDS = [5, 11, 18, 24, 29, 35, 41, 47]
SIM_LAST = 46


def seed() -> dict:
    cb: dict[str, Any] = {
        "docs": {}, "patients": {}, "versions": {}, "questions": {},
        "records": [], "audit": [], "translation_queue": [],
        "settings": {"institution": "St. Aurora Medical Center (fictional)",
                     "deid": False, "retention": 90},
        "trash": None, "settled": False,
        "views": [
            {"name": "Spanish handouts", "search": "", "langs": ["Spanish"],
             "method": "All", "sort": "Newest first"},
            {"name": "All records — newest", "search": "", "langs": [],
             "method": "All", "sort": "Newest first"},
        ],
    }
    cb["docs"] = {
        "DOC-CHOLE": _mk_doc("DOC-CHOLE", RAW_CHOLE, P_CHOLE, "3.2",
                             "CG-2026-041", "General anesthesia (asleep)",
                             "Abdomen / gallbladder", 62),
        "DOC-CATH": _mk_doc("DOC-CATH", RAW_CATH, P_CATH, "2.1",
                            "CG-2026-017", "Local + sedation (relaxed, sleepy)",
                            "Heart arteries", 95),
        "DOC-KNEE": _mk_doc("DOC-KNEE", RAW_KNEE, P_KNEE, "1.4",
                            "CG-2026-009", "General or spinal anesthesia",
                            "Knee joint", 120),
        "DOC-COLON": _mk_doc("DOC-COLON", RAW_COLON, P_COLON, "2.0",
                             "CG-2026-023", "Conscious sedation",
                             "Colon / bowel", 40),
    }
    profiles = {
        "P-001": {**DEFAULT_PROFILE, "font": 20},
        "P-002": {**DEFAULT_PROFILE, "easy": True},
        "P-003": dict(DEFAULT_PROFILE),
        "P-004": {**DEFAULT_PROFILE, "font": 22, "line": 1.9, "space": 0.04,
                  "contrast": "High contrast"},
        "P-005": dict(DEFAULT_PROFILE),
        "P-006": {**DEFAULT_PROFILE, "font": 21, "line": 1.9},
    }
    cb["patients"] = {
        "P-001": {"id": "P-001", "name": "James O'Connor", "age": 67,
                  "lang": "English", "needs": ["Hearing aid"],
                  "doc_id": "DOC-KNEE", "clinician": "Dr. Priya Nair",
                  "profile": profiles["P-001"]},
        "P-002": {"id": "P-002", "name": "Aisha Rahman", "age": 45,
                  "lang": "Bengali", "needs": ["Easy-read"],
                  "doc_id": "DOC-CHOLE", "clinician": "Dr. Evelyn Chen",
                  "profile": profiles["P-002"]},
        "P-003": {"id": "P-003", "name": "Luis Herrera", "age": 52,
                  "lang": "Spanish", "needs": [],
                  "doc_id": "DOC-CATH", "clinician": "Dr. Marcus Webb",
                  "profile": profiles["P-003"]},
        "P-004": {"id": "P-004", "name": "María Alvarez", "age": 58,
                  "lang": "Spanish", "needs": ["Low vision", "Large print"],
                  "doc_id": "DOC-CHOLE", "clinician": "Dr. Evelyn Chen",
                  "profile": profiles["P-004"]},
        "P-005": {"id": "P-005", "name": "Wei Chen", "age": 61,
                  "lang": "Mandarin", "needs": [],
                  "doc_id": "DOC-COLON", "clinician": "Dr. Amara Osei",
                  "profile": profiles["P-005"]},
        "P-006": {"id": "P-006", "name": "Fatima Al-Sayed", "age": 39,
                  "lang": "Arabic", "needs": ["RTL layout", "Large print"],
                  "doc_id": "DOC-KNEE", "clinician": "Dr. Priya Nair",
                  "profile": profiles["P-006"]},
    }
    # Audit history (oldest first) — includes aged entries for retention demo.
    old = now() - timedelta(days=120)
    audit(cb, "Clinical Governance Board", "doc.approve", "DOC-KNEE",
          "v1.4 approved for patient communication", ts=old)
    audit(cb, "Clinical Governance Board", "doc.approve", "DOC-CATH",
          "v2.1 approved for patient communication", ts=old + timedelta(days=2))
    audit(cb, "Records Office", "retention.archive", "AUDIT-2025",
          "Prior-year audit compacted", ts=old + timedelta(days=5))
    audit(cb, "Clinical Governance Board", "doc.approve", "DOC-CHOLE",
          "v3.2 approved for patient communication",
          ts=now() - timedelta(days=62))
    audit(cb, "Clinical Governance Board", "doc.approve", "DOC-COLON",
          "v2.0 approved for patient communication",
          ts=now() - timedelta(days=40))

    def seed_version(pid: str, tone: str, target: int, status: str,
                     days: float, review: dict | None = None) -> dict:
        pat = cb["patients"][pid]
        v = make_version(cb, pid, tone, target, pat["lang"],
                         {"risks": True, "alternatives": True},
                         pat["profile"]["easy"])
        v["created"] = iso(now() - timedelta(days=days))
        v["status"] = status
        v["review"] = review
        return v

    v1 = seed_version("P-001", "Warm", 6, "approved", 6,
                      {"reviewer": "Dr. Priya Nair",
                       "note": "Accurate and complete. Large print suits Mr. O'Connor.",
                       "signed": "Dr. Priya Nair",
                       "at": iso(now() - timedelta(days=5))})
    v2 = seed_version("P-002", "Warm", 5, "in_review", 2)
    v3 = seed_version("P-003", "Neutral & factual", 6, "approved", 4,
                      {"reviewer": "Dr. Marcus Webb",
                       "note": "Spanish segments verified. Risks match source.",
                       "signed": "Dr. Marcus Webb",
                       "at": iso(now() - timedelta(days=3))})
    v5 = seed_version("P-005", "Warm", 6, "approved", 3,
                      {"reviewer": "Dr. Amara Osei",
                       "note": "Mandarin segments verified. Sedation warning clear.",
                       "signed": "Dr. Amara Osei",
                       "at": iso(now() - timedelta(days=2))})
    v6a = seed_version("P-006", "Warm", 6, "changes_requested", 5,
                       {"reviewer": "Dr. Priya Nair",
                        "note": "Please complete certified Arabic translation of the recovery section before delivery.",
                        "signed": "Dr. Priya Nair",
                        "at": iso(now() - timedelta(days=4))})
    v6b = seed_version("P-006", "Brief", 5, "draft", 1)

    def qs(pid: str, items: list[tuple[str, str, int, bool, str, str]]) -> None:
        cb["questions"][pid] = []
        for i, (txt, cat, prio, ans, answer, origin) in enumerate(items, 1):
            cb["questions"][pid].append(
                {"id": f"Q-{pid}-{i}", "text_en": txt, "cat": cat,
                 "prio": prio, "answered": ans, "answer": answer,
                 "origin": origin})

    qs("P-001", [(Q1, "Alternatives", 3, True,
                  "Pain may worsen over time; aids and injections remain options.", "Generated"),
                 (Q2, "Risks", 3, True,
                  "Clots are uncommon; blood thinners and early walking reduce risk.", "Generated"),
                 (Q4, "Recovery", 2, False, "", "Generated"),
                 ("Will I need a walker at home?", "Recovery", 2, False, "", "Patient")])
    qs("P-002", [(Q1, "Alternatives", 3, False, "", "Generated"),
                 (Q6, "Preparation", 2, False, "", "Generated"),
                 ("Can my sister stay with me?", "Rights", 1, False, "", "Patient")])
    qs("P-003", [(Q1, "Alternatives", 3, True,
                  "Medicines are an option; bypass is for complex blockages.", "Generated"),
                 (Q2, "Risks", 3, True,
                  "Serious events are rare; the team monitors continuously.", "Generated"),
                 (Q3, "Team", 2, True,
                  "Dr. Webb has performed over 900 angiograms.", "Generated"),
                 (Q6, "Preparation", 2, False, "", "Generated")])
    qs("P-005", [(Q2, "Risks", 3, True,
                  "Bowel tear is very rare; the team checks carefully.", "Generated"),
                 (Q6, "Preparation", 2, True,
                  "Clear diet the day before; cleansing drink as instructed.", "Generated"),
                 ("Who drives me home?", "Recovery", 2, False, "", "Patient")])
    qs("P-006", [(Q1, "Alternatives", 3, True,
                  "Injections and therapy manage pain but do not repair the joint.", "Generated"),
                 (Q4, "Recovery", 2, False, "", "Generated"),
                 (Q5, "Rights", 3, False, "", "Generated"),
                 ("Is the implant metal detectable at airports?", "Recovery", 1, False, "", "Patient")])
    cb["questions"]["P-004"] = []

    for pid, v, days, tb in [
        ("P-001", v1, 5, "Mr. O'Connor restated the purpose and the clot risk, and asked about walking aids."),
        ("P-003", v3, 3, "Sr. Herrera explained the stent step and the bleeding risk in his own words."),
        ("P-005", v5, 2, "Mr. Chen described the prep drink schedule and why he must not drive home."),
    ]:
        r = create_record(cb, pid, v["id"], "In-person", False, tb,
                          v["review"]["reviewer"], rid=f"REC-{pid}-1")
        r["created"] = iso(now() - timedelta(days=days))
    seal_records(cb)
    audit(cb, "Language Service", "tm.verify", "es",
          "Full Spanish memory verified for all four procedures",
          ts=now() - timedelta(days=30))
    audit(cb, "Language Service", "tm.verify", "zh",
          "Mandarin colonoscopy segments verified",
          ts=now() - timedelta(days=20))

    doc = cb["docs"]["DOC-CHOLE"]
    blocks = build_blocks(doc, "Warm", 6, {"risks": True, "alternatives": True})
    before = doc["metrics_before"]["grade"]
    after = readability(blocks_text(blocks))["grade"]
    cb["sim"] = {"frame": 0, "playing": True, "speed": 1.0, "captions": True,
                 "before": before, "after": after, "total": len(blocks),
                 "caps": build_caps(len(blocks), before, after)}
    return cb


# ----------------------------------------------------------------------------
# Simulation milestones — the video writes real, inspectable workspace state
# ----------------------------------------------------------------------------
def sim_milestones(cb: dict, f: int) -> None:
    pid = "P-004"
    if f >= 17 and not cb["versions"].get(pid):
        v = make_version(cb, pid, "Warm", 6, "Spanish",
                         {"risks": True, "alternatives": True}, False)
        v["id"] = "V-P-004-1"
        audit_once(cb, "ConsentBridge engine", "sim.extract", "DOC-CHOLE",
                   "7/7 sections • 6 risks • completeness 100%")
    vs = cb["versions"].get(pid, [])
    v = vs[0] if vs else None
    if f >= 29 and not cb["questions"].get(pid):
        items = [(Q1, "Alternatives", 3), (Q2, "Risks", 3),
                 (Q4, "Recovery", 2), (Q6, "Preparation", 2)]
        cb["questions"][pid] = [
            {"id": f"Q-P-004-{i}", "text_en": t, "cat": c, "prio": p,
             "answered": False, "answer": "", "origin": "Generated"}
            for i, (t, c, p) in enumerate(items, 1)]
        audit_once(cb, "ConsentBridge engine", "sim.questions", pid,
                   "4 suggested questions drafted")
    if f >= 33:
        if not any(q["text_en"] == Q_BP for q in cb["questions"].get(pid, [])):
            cb["questions"][pid].append(
                {"id": "Q-P-004-5", "text_en": Q_BP, "cat": "Preparation",
                 "prio": 3, "answered": False, "answer": "", "origin": "Patient"})
            audit_once(cb, "María Alvarez (fictional)", "sim.patientq", pid,
                       "Blood-pressure medication question added")
    if v and f >= 35 and v["status"] == "draft":
        v["status"] = "in_review"
        audit_once(cb, "ConsentBridge engine", "sim.submit", v["id"],
                   "Submitted to Dr. Evelyn Chen")
    if v and f >= 40 and v["status"] != "approved":
        v["status"] = "approved"
        v["review"] = {"reviewer": "Dr. Evelyn Chen",
                       "note": "Accurate, complete, reading level suitable. Spanish segments verified.",
                       "signed": "Dr. Evelyn Chen", "at": iso(now())}
        audit_once(cb, "Dr. Evelyn Chen", "sim.approve", v["id"],
                   "Signed approval • all checks passed")
    if v and f >= 44 and not any(r["pid"] == pid for r in cb["records"]):
        create_record(cb, pid, v["id"], "In-person", False,
                      "María explained the steps and risks in her own words and listed her questions.",
                      "Dr. Evelyn Chen", rid="REC-P-004-1")
        audit_once(cb, "ConsentBridge engine", "sim.seal", "REC-P-004-1",
                   "Communication record sealed • chain verified")


# ----------------------------------------------------------------------------
# Global CSS — the artifact's own visual language, including scrollbars
# ----------------------------------------------------------------------------
CSS = """
<style>
:root{
  --ink:#12312E; --teal-deep:#0B4F4A; --teal:#0E7C74; --teal-bright:#14B8A6;
  --blue:#2563EB; --amber:#D97706; --rose:#E11D48; --green:#15803D;
  --paper:#F6F3EC; --surface:#FFFDF8; --muted:#5B6B67; --border:#DCE5DF;
}
html,body,.stApp{background:var(--paper);color:var(--ink);
  font-family:'Segoe UI',system-ui,Arial,sans-serif;}
.stApp{background:
  radial-gradient(1100px 500px at 85% -5%, rgba(20,184,166,.10), transparent 60%),
  radial-gradient(900px 480px at -10% 20%, rgba(37,99,235,.07), transparent 55%),
  radial-gradient(700px 400px at 60% 110%, rgba(217,119,6,.06), transparent 60%),
  var(--paper);}
#MainMenu,footer,header[data-testid="stHeader"]{visibility:hidden;height:0;}
.block-container{padding-top:1.2rem;padding-bottom:3rem;max-width:1280px;}
*::-webkit-scrollbar{width:10px;height:10px;}
*::-webkit-scrollbar-track{background:#EFEAE0;border-radius:8px;}
*::-webkit-scrollbar-thumb{background:linear-gradient(180deg,var(--teal),var(--teal-deep));
  border-radius:8px;border:2px solid #EFEAE0;}
*::-webkit-scrollbar-thumb:hover{background:var(--teal-bright);}
section[data-testid="stSidebar"]{
  background:linear-gradient(178deg,#07332F 0%,#0B4F4A 55%,#0E3A54 100%);
  border-right:1px solid rgba(20,184,166,.35);}
section[data-testid="stSidebar"] *{color:#E9F5F1;}
section[data-testid="stSidebar"] ::-webkit-scrollbar-track{background:#07332F;}
section[data-testid="stSidebar"] ::-webkit-scrollbar-thumb{
  background:var(--teal-bright);border:2px solid #07332F;}
section[data-testid="stSidebar"] .stRadio label{font-weight:600;font-size:.95rem;}
section[data-testid="stSidebar"] hr{border-color:rgba(233,245,241,.18);}
section[data-testid="stSidebar"] input,
section[data-testid="stSidebar"] [data-baseweb="select"]>div{
  background:rgba(255,255,255,.08)!important;color:#E9F5F1!important;
  border-color:rgba(20,184,166,.4)!important;}
section[data-testid="stSidebar"] button{
  background:rgba(20,184,166,.16);border:1px solid rgba(20,184,166,.5);
  color:#E9F5F1;}
section[data-testid="stSidebar"] button:hover{background:rgba(20,184,166,.32);}
.cb-top{position:sticky;top:0;z-index:60;display:flex;align-items:center;
  gap:16px;padding:14px 22px;border-radius:0 0 18px 18px;color:#F3FBF8;
  background:linear-gradient(115deg,#0B4F4A,#0E7C74 38%,#155E8E 72%,#0B4F4A);
  background-size:220% 220%;animation:mesh 14s ease infinite;
  box-shadow:0 10px 30px rgba(11,59,58,.28);margin-bottom:18px;
  border:1px solid rgba(20,184,166,.4);border-top:none;}
.cb-top::before{content:"";position:absolute;inset:0;border-radius:inherit;
  background:radial-gradient(400px 120px at 90% 0%,rgba(245,158,11,.22),transparent 70%),
  radial-gradient(300px 140px at 10% 100%,rgba(94,234,212,.18),transparent 70%);
  pointer-events:none;}
@keyframes mesh{0%,100%{background-position:0% 50%}50%{background-position:100% 50%}}
.cb-brand{font-family:Georgia,'Times New Roman',serif;font-size:1.55rem;
  font-weight:700;letter-spacing:.01em;position:relative;}
.cb-tag{font-size:.78rem;opacity:.85;position:relative;}
.cb-chips{margin-left:auto;display:flex;gap:8px;flex-wrap:wrap;position:relative;}
.tchip{font-size:.72rem;font-weight:700;padding:4px 12px;border-radius:20px;
  background:rgba(255,255,255,.14);border:1px solid rgba(255,255,255,.3);}
.tchip.hot{background:rgba(245,158,11,.25);border-color:rgba(245,158,11,.6);}
.cb-card{background:var(--surface);border:1px solid var(--border);
  border-radius:14px;padding:16px 18px;margin-bottom:14px;
  box-shadow:0 1px 0 #fff inset,0 8px 24px rgba(11,59,58,.06);}
.cb-h{font-family:Georgia,serif;font-size:1.22rem;color:var(--teal-deep);
  font-weight:700;margin-bottom:2px;}
.cb-h::after{content:"";display:block;width:64px;height:3px;margin-top:6px;
  border-radius:3px;background:linear-gradient(90deg,var(--teal),var(--blue));}
.cb-sub{color:var(--muted);font-size:.85rem;margin-bottom:10px;}
.chip{display:inline-block;font-size:.72rem;font-weight:700;padding:3px 11px;
  border-radius:20px;margin:2px 3px 2px 0;border:1px solid transparent;}
.c-teal{background:#DDF3EC;color:#0B4F4A;border-color:#9BD8CB;}
.c-blue{background:#DBEAFE;color:#1E3A8A;border-color:#A9C6F5;}
.c-amber{background:#FEF3C7;color:#78350F;border-color:#F2CE84;}
.c-rose{background:#FFE4E6;color:#881337;border-color:#F5B5BE;}
.c-green{background:#DCFCE7;color:#14532D;border-color:#A7E8BC;}
.c-violet{background:#EDE9FE;color:#4C1D95;border-color:#C9BCF4;}
.c-magenta{background:#FAE8FF;color:#701A75;border-color:#EBB6EF;}
.c-gray{background:#EEF1EE;color:#39544F;border-color:#D5DDD6;}
.stButton>button{border-radius:10px;font-weight:600;border:1px solid var(--teal);
  color:var(--teal-deep);background:var(--surface);transition:all .15s ease;}
.stButton>button:hover{transform:translateY(-1px);border-color:var(--teal-bright);
  color:var(--teal);box-shadow:0 6px 16px rgba(14,124,116,.18);}
.stButton>button[kind="primary"]{background:linear-gradient(135deg,var(--teal),#155E8E);
  color:#fff;border:none;}
.stButton>button[kind="primary"]:hover{filter:brightness(1.12);color:#fff;}
.stDownloadButton>button{border-radius:10px;font-weight:600;
  border:1px dashed var(--teal);color:var(--teal-deep);background:#F0FAF6;}
.stTabs [data-baseweb="tab"]{font-weight:600;color:#39544F;}
.stTabs [aria-selected="true"]{color:var(--teal-deep);}
.stTabs [data-baseweb="tab-highlight"]{background:linear-gradient(90deg,var(--teal),var(--blue));}
div[data-testid="stExpander"]{border:1px solid var(--border);border-radius:12px;
  background:var(--surface);}
.stProgress>div>div{background:linear-gradient(90deg,var(--teal),var(--teal-bright));}
.dadd{background:#DCFCE7;color:#14532D;border-radius:4px;padding:0 3px;}
.ddel{background:#FFE4E6;color:#881337;text-decoration:line-through;
  border-radius:4px;padding:0 3px;}
.diffbox{background:var(--surface);border:1px solid var(--border);
  border-radius:12px;padding:14px 16px;line-height:1.8;font-size:.9rem;
  max-height:280px;overflow-y:auto;}
.kpirow{display:flex;gap:12px;flex-wrap:wrap;margin-bottom:14px;}
.kpi{flex:1;min-width:150px;background:var(--surface);border:1px solid var(--border);
  border-left:5px solid var(--teal);border-radius:12px;padding:12px 16px;}
.kpi .v{font-family:Georgia,serif;font-size:1.7rem;font-weight:700;color:var(--teal-deep);}
.kpi .l{font-size:.72rem;font-weight:700;letter-spacing:.08em;text-transform:uppercase;
  color:var(--muted);}
.kpi .s{font-size:.75rem;color:var(--muted);}
.kpi.blue{border-left-color:var(--blue);} .kpi.amber{border-left-color:var(--amber);}
.kpi.green{border-left-color:var(--green);} .kpi.rose{border-left-color:var(--rose);}
.kpi.violet{border-left-color:var(--violet);}
.segtable{max-height:330px;overflow-y:auto;border:1px solid var(--border);
  border-radius:12px;background:var(--surface);}
.segrow{display:grid;grid-template-columns:1fr 1fr;gap:12px;padding:10px 14px;
  border-bottom:1px solid #EFEAE0;font-size:.85rem;line-height:1.55;}
.segrow:last-child{border-bottom:none;}
.segrow .en{color:var(--muted);}
.okb{color:var(--green);font-weight:700;font-size:.7rem;}
.pendb{color:var(--amber);font-weight:700;font-size:.7rem;}
.risktable{width:100%;border-collapse:collapse;font-size:.85rem;}
.risktable td{padding:7px 10px;border-bottom:1px solid #EFEAE0;vertical-align:top;}
mark{background:#FDE68A;color:#78350F;border-radius:4px;padding:0 3px;}
.rawbox{max-height:300px;overflow-y:auto;background:#FBF8F1;border:1px solid var(--border);
  border-radius:10px;padding:14px;font-size:.85rem;line-height:1.7;white-space:pre-wrap;}
.qtext{font-weight:600;font-size:.92rem;line-height:1.45;}
.ent{animation:fadeUp .5s ease both;}
@keyframes fadeUp{from{opacity:0;transform:translateY(10px)}to{opacity:1;transform:none}}
@keyframes pop{from{opacity:0;transform:translateY(8px) scale(.98)}
  to{opacity:1;transform:none}}
@keyframes pulse{0%,100%{opacity:1}50%{opacity:.35}}
@keyframes glow{0%,100%{box-shadow:0 0 0 0 rgba(20,184,166,.5)}
  50%{box-shadow:0 0 0 8px rgba(20,184,166,0)}}
/* ---------------- Simulation stage ---------------- */
.stage{position:relative;border-radius:18px;padding:18px 20px 16px;color:#EAF7F3;
  background:linear-gradient(135deg,#062A28 0%,#0B4F4A 48%,#123B5C 100%);
  border:1px solid rgba(20,184,166,.45);overflow:hidden;
  box-shadow:0 24px 60px rgba(6,42,40,.45);}
.stage::before{content:"";position:absolute;inset:0;pointer-events:none;
  background:radial-gradient(520px 260px at 85% 10%,rgba(94,234,212,.16),transparent 65%),
  radial-gradient(420px 240px at 8% 90%,rgba(245,158,11,.12),transparent 65%),
  repeating-linear-gradient(0deg,rgba(255,255,255,.025) 0 1px,transparent 1px 42px),
  repeating-linear-gradient(90deg,rgba(255,255,255,.025) 0 1px,transparent 1px 42px);}
.stage-top{display:flex;align-items:center;gap:12px;position:relative;
  font-size:.78rem;letter-spacing:.12em;font-weight:700;}
.live{color:#FDA4AF;display:flex;align-items:center;gap:7px;}
.live i{width:9px;height:9px;border-radius:50%;background:#F43F5E;
  animation:pulse 1.2s infinite;display:inline-block;}
.tc{margin-left:auto;font-family:Consolas,monospace;color:#99E5DC;letter-spacing:.05em;}
.scene-row{position:relative;font-family:Georgia,serif;font-size:1.15rem;
  margin:8px 0 12px;color:#F3FBF8;}
.scene-row b{color:#5EEAD4;}
.stage-grid{position:relative;display:grid;grid-template-columns:1.05fr .82fr 1.05fr;
  gap:14px;min-height:400px;}
@media(max-width:980px){.stage-grid{grid-template-columns:1fr;}}
.scol{display:flex;flex-direction:column;gap:12px;}
.pcard{background:rgba(255,255,255,.07);border:1px solid rgba(94,234,212,.3);
  border-radius:14px;padding:12px 14px;}
.pcard.pop,.phone.pop,.clin.pop,.reccard.pop,.qbub.pop,.ck.pop{animation:pop .45s ease both;}
.prow{display:flex;gap:12px;align-items:center;}
.ava{width:46px;height:46px;border-radius:50%;flex:none;display:flex;
  align-items:center;justify-content:center;font-weight:800;font-size:1.05rem;
  background:linear-gradient(135deg,#14B8A6,#2563EB);color:#04211E;
  border:2px solid rgba(255,255,255,.5);}
.pname{font-weight:700;font-size:1rem;}
.psub{font-size:.74rem;color:#A9CFC7;}
.schip{display:inline-block;font-size:.66rem;font-weight:700;padding:2px 9px;
  border-radius:14px;margin:3px 3px 0 0;background:rgba(94,234,212,.16);
  border:1px solid rgba(94,234,212,.4);color:#BFF3EA;}
.schip.amber{background:rgba(245,158,11,.18);border-color:rgba(245,158,11,.5);color:#FBD9A0;}
.schip.green{background:rgba(34,197,94,.18);border-color:rgba(34,197,94,.5);color:#BBF7D0;}
.schip.mag{background:rgba(192,38,211,.2);border-color:rgba(232,121,249,.5);color:#F5D0FE;}
.phone{background:#FFFDF8;color:#12312E;border-radius:16px;padding:12px 14px;
  border:3px solid #0B3B3C;box-shadow:0 10px 26px rgba(0,0,0,.35);
  min-height:180px;transition:all .3s;}
.phone.hc{background:#FFFFFF;color:#000;border-color:#000;}
.ph-head{font-size:.6rem;font-weight:800;letter-spacing:.14em;color:#0E7C74;
  text-transform:uppercase;border-bottom:1px solid #DCE5DF;padding-bottom:5px;
  margin-bottom:7px;}
.phone.hc .ph-head{color:#005F56;border-color:#000;}
.pline{margin:5px 0;line-height:1.5;}
.pline.h{font-weight:800;}
.pline.new{animation:pop .4s ease both;}
.pipe{background:rgba(255,255,255,.05);border:1px solid rgba(94,234,212,.25);
  border-radius:14px;padding:12px;display:flex;flex-direction:column;gap:6px;height:100%;}
.pnode{display:flex;align-items:center;gap:10px;padding:7px 10px;border-radius:10px;
  font-size:.8rem;font-weight:600;border:1px solid transparent;color:#7FA8A0;}
.pnode .ico{width:26px;height:26px;flex:none;border-radius:8px;display:flex;
  align-items:center;justify-content:center;font-size:.85rem;
  background:rgba(255,255,255,.07);border:1px solid rgba(255,255,255,.12);}
.pnode.done{color:#BFF3EA;}
.pnode.done .ico{background:rgba(34,197,94,.22);border-color:rgba(34,197,94,.55);}
.pnode.active{color:#fff;background:rgba(20,184,166,.16);
  border-color:rgba(94,234,212,.55);animation:glow 1.6s infinite;}
.pnode.active .ico{background:linear-gradient(135deg,#14B8A6,#2563EB);color:#04211E;}
.pstate{margin-left:auto;font-size:.62rem;font-weight:800;letter-spacing:.08em;}
.clin{background:rgba(255,255,255,.07);border:1px solid rgba(94,234,212,.3);
  border-radius:14px;padding:12px 14px;position:relative;}
.clin.muted{opacity:.55;}
.ck{font-size:.78rem;margin:5px 0;color:#A9CFC7;}
.ck.done{color:#BBF7D0;font-weight:600;}
.sig{font-family:Georgia,serif;font-style:italic;font-size:1rem;color:#FBD9A0;
  margin-top:8px;border-top:1px dashed rgba(251,217,160,.4);padding-top:6px;}
.stamp{position:absolute;top:10px;right:12px;transform:rotate(-8deg);
  border:3px solid #4ADE80;color:#4ADE80;font-weight:900;font-size:.8rem;
  letter-spacing:.18em;padding:4px 12px;border-radius:8px;
  background:rgba(34,197,94,.12);animation:pop .4s ease both;}
.reccard{background:rgba(255,255,255,.06);border:1px dashed rgba(94,234,212,.35);
  border-radius:14px;padding:12px 14px;font-size:.76rem;}
.reccard.sealed{border-style:solid;border-color:rgba(74,222,128,.55);}
.hashline{font-family:Consolas,monospace;font-size:.68rem;color:#99E5DC;
  word-break:break-all;margin:4px 0;}
.qbub{background:rgba(37,99,235,.16);border:1px solid rgba(147,197,253,.4);
  border-radius:12px 12px 12px 3px;padding:8px 12px;font-size:.76rem;
  margin:6px 0;color:#DBEAFE;}
.qbub.patient{background:rgba(192,38,211,.16);border-color:rgba(232,121,249,.45);
  color:#F5D0FE;border-radius:12px 12px 3px 12px;}
.successbar{position:relative;margin-top:12px;background:linear-gradient(90deg,
  rgba(34,197,94,.22),rgba(20,184,166,.22));border:1px solid rgba(74,222,128,.6);
  border-radius:12px;padding:10px 16px;font-weight:700;color:#BBF7D0;
  animation:pop .5s ease both;}
.capbar{position:relative;margin-top:14px;background:rgba(4,24,22,.82);
  border:1px solid rgba(94,234,212,.25);border-radius:10px;padding:10px 16px;
  font-size:.88rem;line-height:1.5;color:#F3FBF8;min-height:44px;}
.track{position:relative;margin-top:10px;height:8px;border-radius:6px;
  background:rgba(255,255,255,.12);}
.track .fill{position:absolute;left:0;top:0;bottom:0;border-radius:6px;
  background:linear-gradient(90deg,#14B8A6,#2563EB,#F59E0B);transition:width .3s;}
.tick{position:absolute;top:-3px;width:3px;height:14px;border-radius:2px;
  background:rgba(255,255,255,.45);}
.evlog{background:#07332F;border:1px solid rgba(20,184,166,.4);border-radius:12px;
  padding:10px 14px;font-family:Consolas,monospace;font-size:.74rem;
  color:#BFF3EA;max-height:170px;overflow-y:auto;}
.evline{margin:3px 0;}
.evtag{display:inline-block;min-width:86px;font-weight:800;color:#F59E0B;}
.foot{color:var(--muted);font-size:.75rem;text-align:center;margin-top:26px;
  border-top:1px solid var(--border);padding-top:14px;}
</style>
"""

# ----------------------------------------------------------------------------
# Simulation stage rendering (pure function of frame index — scrub-safe)
# ----------------------------------------------------------------------------
PIPE_LABELS = [("📥", "Receive consent"), ("🔎", "Extract sections"),
               ("✏️", "Plain language"), ("🌍", "Translate"),
               ("🔠", "Accessibility"), ("❓", "Questions"),
               ("🩺", "Clinician review"), ("🔏", "Document & seal")]

SIM_SWAPS = [("cholecystectomy", "gallbladder removal"),
             ("laparoscopic", "small cuts + tiny camera"),
             ("nil per os (NPO)", "nothing to eat or drink"),
             ("hemorrhage", "heavy bleeding"),
             ("analgesia", "pain relief"), ("ambulate", "walk")]

SIM_QS = [(Q1, "Alternatives • High", False), (Q2, "Risks • High", False),
          (Q4, "Recovery • Medium", False), (Q6, "Preparation • Medium", False),
          (Q_BP, "Patient asked • High", True)]


def stage_html(cb: dict, f: int) -> str:
    sim = cb["sim"]
    scene = max(i for i, s in enumerate(SCENE_STARTS) if f >= s)
    tc_s = int(f * 0.8)
    tc = f"{tc_s // 60:02d}:{tc_s % 60:02d} / 00:37"
    parts: list[str] = ['<div class="stage">']
    parts.append(f'<div class="stage-top"><span class="live"><i></i>LIVE SIMULATION</span>'
                 f'<span>CONSENTBRIDGE • OFFLINE</span><span class="tc">{tc}</span></div>')
    parts.append(f'<div class="scene-row">SCENE {scene + 1}/8 — <b>{SCENE_NAMES[scene]}</b></div>')
    parts.append('<div class="stage-grid">')

    # ---- Left column: patient + phone handout ----
    parts.append('<div class="scol">')
    pcard_pop = " pop" if f == 1 else ""
    docchip = ('<span class="schip green">Consent v3.2 received ✓</span>'
               if f >= 3 else '<span class="schip amber">Awaiting consent document…</span>')
    parts.append(f'<div class="pcard{pcard_pop}"><div class="prow">'
                 f'<div class="ava">MA</div><div><div class="pname">María Alvarez</div>'
                 f'<div class="psub">58 • Pre-admission clinic • P-004 (fictional)</div></div></div>'
                 f'<div><span class="schip">Español</span><span class="schip">Low vision</span>'
                 f'{docchip}</div></div>')
    en_lines = [(True, "Your procedure, in plain language"),
                (False, "Gallbladder removal — small cuts, tiny camera."),
                (False, "Why: gallstones keep causing painful attacks."),
                (False, "You will be asleep. 3–4 small cuts. Camera-guided."),
                (False, "Risks: bleeding, infection, clots — your team prevents them.")]
    es_lines = [(True, "Su procedimiento, en lenguaje sencillo"),
                (False, "Extirpación de la vesícula biliar."),
                (False, "Los cálculos siguen causando ataques dolorosos."),
                (False, "Estará dormida. 3–4 cortes pequeños. Cámara diminuta."),
                (False, "Riesgos: sangrado, infección, coágulos."),
                (False, "Participar es su decisión. Puede decir que no."),
                (False, "Puede cambiar de opinión, incluso después de firmar.")]
    if f >= 18:
        n = min(len(es_lines), 5 + (f - 17))
        lines = es_lines[:n]
    else:
        n = min(len(en_lines), max(0, f - 12))
        lines = en_lines[:n]
    font = 11 if f < 25 else (13 if f < 26 else 15)
    hc = " hc" if f >= 27 else ""
    spacing = "letter-spacing:.04em;" if f >= 28 else ""
    lh = 1.5 if f < 26 else 1.9
    phone_pop = " pop" if f == 13 else ""
    ph = [f'<div class="phone{hc}{phone_pop}" style="font-size:{font}px;{spacing}">'
          f'<div class="ph-head">ConsentBridge • {"ES" if f >= 18 else "EN"} handout</div>']
    if not lines:
        ph.append('<div class="pline" style="opacity:.5">Handout will appear here…</div>')
    for i, (is_h, txt) in enumerate(lines):
        cls = "pline h" if is_h else "pline"
        if i == len(lines) - 1:
            cls += " new"
        ph.append(f'<div class="{cls}" style="line-height:{lh}">{esc(txt)}</div>')
    ph.append("</div>")
    parts.append("".join(ph))
    if 11 <= f <= 17:
        shown = min(6, f - 10)
        sw = ['<div class="pcard"><div class="psub" style="margin-bottom:6px">JARGON → PLAIN</div>']
        for a, b in SIM_SWAPS[:shown]:
            sw.append(f'<div class="pline" style="font-size:.74rem;color:#BFF3EA">'
                      f'<s style="color:#FDA4AF">{esc(a)}</s> → <b>{esc(b)}</b></div>')
        cur = sim["before"] - (sim["before"] - sim["after"]) * min(1.0, (f - 10) / 7)
        sw.append(f'<div class="hashline" style="margin-top:8px">READING GRADE '
                  f'{sim["before"]} → {cur:.1f}</div></div>')
        parts.append("".join(sw))
    parts.append("</div>")

    # ---- Center column: pipeline ----
    parts.append('<div class="scol"><div class="pipe">')
    for i, (ico, label) in enumerate(PIPE_LABELS):
        if f >= SCENE_ENDS[i]:
            cls, state = "pnode done", "DONE ✓"
        elif f >= SCENE_STARTS[i]:
            cls, state = "pnode active", "RUNNING"
        else:
            cls, state = "pnode", "QUEUED"
        parts.append(f'<div class="{cls}"><span class="ico">{ico}</span>{label}'
                     f'<span class="pstate">{state}</span></div>')
    parts.append("</div></div>")

    # ---- Right column: questions / clinician / record ----
    parts.append('<div class="scol">')
    if 29 <= f < 35:
        shown = min(5, f - 28)
        parts.append('<div class="pcard"><div class="psub" style="margin-bottom:4px">QUESTION SHEET</div>')
        for i, (q, meta, patient) in enumerate(SIM_QS[:shown]):
            tx = TM["es"].get(q, q)
            cls = "qbub patient" if patient else "qbub"
            if i == shown - 1:
                cls += " pop"
            parts.append(f'<div class="{cls}">{esc(tx)}'
                         f'<div style="font-size:.62rem;opacity:.8;margin-top:3px">{esc(meta)}</div></div>')
        parts.append("</div>")
    clin_active = f >= 35
    clin_pop = " pop" if f == 35 else ""
    parts.append(f'<div class="clin{"" if clin_active else " muted"}{clin_pop}">')
    parts.append('<div class="prow"><div class="ava" style="background:linear-gradient(135deg,#F59E0B,#E11D48)">EC</div>'
                 '<div><div class="pname" style="font-size:.9rem">Dr. Evelyn Chen</div>'
                 '<div class="psub">General surgery • reviewing clinician</div></div></div>')
    checks = ["Clinical accuracy vs approved source", "Completeness — nothing dropped",
              f"Reading grade {sim['after']} ≤ target 6", "Spanish segments verified"]
    for i, c in enumerate(checks):
        done = f >= 36 + i
        pop = " pop" if f == 36 + i else ""
        parts.append(f'<div class="ck{" done" if done else ""}{pop}">'
                     f'{"✓" if done else "○"} {esc(c)}</div>')
    if f >= 39:
        parts.append('<div class="sig">— Dr. Evelyn Chen, signed</div>')
    if f >= 40:
        parts.append('<div class="stamp">APPROVED</div>')
    parts.append("</div>")
    if f >= 41:
        sealed = f >= 44
        pop = " pop" if f == 41 else ""
        parts.append(f'<div class="reccard{ " sealed" if sealed else ""}{pop}">')
        parts.append('<div class="psub" style="color:#99E5DC">COMMUNICATION RECORD</div>')
        parts.append('<div style="font-weight:700;margin:4px 0">REC-P-004-1 • María Alvarez</div>')
        if f >= 42:
            rec = next((r for r in cb["records"] if r["id"] == "REC-P-004-1"), None)
            ch = rec["hash"] if rec else h12("REC-P-004-1")
            parts.append(f'<div class="hashline">content ✓ chained • sha256:{ch}</div>')
        if f >= 43:
            parts.append('<div class="ck done">✓ Teach-back: María explained risks in her own words</div>')
        if sealed:
            parts.append('<div class="ck done">✓ Handout + question sheet acknowledged</div>')
        if f >= 45:
            parts.append('<div class="hashline">audit chain verified • 0 anomalies</div>')
        parts.append("</div>")
    else:
        parts.append('<div class="reccard"><div class="psub">Communication record '
                     'will be sealed here after approval…</div></div>')
    parts.append("</div></div>")

    if f >= SIM_LAST:
        parts.append('<div class="successbar">✓ CONSENT DOCUMENTED — informed patient, '
                     'prepared questions, signed review, tamper-evident record.</div>')
    if sim["captions"]:
        parts.append(f'<div class="capbar">💬 {esc(sim["caps"][f])}</div>')
    pct = f / SIM_LAST * 100
    ticks = "".join(f'<span class="tick" style="left:{s / SIM_LAST * 100:.1f}%" '
                    f'title="{esc(SCENE_NAMES[i])}"></span>'
                    for i, s in enumerate(SCENE_STARTS))
    parts.append(f'<div class="track"><div class="fill" style="width:{pct:.1f}%"></div>{ticks}</div>')
    parts.append("</div>")
    return "".join(parts)


def log_html(f: int) -> str:
    lines = [e for e in SIM_EVENTS if e[0] <= f][-7:]
    rows = "".join(f'<div class="evline"><span class="evtag">[{tag}]</span>'
                   f'{esc(txt)}</div>' for _, tag, txt in lines)
    return f'<div class="evlog">{rows}</div>'


# ----------------------------------------------------------------------------
# Shared UI helpers
# ----------------------------------------------------------------------------
def chip(txt: str, kind: str = "teal") -> str:
    return f'<span class="chip c-{kind}">{esc(txt)}</span>'


def sec(title: str, sub: str = "") -> None:
    s = f'<div class="cb-sub">{esc(sub)}</div>' if sub else ""
    st.markdown(f'<div class="cb-h">{esc(title)}</div>{s}', unsafe_allow_html=True)


def kpi(label: str, value: str, sub: str, tone: str = "") -> str:
    return (f'<div class="kpi {tone}"><div class="l">{esc(label)}</div>'
            f'<div class="v">{esc(value)}</div><div class="s">{esc(sub)}</div></div>')


def gauge(value: float, title: str, color: str) -> go.Figure:
    fig = go.Figure(go.Indicator(
        mode="gauge+number", value=value,
        number={"font": {"size": 30, "color": INK}},
        title={"text": title, "font": {"size": 13, "color": MUTED}},
        gauge={"axis": {"range": [0, 16], "tickcolor": MUTED,
                        "tickfont": {"size": 10}},
               "bar": {"color": color}, "bgcolor": "rgba(0,0,0,0)",
               "borderwidth": 0,
               "steps": [{"range": [0, 6], "color": "#DDF3EC"},
                         {"range": [6, 10], "color": "#FBEED3"},
                         {"range": [10, 16], "color": "#FBE0E6"}]}))
    fig.update_layout(height=185, margin=dict(l=22, r=22, t=42, b=8),
                      paper_bgcolor="rgba(0,0,0,0)",
                      font={"family": "Segoe UI, Arial"})
    return fig


SEV_KIND = {"mild": "green", "moderate": "amber", "serious": "rose"}
LIK_KIND = {"common": "amber", "uncommon": "blue", "rare": "teal"}


def risk_table_html(risks: list[dict]) -> str:
    rows = "".join(
        f'<tr><td>{chip(r["lik"], LIK_KIND.get(r["lik"], "gray"))}</td>'
        f'<td>{chip(r["sev"], SEV_KIND.get(r["sev"], "gray"))}</td>'
        f'<td>{esc(r["text"])}</td></tr>' for r in risks)
    return f'<table class="risktable">{rows}</table>'


def apply_pending() -> None:
    """Apply programmatic navigation before widgets are instantiated."""
    ss = st.session_state
    if "_next_nav" in ss:
        ss.nav = ss.pop("_next_nav")
    if "_next_patient" in ss:
        ss.sel_patient = ss.pop("_next_patient")


def goto(page: str, pid: str | None = None) -> None:
    st.session_state._next_nav = page
    if pid:
        st.session_state._next_patient = pid
    st.rerun()


def patient_selector(key: str = "sel_patient") -> str:
    cb = st.session_state.cb
    pids = list(cb["patients"].keys())
    if st.session_state.get(key) not in pids:
        st.session_state[key] = pids[0]
    return st.selectbox("Patient", pids, key=key,
                        format_func=lambda p: f'{cb["patients"][p]["name"]} • {p} • {cb["patients"][p]["lang"]}')


def undo_sidebar(cb: dict) -> None:
    tr = cb.get("trash")
    if not tr:
        return
    if st.sidebar.button(f'↩ Undo: {tr["label"]}', use_container_width=True):
        kind = tr["kind"]
        if kind == "records":
            for idx, rec in sorted(tr["items"], key=lambda x: x[0]):
                cb["records"].insert(min(idx, len(cb["records"])), rec)
            seal_records(cb)
        elif kind == "questions":
            pid = tr["pid"]
            for idx, q in sorted(tr["items"], key=lambda x: x[0]):
                cb["questions"][pid].insert(min(idx, len(cb["questions"][pid])), q)
        elif kind == "patient":
            pid = tr["pid"]
            cb["patients"][pid] = tr["patient"]
            cb["versions"][pid] = tr["versions"]
            cb["questions"][pid] = tr["questions"]
            for idx, rec in sorted(tr["records"], key=lambda x: x[0]):
                cb["records"].insert(min(idx, len(cb["records"])), rec)
            seal_records(cb)
        elif kind == "audit":
            cb["audit"] = tr["items"]
            rechain_audit(cb)
        elif kind == "view":
            cb["views"].insert(tr["idx"], tr["item"])
        audit(cb, "Workspace user", f"{kind}.restore", tr.get("target", "workspace"),
              "Undo applied")
        cb["trash"] = None
        st.toast("Restored.", icon="↩")
        st.rerun()


# ----------------------------------------------------------------------------
# Page: Live Simulation
# ----------------------------------------------------------------------------
def page_simulation() -> None:
    cb = st.session_state.cb
    sim = cb["sim"]
    sec("Live Simulation — from approved consent to documented conversation",
        "A fictional patient, María Alvarez, receives her consent handout. "
        "The simulation auto-plays and writes real records into the workspace. "
        "Controls stay live during playback — interact anytime.")

    c1, c2, c3, c4, c5, c6 = st.columns([1.1, 1, .7, .7, 1, 1.4])
    play_label = "⏸ Pause" if sim["playing"] else "▶ Play"
    if c1.button(play_label, type="primary", use_container_width=True):
        sim["playing"] = not sim["playing"]
        if sim["playing"] and sim["frame"] >= SIM_LAST:
            sim["frame"] = 0
    if c2.button("⟲ Restart", use_container_width=True):
        sim["frame"] = 0
        sim["playing"] = True
    if c3.button("◀ Step", use_container_width=True):
        sim["frame"] = max(0, sim["frame"] - 1)
        sim["playing"] = False
    if c4.button("Step ▶", use_container_width=True):
        sim["frame"] = min(SIM_LAST, sim["frame"] + 1)
        sim["playing"] = False
    if c5.button("⏭ Skip to end", use_container_width=True):
        sim["frame"] = SIM_LAST
        sim["playing"] = False
        sim_milestones(cb, SIM_LAST)
    speed = c6.slider("Speed ×", 0.5, 3.0, step=0.25, key="sim_speed")
    sim["speed"] = speed

    c7, c8 = st.columns([2.2, 1])
    cur_scene = max(i for i, s in enumerate(SCENE_STARTS) if sim["frame"] >= s)
    sel_scene = c7.selectbox("Jump to scene", SCENE_NAMES, index=cur_scene,
                             format_func=lambda n: f"Scene {SCENE_NAMES.index(n) + 1} — {n}")
    if SCENE_NAMES.index(sel_scene) != cur_scene:
        sim["frame"] = SCENE_STARTS[SCENE_NAMES.index(sel_scene)]
    caps = c8.toggle("Subtitles / captions", key="sim_caps")
    sim["captions"] = caps

    ph_stage = st.empty()
    ph_log = st.empty()

    def render(f: int) -> None:
        ph_stage.markdown(stage_html(cb, f), unsafe_allow_html=True)
        ph_log.markdown(log_html(f), unsafe_allow_html=True)

    played = False
    if sim["playing"]:
        while sim["frame"] <= SIM_LAST:
            render(sim["frame"])
            sim_milestones(cb, sim["frame"])
            if sim["frame"] >= SIM_LAST:
                sim["playing"] = False
                played = True
                break
            time.sleep(0.8 / sim["speed"])
            sim["frame"] += 1
        if played:
            st.rerun()
    else:
        render(sim["frame"])
        sim_milestones(cb, sim["frame"])

    st.markdown("")
    b1, b2, b3, b4 = st.columns(4)
    if b1.button("🧾 Open María in Document Studio", use_container_width=True):
        goto("🧾 Document Studio", "P-004")
    if b2.button("🌍 Languages & Accessibility", use_container_width=True):
        goto("🌍 Language & Access", "P-004")
    if b3.button("🔏 View sealed record", use_container_width=True):
        goto("🔏 Records & Audit")
    script = "\n".join(f"[{i * 0.8:05.1f}s] {c}" for i, c in enumerate(sim["caps"]))
    b4.download_button("⬇ Simulation script (.txt)", script,
                       file_name="consentbridge_simulation_script.txt",
                       mime="text/plain", use_container_width=True)
    st.markdown(
        '<div class="cb-card" style="font-size:.85rem;color:#39544F">'
        '<b>What you are watching:</b> extraction → plain-language rewrite → verified '
        'Spanish translation → large-print high-contrast conversion → question sheet → '
        'signed clinician review → tamper-evident communication record. Every step you see '
        'is executed by the same engine that powers the studio pages — the record, version, '
        'questions and audit entries created here are live in the workspace.</div>',
        unsafe_allow_html=True)


# ----------------------------------------------------------------------------
# Page: Document Studio
# ----------------------------------------------------------------------------
def page_studio() -> None:
    cb = st.session_state.cb
    sec("Document Studio — extraction & plain-language rewriting",
        "Approved source on the left, live plain-language preview on the right. "
        "Every control applies immediately; save to create a tracked version.")
    pid = patient_selector()
    pat = cb["patients"][pid]

    with st.expander("➕ Register a new patient (fictional)"):
        with st.form("new_patient", clear_on_submit=True):
            n1, n2, n3 = st.columns(3)
            name = n1.text_input("Full name")
            age = n2.number_input("Age", 1, 110, 55)
            lang = n3.selectbox("Preferred language", list(LANGS.keys()))
            d1, d2 = st.columns(2)
            doc_id = d1.selectbox("Consent document", list(cb["docs"].keys()),
                                  format_func=lambda d: cb["docs"][d]["title"])
            needs = d2.multiselect("Accessibility needs",
                                   ["Low vision", "Large print", "Easy-read",
                                    "Hearing aid", "RTL layout"])
            clin = st.selectbox("Responsible clinician",
                                ["Dr. Evelyn Chen", "Dr. Marcus Webb",
                                 "Dr. Priya Nair", "Dr. Amara Osei"])
            if st.form_submit_button("Create patient", type="primary"):
                if not name.strip():
                    st.error("Please enter a name.")
                else:
                    nums = [int(p.split("-")[1]) for p in cb["patients"]]
                    npid = f"P-{max(nums) + 1:03d}"
                    cb["patients"][npid] = {
                        "id": npid, "name": name.strip(), "age": int(age),
                        "lang": lang, "needs": needs, "doc_id": doc_id,
                        "clinician": clin, "profile": dict(DEFAULT_PROFILE)}
                    cb["versions"][npid] = []
                    cb["questions"][npid] = []
                    audit(cb, "Workspace user", "patient.create", npid,
                          f"{lang} • {doc_id}")
                    st.session_state._next_patient = npid
                    st.toast(f"Patient {npid} created.", icon="✅")
                    st.rerun()

    with st.expander("📄 Load a custom approved consent document (paste & parse)"):
        raw = st.text_area("Consent text (use '# Title', '## Section', and "
                           "'- [likelihood|severity] risk' lines)",
                           height=180, key="custom_raw",
                           placeholder="# Procedure title\n## Purpose\n...\n## Risks\n- [rare|serious] ...")
        if st.button("Parse & add to library", key="parse_custom"):
            if len(raw.strip()) < 80:
                st.error("Paste a longer document so extraction can work.")
            else:
                title, sections, risks = parse_consent(raw)
                rw_sections = {}
                for k, v in sections.items():
                    rw_sections[k], _ = rewrite_raw(v)
                plain = {
                    "name": title,
                    "why": rw_sections.get("Purpose", "Your care team recommends this procedure."),
                    "what": rw_sections.get("Procedure", "The team will explain each step."),
                    "prep": "Follow the preparation instructions your team gives you.",
                    "ben": rw_sections.get("Benefits", "The expected benefit is improved health."),
                    "alt": rw_sections.get("Alternatives", "Ask your clinician about other options."),
                    "rec": rw_sections.get("Recovery", "Ask your clinician what recovery will feel like."),
                    "risks": [rewrite_raw(r["text"])[0] for r in risks] or
                             ["Ask your clinician about the main risks."],
                }
                did = f"DOC-CUSTOM-{len(cb['docs']) + 1}"
                cb["docs"][did] = {
                    "id": did, "title": title, "version": "1.0",
                    "ref": f"LOCAL-{now().strftime('%H%M%S')}", "raw": raw,
                    "sections": sections, "risks": risks, "plain": plain,
                    "anesthesia": "See source document", "site": "See source document",
                    "approved_on": iso(now()),
                    "metrics_before": readability(" ".join(sections.values())),
                    "hash": h12(raw)}
                audit(cb, "Workspace user", "doc.ingest", did,
                          f"{len(sections)} sections • {len(risks)} risks")
                st.toast(f"{did} parsed: {len(sections)} sections, {len(risks)} risks. "
                         "Select it in the document menu.", icon="📄")
                st.rerun()

    doc_ids = list(cb["docs"].keys())
    dsel = st.selectbox("Approved consent document", doc_ids,
                        index=doc_ids.index(pat["doc_id"]),
                        key=f"docsel_{pid}",
                        format_func=lambda d: f'{cb["docs"][d]["title"]} • v{cb["docs"][d]["version"]}')
    if dsel != pat["doc_id"]:
        pat["doc_id"] = dsel
        audit(cb, "Workspace user", "patient.doc", pid, f"assigned {dsel}")
    doc = cb["docs"][dsel]

    left, right = st.columns([1, 1.15])
    with left:
        present = [s for s in EXPECTED_SECTIONS if s in doc["sections"]]
        comp = len(present) / len(EXPECTED_SECTIONS)
        st.markdown(
            f'<div class="cb-card"><div class="cb-h">Extraction</div>'
            f'<div class="cb-sub">{esc(doc["title"])} • v{esc(doc["version"])} • '
            f'{esc(doc["ref"])} • approved {esc(doc["approved_on"])}</div>'
            + "".join(chip(s, "teal" if s in present else "rose") for s in EXPECTED_SECTIONS)
            + f'<div style="margin-top:8px">{chip(doc["anesthesia"], "blue")}'
            f'{chip(doc["site"], "violet")}{chip("source sha256:" + doc["hash"], "gray")}</div></div>',
            unsafe_allow_html=True)
        st.progress(comp, text=f"Section completeness {comp * 100:.0f}%")
        st.markdown('<div class="cb-card"><div class="cb-h">Parsed risks</div>'
                    + risk_table_html(doc["risks"]) + "</div>", unsafe_allow_html=True)
        with st.expander("View approved source (jargon highlighted)"):
            marked = esc(doc["raw"])
            for term in sorted(JARGON, key=len, reverse=True):
                marked = re.sub(r"\b(" + re.escape(term) + r")\b",
                                r"<mark>\1</mark>", marked, flags=re.I)
            st.markdown(f'<div class="rawbox">{marked}</div>', unsafe_allow_html=True)
        n1, n2 = st.columns([2, 1])
        new_name = n1.text_input("Patient name (edit)", value=pat["name"],
                                 key=f"pname_{pid}")
        if new_name.strip() and new_name != pat["name"]:
            audit(cb, "Workspace user", "patient.edit", pid, "name updated")
            pat["name"] = new_name.strip()
        del_ok = n2.checkbox("Confirm delete", key=f"delok_{pid}")
        if n2.button("🗑 Delete patient", key=f"del_{pid}", disabled=not del_ok):
            idx_recs = [(i, r) for i, r in enumerate(cb["records"]) if r["pid"] == pid]
            cb["trash"] = {"kind": "patient", "pid": pid, "label": f"patient {pid}",
                           "target": pid, "patient": cb["patients"].pop(pid),
                           "versions": cb["versions"].pop(pid, []),
                           "questions": cb["questions"].pop(pid, []),
                           "records": idx_recs}
            cb["records"] = [r for r in cb["records"] if r["pid"] != pid]
            seal_records(cb)
            audit(cb, "Workspace user", "patient.delete", pid, "cascade stored for undo")
            st.session_state.pop("sel_patient", None)
            st.toast("Patient deleted — Undo available in the sidebar.", icon="🗑")
            st.rerun()

    with right:
        st.markdown('<div class="cb-card"><div class="cb-h">Rewrite controls — live</div>',
                    unsafe_allow_html=True)
        t1, t2 = st.columns(2)
        tone = t1.selectbox("Tone", ["Warm", "Neutral & factual", "Brief"],
                            key=f"tone_{pid}")
        target = t2.slider("Target reading grade", 3, 10, 6, key=f"grade_{pid}")
        g1, g2, g3 = st.columns(3)
        inc_risks = g1.toggle("Include risks", value=True, key=f"inc_r_{pid}")
        inc_alt = g2.toggle("Include alternatives", value=True, key=f"inc_a_{pid}")
        gloss = g3.toggle("Show glossary hits", value=True, key=f"gloss_{pid}")
        easy = st.toggle("Easy syntax (short sentence bullets)",
                         value=pat["profile"]["easy"], key=f"easy_{pid}")
        easy_eff = easy or target <= 5
        st.markdown("</div>", unsafe_allow_html=True)

        include = {"risks": inc_risks, "alternatives": inc_alt}
        blocks = build_blocks(doc, tone, target, include)
        metrics = readability(blocks_text(blocks))
        before = doc["metrics_before"]

        ga, gb = st.columns(2)
        ga.plotly_chart(gauge(before["grade"], "Source grade (FK)", AMBER),
                        use_container_width=True, config={"displayModeBar": False})
        gb.plotly_chart(gauge(metrics["grade"], "Plain-language grade (FK)", TEAL),
                        use_container_width=True, config={"displayModeBar": False})
        delta = round(before["grade"] - metrics["grade"], 1)
        status_kind = "green" if metrics["grade"] <= target else "amber"
        st.markdown(
            chip(f"−{delta} grade levels", "green")
            + chip(f'{metrics["words"]} words', "blue")
            + chip(f'avg sentence {metrics["avg"]} words', "violet")
            + chip(f'RE ease {metrics["fre"]}', "teal")
            + chip("at or below target ✓" if metrics["grade"] <= target
                   else "above target — simplify further", status_kind),
            unsafe_allow_html=True)

        prev_html: list[str] = ['<div class="cb-card">']
        ul = False
        for kind, text in blocks:
            if kind == "li":
                if not ul:
                    prev_html.append("<ul>")
                    ul = True
                prev_html.append(f"<li>{esc(text)}</li>")
                continue
            if ul:
                prev_html.append("</ul>")
                ul = False
            if kind == "h":
                prev_html.append(f'<div class="cb-h" style="font-size:1.02rem;margin-top:12px">{esc(text)}</div>')
            elif easy_eff:
                items = "".join(f"<li>{esc(s)}</li>" for s in split_sentences(text))
                prev_html.append(f"<ul>{items}</ul>")
            else:
                prev_html.append(f"<p style='line-height:1.7'>{esc(text)}</p>")
        if ul:
            prev_html.append("</ul>")
        prev_html.append("</div>")
        st.markdown("".join(prev_html), unsafe_allow_html=True)

        if gloss:
            hits = jargon_hits(doc["raw"])
            if hits:
                with st.expander(f"Glossary replacements detected in source ({len(hits)} terms)"):
                    st.dataframe(pd.DataFrame(hits), hide_index=True,
                                 use_container_width=True, height=220)

        versions = cb["versions"].get(pid, [])
        latest = versions[-1] if versions else None
        s1, s2, s3 = st.columns(3)
        if s1.button("💾 Save as new version", type="primary", key=f"save_{pid}",
                     use_container_width=True):
            v = make_version(cb, pid, tone, target, pat["lang"], include, easy_eff)
            st.toast(f'{v["id"]} saved • grade {v["metrics"]["grade"]} • hash {v["hash"]}',
                     icon="💾")
            st.rerun()
        can_submit = latest is not None and latest["status"] in ("draft", "changes_requested")
        if s2.button("📨 Submit for review", key=f"submit_{pid}",
                     disabled=not can_submit, use_container_width=True):
            latest["status"] = "in_review"
            audit(cb, "Workspace user", "version.submit", latest["id"],
                  f"to {pat['clinician']}")
            st.toast(f'{latest["id"]} submitted to {pat["clinician"]}.', icon="📨")
            st.rerun()
        if s3.button("⟲ Reset controls", key=f"reset_{pid}", use_container_width=True):
            for k in (f"tone_{pid}", f"grade_{pid}", f"inc_r_{pid}",
                      f"inc_a_{pid}", f"gloss_{pid}", f"easy_{pid}"):
                st.session_state.pop(k, None)
            st.rerun()
        if latest:
            kind = {"approved": "green", "in_review": "blue",
                    "draft": "gray", "changes_requested": "amber"}[latest["status"]]
            st.markdown(chip(f'Latest: {latest["id"]}', "teal")
                        + chip(latest["status"].replace("_", " "), kind)
                        + chip(f'hash {latest["hash"]}', "gray"),
                        unsafe_allow_html=True)


# ----------------------------------------------------------------------------
# Page: Language & Accessibility
# ----------------------------------------------------------------------------
def page_language() -> None:
    cb = st.session_state.cb
    sec("Languages & Accessibility — verified translation, readable design",
        "Translation memory is clinician-verified; missing segments are flagged for "
        "certified human translation, never silently machine-filled. Accessibility "
        "controls reshape the handout live.")
    pid = patient_selector()
    pat = cb["patients"][pid]
    doc = cb["docs"][pat["doc_id"]]

    lang_names = list(LANGS.keys())
    lang = st.selectbox("Handout language", lang_names,
                        index=lang_names.index(pat["lang"]), key=f"lp_lang_{pid}")
    if lang != pat["lang"]:
        pat["lang"] = lang
        audit(cb, "Workspace user", "patient.lang", pid, lang)
    code = LANGS[lang]
    if code in RTL:
        st.markdown(chip("Right-to-left layout enabled", "violet"), unsafe_allow_html=True)

    blocks = build_blocks(doc, "Warm", 6, {"risks": True, "alternatives": True})
    tx = translate_blocks(blocks, lang)
    cov = coverage(tx)
    ok_n = sum(1 for b in tx if b["ok"])
    st.progress(cov, text=f"Verified translation coverage: {ok_n}/{len(tx)} segments ({cov * 100:.0f}%)")
    if cov < 1.0:
        st.markdown(chip(f"{len(tx) - ok_n} segments need certified translation", "amber"),
                    unsafe_allow_html=True)
        if st.button("📮 Send pending segments to certified translation queue",
                     key=f"queue_{pid}"):
            cb["translation_queue"].append(
                {"pid": pid, "lang": lang, "count": len(tx) - ok_n, "ts": iso(now())})
            audit(cb, "Workspace user", "tm.queue", pid,
                  f"{len(tx) - ok_n} segments → {lang} certified queue")
            st.toast("Queued for the hospital language service.", icon="📮")
            st.rerun()

    rows = "".join(
        f'<div class="segrow"><div class="en">{esc(b["en"])}<br>'
        f'<span class="{"okb" if b["ok"] else "pendb"}">'
        f'{"✓ verified" if b["ok"] else "⚠ pending certified translation"}</span></div>'
        f'<div>{esc(b["tx"])}</div></div>' for b in tx)
    st.markdown(f'<div class="segtable">{rows}</div>', unsafe_allow_html=True)

    st.markdown("")
    sec("Accessibility conversion — live controls")
    prof = pat["profile"]
    a1, a2, a3 = st.columns(3)
    font = a1.slider("Font size (px)", 14, 32, int(prof["font"]), key=f"lp_font_{pid}")
    line = a2.slider("Line height", 1.3, 2.4, float(prof["line"]), 0.1, key=f"lp_line_{pid}")
    space = a3.slider("Letter spacing (em)", 0.0, 0.12, float(prof["space"]), 0.01,
                      key=f"lp_space_{pid}")
    b1, b2, b3, b4 = st.columns([1.4, 1, 1, 1])
    contrast = b1.selectbox("Contrast theme", list(THEMES.keys()),
                            index=list(THEMES.keys()).index(prof["contrast"]),
                            key=f"lp_contrast_{pid}")
    dys = b2.toggle("Dyslexia-friendly", value=prof["dys"], key=f"lp_dys_{pid}")
    easy = b3.toggle("Easy-read bullets", value=prof["easy"], key=f"lp_easy_{pid}")
    if b4.button("⟲ Reset profile", key=f"lp_reset_{pid}"):
        pat["profile"] = dict(DEFAULT_PROFILE)
        for k in ("font", "line", "space", "contrast", "dys", "easy"):
            st.session_state.pop(f"lp_{k}_{pid}", None)
        st.rerun()
    new_prof = {"font": font, "line": line, "space": space,
                "contrast": contrast, "dys": dys, "easy": easy}
    if new_prof != prof:
        pat["profile"] = new_prof
    prof = pat["profile"]

    html_doc = handout_html(cb, pid, tx, prof)
    components.html(html_doc, height=560, scrolling=True)

    d1, d2, d3, d4 = st.columns(4)
    fname = f"handout_{pid}_{code}.html"
    d1.download_button("⬇ Accessible handout (.html)", html_doc, file_name=fname,
                       mime="text/html", use_container_width=True)
    d2.download_button("⬇ Plain text (.txt)", handout_txt(cb, pid, tx, prof, None),
                       file_name=f"handout_{pid}_{code}.txt", mime="text/plain",
                       use_container_width=True)
    d3.download_button("⬇ Screen-reader script (.txt)", sr_script(cb, pid, tx),
                       file_name=f"audio_script_{pid}_{code}.txt", mime="text/plain",
                       use_container_width=True)
    bundle = canon({"patient": display_name(cb, pid), "language": lang,
                    "coverage": round(cov, 3), "profile": prof,
                    "segments": tx, "source": {"doc": doc["id"],
                                               "version": doc["version"],
                                               "hash": doc["hash"]}})
    d4.download_button("⬇ JSON bundle", bundle, file_name=f"bundle_{pid}_{code}.json",
                       mime="application/json", use_container_width=True)
    st.markdown(chip("Silent by design — clinical settings favor read-aloud scripts "
                     "over autoplay audio", "gray"), unsafe_allow_html=True)


# ----------------------------------------------------------------------------
# Page: Questions & Clinician Review
# ----------------------------------------------------------------------------
PRIO_LABEL = {3: "High", 2: "Medium", 1: "Low"}
CATS = ["Risks", "Alternatives", "Recovery", "Preparation", "Rights", "Team", "Other"]


def page_questions() -> None:
    cb = st.session_state.cb
    sec("Patient Questions & Clinician Review",
        "Organize what the patient wants to ask; review versions against the approved "
        "source; sign, approve, and seal the communication record.")
    pid = patient_selector()
    pat = cb["patients"][pid]
    left, right = st.columns([1.25, 1])

    with left:
        st.markdown('<div class="cb-h">Question organizer</div>', unsafe_allow_html=True)
        f1, f2, f3 = st.columns(3)
        fcat = f1.multiselect("Category", CATS, key=f"qf_cat_{pid}")
        fstat = f2.selectbox("Status", ["All", "Open", "Answered"], key=f"qf_stat_{pid}")
        fsort = f3.selectbox("Order", ["Custom order", "Priority high→low"],
                             key=f"qf_sort_{pid}")
        qs = cb["questions"].setdefault(pid, [])
        view = [q for q in qs
                if (not fcat or q["cat"] in fcat)
                and (fstat == "All" or (fstat == "Answered") == q["answered"])]
        if fsort == "Priority high→low":
            view = sorted(view, key=lambda q: -q["prio"])
        if not view:
            st.info("No questions match. Generate suggestions or add the patient's own question below.")
        for q in view:
            t, ok = q_text(q, pat["lang"])
            box = st.container(border=True)
            r1 = box.columns([3.2, 1.3, 1.1, .9])
            origin_kind = "magenta" if q["origin"] == "Patient" else "blue"
            r1[0].markdown(
                f'<div class="qtext">{esc(t)}</div>'
                + chip(q["origin"], origin_kind)
                + chip(PRIO_LABEL[q["prio"]], "rose" if q["prio"] == 3 else "amber" if q["prio"] == 2 else "gray")
                + ("" if ok else chip("pending translation", "amber")),
                unsafe_allow_html=True)
            cat = r1[1].selectbox("Category", CATS, index=CATS.index(q["cat"]),
                                  key=f"qc_{q['id']}", label_visibility="collapsed")
            if cat != q["cat"]:
                q["cat"] = cat
            prio = r1[2].selectbox("Priority", ["High", "Medium", "Low"],
                                   index={3: 0, 2: 1, 1: 2}[q["prio"]],
                                   key=f"qp_{q['id']}", label_visibility="collapsed")
            pv = {"High": 3, "Medium": 2, "Low": 1}[prio]
            if pv != q["prio"]:
                q["prio"] = pv
            ans = r1[3].toggle("Answered", value=q["answered"], key=f"qa_{q['id']}")
            if ans != q["answered"]:
                q["answered"] = ans
            if q["answered"]:
                a = box.text_input("Clinician answer", value=q["answer"],
                                   key=f"qans_{q['id']}",
                                   placeholder="What did the clinician explain?")
                if a != q["answer"]:
                    q["answer"] = a
            r2 = box.columns([1, 1, 1, 4])
            idx = qs.index(q)
            if fsort == "Custom order":
                if r2[0].button("↑", key=f"qu_{q['id']}", disabled=idx == 0):
                    qs[idx - 1], qs[idx] = qs[idx], qs[idx - 1]
                    st.rerun()
                if r2[1].button("↓", key=f"qd_{q['id']}", disabled=idx == len(qs) - 1):
                    qs[idx + 1], qs[idx] = qs[idx], qs[idx + 1]
                    st.rerun()
            if r2[2].button("🗑", key=f"qx_{q['id']}"):
                cb["trash"] = {"kind": "questions", "pid": pid,
                               "label": f'question "{t[:32]}…"', "target": q["id"],
                               "items": [(idx, qs.pop(idx))]}
                st.toast("Question deleted — Undo in sidebar.", icon="🗑")
                st.rerun()

        g1, g2 = st.columns(2)
        if g1.button("✨ Generate suggested questions", key=f"qgen_{pid}",
                     use_container_width=True):
            existing = {q["text_en"] for q in qs}
            added = 0
            for txt, cat, prio in [(Q1, "Alternatives", 3), (Q2, "Risks", 3),
                                   (Q3, "Team", 2), (Q4, "Recovery", 2),
                                   (Q5, "Rights", 3), (Q6, "Preparation", 2)]:
                if txt not in existing:
                    qs.append({"id": f"Q-{pid}-{len(qs) + 1}g", "text_en": txt,
                               "cat": cat, "prio": prio, "answered": False,
                               "answer": "", "origin": "Generated"})
                    added += 1
            audit(cb, "ConsentBridge engine", "questions.generate", pid,
                  f"{added} suggestions added")
            st.toast(f"{added} suggested questions added.", icon="✨")
            st.rerun()
        sheet = [f"Question sheet — {display_name(cb, pid)} ({pat['lang']})", ""]
        for i, q in enumerate(qs, 1):
            t, ok = q_text(q, pat["lang"])
            sheet.append(f"{i}. [{PRIO_LABEL[q['prio']]} • {q['cat']}] {t}"
                         + ("" if ok else " [pending translation]"))
            if q["answered"] and q["answer"]:
                sheet.append(f"   Answer: {q['answer']}")
        g2.download_button("⬇ Question sheet (.txt)", "\n".join(sheet),
                           file_name=f"questions_{pid}.txt", mime="text/plain",
                           use_container_width=True)
        with st.form(f"addq_{pid}", clear_on_submit=True):
            n1, n2, n3 = st.columns([3, 1.2, 1])
            txt = n1.text_input("Add the patient's own question")
            cat = n2.selectbox("Category", CATS, key=f"nq_cat_{pid}")
            prio = n3.selectbox("Priority", ["High", "Medium", "Low"], key=f"nq_p_{pid}")
            if st.form_submit_button("➕ Add question", type="primary"):
                if not txt.strip():
                    st.error("Type a question first.")
                else:
                    qs.append({"id": f"Q-{pid}-{len(qs) + 1}p",
                               "text_en": txt.strip(), "cat": cat,
                               "prio": {"High": 3, "Medium": 2, "Low": 1}[prio],
                               "answered": False, "answer": "", "origin": "Patient"})
                    audit(cb, "Workspace user", "question.add", pid, txt.strip()[:60])
                    st.toast("Question added.", icon="❓")
                    st.rerun()

    with right:
        st.markdown('<div class="cb-h">Clinician review & version tracking</div>',
                    unsafe_allow_html=True)
        versions = cb["versions"].get(pid, [])
        if not versions:
            st.info("No versions yet. Create one in the Document Studio, or run the simulation.")
            return
        vids = [v["id"] for v in versions]
        vid = st.selectbox("Version under review", vids, index=len(vids) - 1,
                           key=f"rev_sel_{pid}")
        v = next(x for x in versions if x["id"] == vid)
        kind = {"approved": "green", "in_review": "blue", "draft": "gray",
                "changes_requested": "amber"}[v["status"]]
        st.markdown(chip(v["status"].replace("_", " "), kind)
                    + chip(f'grade {v["metrics"]["grade"]}', "teal")
                    + chip(v["lang"], "violet") + chip(f'hash {v["hash"]}', "gray")
                    + chip(f'by {v["author"]} • {v["created"]}', "gray"),
                    unsafe_allow_html=True)
        hist = pd.DataFrame([{"Version": x["id"], "Created": x["created"],
                              "Grade": x["metrics"]["grade"], "Lang": x["lang"],
                              "Status": x["status"], "Hash": x["hash"]}
                             for x in versions])
        st.dataframe(hist, hide_index=True, use_container_width=True, height=150)

        if len(versions) > 1:
            d1, d2 = st.columns(2)
            va = d1.selectbox("Diff base", vids, index=max(0, vids.index(vid) - 1),
                              key=f"diff_a_{pid}")
            vb = d2.selectbox("Diff compare", vids, index=vids.index(vid),
                              key=f"diff_b_{pid}")
            ta = blocks_text(next(x for x in versions if x["id"] == va)["blocks"])
            tb = blocks_text(next(x for x in versions if x["id"] == vb)["blocks"])
            st.markdown(f'<div class="diffbox">{word_diff_html(ta, tb)}</div>',
                        unsafe_allow_html=True)
        else:
            st.caption("First version — no prior version to compare yet.")

        doc = cb["docs"][v["doc_id"]]
        comp = len([s for s in EXPECTED_SECTIONS if s in doc["sections"]]) / len(EXPECTED_SECTIONS)
        tx = translate_blocks(v["blocks"], v["lang"])
        cov = coverage(tx)
        grade_ok = v["metrics"]["grade"] <= v["target"]
        st.markdown(
            chip(f"Completeness {comp * 100:.0f}%", "green" if comp == 1 else "amber")
            + chip(f"Grade {v['metrics']['grade']} ≤ {v['target']}" if grade_ok
                   else f"Grade {v['metrics']['grade']} > {v['target']}",
                   "green" if grade_ok else "amber")
            + chip(f"Translation {cov * 100:.0f}%", "green" if cov == 1 else "amber"),
            unsafe_allow_html=True)
        acc = st.checkbox("I verified clinical accuracy against the approved source",
                          key=f"acc_{vid}")
        ovr = False
        if cov < 1.0:
            ovr = st.checkbox("Accept pending translation segments (documented override)",
                              key=f"ovr_{vid}")
        note = st.text_area("Review note", key=f"note_{vid}",
                            placeholder="Accuracy, completeness, suitability for this patient…")
        sig = st.text_input(f'Signature — type exactly "{pat["clinician"]}"',
                            key=f"sig_{vid}")
        sig_ok = sig.strip().casefold() == pat["clinician"].casefold()
        r1, r2 = st.columns(2)
        can_approve = (v["status"] == "in_review" and acc and sig_ok
                       and (cov == 1.0 or ovr))
        if r1.button("✅ Approve & sign", type="primary", disabled=not can_approve,
                     key=f"appr_{vid}", use_container_width=True):
            v["status"] = "approved"
            v["review"] = {"reviewer": pat["clinician"], "note": note.strip(),
                           "signed": sig.strip(), "at": iso(now())}
            audit(cb, pat["clinician"], "version.approve", vid,
                  ("override: pending translation • " if ovr else "") + note.strip()[:80])
            st.toast(f"{vid} approved and signed.", icon="✅")
            st.rerun()
        can_change = v["status"] == "in_review" and bool(note.strip()) and sig_ok
        if r2.button("✏ Request changes", disabled=not can_change,
                     key=f"chg_{vid}", use_container_width=True):
            v["status"] = "changes_requested"
            v["review"] = {"reviewer": pat["clinician"], "note": note.strip(),
                           "signed": sig.strip(), "at": iso(now())}
            audit(cb, pat["clinician"], "version.changes", vid, note.strip()[:80])
            st.toast("Changes requested — author notified in audit trail.", icon="✏")
            st.rerun()
        if v["status"] == "draft":
            st.caption("Submit this version for review from the Document Studio to enable approval.")
        if v["review"]:
            st.markdown(f'<div class="cb-card" style="font-size:.85rem">'
                        f'<b>{esc(v["review"]["reviewer"])}</b> • {esc(v["review"]["at"])}<br>'
                        f'{esc(v["review"]["note"])}</div>', unsafe_allow_html=True)

        approved = [x for x in versions if x["status"] == "approved"]
        if approved:
            st.markdown('<div class="cb-h" style="margin-top:14px">Consent documentation</div>',
                        unsafe_allow_html=True)
            av = st.selectbox("Approved version to deliver", [x["id"] for x in approved],
                              key=f"rec_v_{pid}")
            m1, m2 = st.columns(2)
            method = m1.selectbox("Conversation method", ["In-person", "Phone", "Video"],
                                  key=f"rec_m_{pid}")
            interp = m2.checkbox("Interpreter present", key=f"rec_i_{pid}")
            tb = st.text_area("Teach-back summary (patient explained in their own words)",
                              key=f"rec_tb_{pid}")
            ack = st.checkbox("Patient acknowledged the handout and question sheet",
                              key=f"rec_ack_{pid}")
            if st.button("🔏 Create & seal communication record", type="primary",
                         key=f"rec_go_{pid}", disabled=not (ack and tb.strip()),
                         use_container_width=True):
                r = create_record(cb, pid, av, method, interp, tb.strip(),
                                  pat["clinician"])
                st.toast(f'{r["id"]} sealed • chain hash {r["hash"]}', icon="🔏")
                st.rerun()


# ----------------------------------------------------------------------------
# Page: Records & Audit
# ----------------------------------------------------------------------------
def page_records() -> None:
    cb = st.session_state.cb
    sec("Communication Records & Audit",
        "Every delivered conversation is sealed, chained, searchable, and exportable. "
        "Bulk actions support undo; the hash chain is tamper-evident.")

    versions_all = [v for vs in cb["versions"].values() for v in vs]
    recs = cb["records"]
    avg_grade = (sum(r["qs_total"] and next(
        (v["metrics"]["grade"] for vs in cb["versions"].values() for v in vs
         if v["id"] == r["vid"]), 0) for r in recs) / len(recs)) if recs else 0
    appr = sum(1 for v in versions_all if v["status"] == "approved")
    langs_n = len({r["lang"] for r in recs})
    answered = sum(r["qs_answered"] for r in recs)
    asked = sum(r["qs_total"] for r in recs)
    st.markdown('<div class="kpirow">'
                + kpi("Sealed records", str(len(recs)), "tamper-evident chain", "")
                + kpi("Avg reading grade", f"{avg_grade:.1f}", "delivered handouts", "blue")
                + kpi("Languages", str(langs_n), "in delivered records", "violet")
                + kpi("Approval rate", f"{(appr / max(1, len(versions_all)) * 100):.0f}%",
                      f"{appr}/{len(versions_all)} versions", "green")
                + kpi("Questions answered", f"{answered}/{asked}",
                      "at conversation time", "amber")
                + "</div>", unsafe_allow_html=True)

    if recs:
        c1, c2, c3 = st.columns(3)
        lang_counts: dict[str, int] = {}
        for r in recs:
            lang_counts[r["lang"]] = lang_counts.get(r["lang"], 0) + 1
        pie = go.Figure(go.Pie(labels=list(lang_counts), values=list(lang_counts.values()),
                               hole=.6, marker={"colors": CHART8,
                                                "line": {"color": SURFACE, "width": 2}},
                               textinfo="label+percent", textfont={"size": 12}))
        pie.update_layout(title={"text": "Delivered languages", "font": {"size": 14}},
                          height=270, showlegend=False,
                          margin=dict(l=10, r=10, t=40, b=10),
                          paper_bgcolor="rgba(0,0,0,0)")
        c1.plotly_chart(pie, use_container_width=True, config={"displayModeBar": False})
        proc, before_g, after_g = [], [], []
        for r in recs:
            doc = cb["docs"][r["doc_id"]]
            v = next((v for vs in cb["versions"].values() for v in vs
                      if v["id"] == r["vid"]), None)
            proc.append(doc["plain"]["name"].split("(")[0].strip())
            before_g.append(doc["metrics_before"]["grade"])
            after_g.append(v["metrics"]["grade"] if v else 0)
        bars = go.Figure()
        bars.add_bar(x=proc, y=before_g, name="Source grade", marker_color=AMBER,
                     text=before_g, textposition="outside")
        bars.add_bar(x=proc, y=after_g, name="Delivered grade", marker_color=TEAL,
                     text=after_g, textposition="outside")
        bars.update_layout(title={"text": "Reading grade: source → delivered",
                                  "font": {"size": 14}},
                           barmode="group", height=270,
                           yaxis={"range": [0, 17], "gridcolor": "#E7E2D6"},
                           legend={"orientation": "h", "y": -0.25},
                           margin=dict(l=10, r=10, t=40, b=10),
                           paper_bgcolor="rgba(0,0,0,0)",
                           plot_bgcolor="rgba(0,0,0,0)",
                           font={"color": INK, "family": "Segoe UI, Arial"})
        c2.plotly_chart(bars, use_container_width=True, config={"displayModeBar": False})
        statuses = ["draft", "in_review", "approved", "changes_requested"]
        scounts = [sum(1 for v in versions_all if v["status"] == s) for s in statuses]
        sbar = go.Figure(go.Bar(
            x=[s.replace("_", " ") for s in statuses], y=scounts,
            marker_color=[MUTED, BLUE, GREEN, AMBER], text=scounts,
            textposition="outside"))
        sbar.update_layout(title={"text": "Version review pipeline", "font": {"size": 14}},
                           height=270, yaxis={"gridcolor": "#E7E2D6"},
                           margin=dict(l=10, r=10, t=40, b=10),
                           paper_bgcolor="rgba(0,0,0,0)",
                           plot_bgcolor="rgba(0,0,0,0)",
                           font={"color": INK, "family": "Segoe UI, Arial"})
        c3.plotly_chart(sbar, use_container_width=True, config={"displayModeBar": False})

    st.markdown('<div class="cb-h">Records workspace</div>', unsafe_allow_html=True)
    v1, v2 = st.columns([2, 1])
    view_names = ["(apply a saved view)"] + [v["name"] for v in cb["views"]]

    def _apply_view() -> None:
        sel = st.session_state.get("rec_view")
        if sel and sel != "(apply a saved view)":
            view = next((x for x in cb["views"] if x["name"] == sel), None)
            if view:
                st.session_state.rec_search = view["search"]
                st.session_state.rec_langs = view["langs"]
                st.session_state.rec_method = view["method"]
                st.session_state.rec_sort = view["sort"]
            st.session_state.rec_view = "(apply a saved view)"

    v1.selectbox("Saved views", view_names, key="rec_view", on_change=_apply_view)
    with v2.expander("Manage views"):
        nv = st.text_input("Save current filters as", key="new_view_name")
        if st.button("💾 Save view", key="save_view"):
            if nv.strip():
                cb["views"].append({"name": nv.strip(),
                                    "search": st.session_state.rec_search,
                                    "langs": st.session_state.rec_langs,
                                    "method": st.session_state.rec_method,
                                    "sort": st.session_state.rec_sort})
                st.toast("View saved.", icon="💾")
                st.rerun()
        for i, view in enumerate(cb["views"]):
            r1, r2 = st.columns([3, 1])
            r1.caption(view["name"])
            if r2.button("🗑", key=f"delview_{i}"):
                cb["trash"] = {"kind": "view", "idx": i, "item": cb["views"].pop(i),
                               "label": f'view "{view["name"]}"', "target": view["name"]}
                st.toast("View deleted — Undo in sidebar.", icon="🗑")
                st.rerun()

    f1, f2, f3, f4 = st.columns([2, 1.6, 1.2, 1.4])
    search = f1.text_input("Search patient / procedure / record", key="rec_search")
    flangs = f2.multiselect("Language", list(LANGS.keys()), key="rec_langs")
    fmethod = f3.selectbox("Method", ["All", "In-person", "Phone", "Video"], key="rec_method")
    fsort = f4.selectbox("Sort", ["Newest first", "Oldest first", "Patient A–Z",
                                  "Grade low→high"], key="rec_sort")

    rows = []
    for r in recs:
        doc = cb["docs"][r["doc_id"]]
        v = next((v for vs in cb["versions"].values() for v in vs
                  if v["id"] == r["vid"]), None)
        rows.append({"Select": False, "Record": r["id"],
                     "Patient": display_name(cb, r["pid"]),
                     "Procedure": doc["plain"]["name"], "Language": r["lang"],
                     "Version": r["vid"],
                     "Grade": v["metrics"]["grade"] if v else 0.0,
                     "Acknowledged": r["created"], "Clinician": r["clinician"],
                     "Method": r["method"], "_hash": r["hash"]})
    df = pd.DataFrame(rows)
    if search:
        s = search.lower()
        df = df[df.apply(lambda row: s in " ".join(str(x) for x in row).lower(), axis=1)]
    if flangs:
        df = df[df["Language"].isin(flangs)]
    if fmethod != "All":
        df = df[df["Method"] == fmethod]
    if fsort == "Newest first":
        df = df.sort_values("Acknowledged", ascending=False)
    elif fsort == "Oldest first":
        df = df.sort_values("Acknowledged")
    elif fsort == "Patient A–Z":
        df = df.sort_values("Patient")
    else:
        df = df.sort_values("Grade")
    df = df.reset_index(drop=True)

    selected: list[str] = []
    if df.empty:
        st.info("No records match the current filters. Adjust filters, run the simulation, "
                "or seal a record from the review page.")
    else:
        ed_key = f"rec_ed_{len(df)}_{search}_{fsort}_{fmethod}_{'-'.join(flangs)}"
        edited = st.data_editor(
            df, key=ed_key, hide_index=True, use_container_width=True,
            num_rows="fixed",
            disabled=[c for c in df.columns if c != "Select"],
            column_config={"Select": st.column_config.CheckboxColumn("Select", default=False),
                           "_hash": st.column_config.TextColumn("Chain hash")})
        selected = edited.loc[edited["Select"], "Record"].tolist()
        b1, b2, b3 = st.columns([1.4, 1.4, 2])
        payload = canon([next(r for r in recs if r["id"] == rid) for rid in selected])
        b1.download_button(f"⬇ Export selected JSON ({len(selected)})", payload,
                           file_name="communication_records.json",
                           mime="application/json", disabled=not selected,
                           use_container_width=True)
        if b2.button(f"🗑 Delete selected ({len(selected)})", disabled=not selected,
                     use_container_width=True):
            items = [(i, r) for i, r in enumerate(cb["records"]) if r["id"] in selected]
            cb["records"] = [r for r in cb["records"] if r["id"] not in selected]
            seal_records(cb)
            cb["trash"] = {"kind": "records", "items": items,
                           "label": f"{len(items)} record(s)", "target": "records"}
            audit(cb, "Workspace user", "record.delete", ",".join(selected),
                  "stored for undo • chain re-sealed")
            st.session_state.pop(ed_key, None)
            st.toast(f"{len(items)} record(s) deleted — Undo in sidebar.", icon="🗑")
            st.rerun()
        b3.caption("Selection supports bulk export and bulk delete with undo. "
                   "Deleting re-seals the chain; restoring re-seals it again.")

        rid = st.selectbox("Open record detail", df["Record"].tolist(), key="rec_detail")
        r = next(x for x in recs if x["id"] == rid)
        v = next(v for vs in cb["versions"].values() for v in vs if v["id"] == r["vid"])
        with st.expander(f"📄 {rid} — full handout, teach-back & seal", expanded=True):
            m1, m2 = st.columns([1, 1])
            m1.markdown(
                chip(r["lang"], "violet") + chip(r["method"], "blue")
                + chip(f'{r["qs_answered"]}/{r["qs_total"]} questions answered', "green")
                + chip(f'content {r["content_hash"]}', "gray")
                + chip(f'chain {r["hash"]}', "teal"),
                unsafe_allow_html=True)
            m1.markdown(f'<div class="cb-card" style="font-size:.85rem">'
                        f'<b>Teach-back:</b> {esc(r["teachback"])}<br>'
                        f'<b>Clinician:</b> {esc(r["clinician"])} • '
                        f'<b>Sealed:</b> {esc(r["created"])}</div>', unsafe_allow_html=True)
            tx = translate_blocks(v["blocks"], r["lang"])
            meta = {"id": r["id"], "created": r["created"],
                    "clinician": r["clinician"], "method": r["method"],
                    "content_hash": r["content_hash"], "hash": r["hash"]}
            m1.download_button("⬇ Record handout (.html)",
                               handout_html(cb, r["pid"], tx, r["profile"], meta),
                               file_name=f"{rid}.html", mime="text/html",
                               use_container_width=True)
            m1.download_button("⬇ Record JSON", canon(r), file_name=f"{rid}.json",
                               mime="application/json", use_container_width=True)
            components.html(handout_html(cb, r["pid"], tx, r["profile"], meta),
                            height=430, scrolling=True)

    st.markdown("")
    sec("Audit trail — hash-chained, attributable, retained")
    ok, bad = verify_audit(cb)
    rok, rbad = verify_records(recs)
    a1, a2, a3, a4 = st.columns([1.2, 1.2, 1.6, 2])
    if a1.button("🔍 Verify hash chains", use_container_width=True):
        if ok and rok:
            st.success(f"Integrity verified: {len(cb['audit'])} audit entries and "
                       f"{len(recs)} records chain cleanly from GENESIS.")
        else:
            st.error(f"Chain broken at audit {bad or '—'} / record {rbad or '—'}.")
    if a2.button("🧪 Tamper test (on a copy)", use_container_width=True):
        if not recs:
            st.info("Seal a record first to run the tamper test.")
        else:
            copy_recs = copy.deepcopy(recs)
            copy_recs[0]["teachback"] += " (altered)"
            tok, tbad = verify_records(copy_recs)
            if not tok:
                st.warning(f"Tamper detected in {tbad} on the mutated copy — the chain "
                           "caught it. Live data was not touched.")
    purge_ok = a3.checkbox(f"Purge audit older than {cb['settings']['retention']} days",
                           key="purge_ok")
    if a4.button("🧹 Apply retention purge", disabled=not purge_ok,
                 use_container_width=True):
        cutoff = now() - timedelta(days=cb["settings"]["retention"])
        keep, removed = [], []
        for a in cb["audit"]:
            try:
                ts = datetime.strptime(a["ts"], "%Y-%m-%d %H:%M")
            except ValueError:
                ts = now()
            (keep if ts >= cutoff else removed).append(a)
        if removed:
            cb["trash"] = {"kind": "audit", "items": copy.deepcopy(cb["audit"]),
                           "label": f"{len(removed)} audit entries", "target": "audit"}
            cb["audit"] = keep
            rechain_audit(cb)
            audit(cb, "Records Office", "retention.purge", "audit",
                  f"{len(removed)} entries removed • chain re-sealed")
            st.toast(f"{len(removed)} aged entries purged — Undo in sidebar.", icon="🧹")
            st.rerun()
        else:
            st.info("Nothing older than the retention window.")
    adf = pd.DataFrame([{"Time": a["ts"], "Actor": a["actor"], "Action": a["action"],
                         "Target": a["target"], "Details": a["details"],
                         "Hash": a["hash"]} for a in reversed(cb["audit"])])
    st.dataframe(adf, hide_index=True, use_container_width=True, height=280)
    if cb["translation_queue"]:
        st.markdown(chip(f'{len(cb["translation_queue"])} batch(es) in certified '
                         "translation queue", "amber"), unsafe_allow_html=True)


# ----------------------------------------------------------------------------
# Sidebar & shell
# ----------------------------------------------------------------------------
PAGES = ["🎬 Live Simulation", "🧾 Document Studio", "🌍 Language & Access",
         "❓ Questions & Review", "🔏 Records & Audit"]


def sidebar(cb: dict) -> str:
    sb = st.sidebar
    sb.markdown('<div style="font-family:Georgia,serif;font-size:1.3rem;font-weight:700;'
                'color:#F3FBF8">ConsentBridge</div>'
                '<div style="font-size:.72rem;color:#99E5DC;margin-bottom:10px">'
                'Consent → Clarity → Documented</div>', unsafe_allow_html=True)
    page = sb.radio("Workspace", PAGES, key="nav", label_visibility="collapsed")
    sb.divider()
    inst = sb.text_input("Institution", key="set_inst")
    cb["settings"]["institution"] = inst
    deid = sb.toggle("De-identify names in views & exports", key="set_deid")
    cb["settings"]["deid"] = deid
    ret = sb.slider("Audit retention (days)", 30, 365, key="set_ret")
    cb["settings"]["retention"] = ret
    sb.divider()
    n_rec = len(cb["records"])
    n_ver = sum(len(v) for v in cb["versions"].values())
    n_appr = sum(1 for vs in cb["versions"].values() for v in vs
                 if v["status"] == "approved")
    sb.markdown(
        f'<div style="font-size:.8rem;line-height:2;color:#BFF3EA">'
        f'👥 <b>{len(cb["patients"])}</b> patients &nbsp;•&nbsp; 📄 <b>{len(cb["docs"])}</b> consents<br>'
        f'🗂 <b>{n_ver}</b> versions &nbsp;•&nbsp; ✅ <b>{n_appr}</b> approved<br>'
        f'🔏 <b>{n_rec}</b> sealed records &nbsp;•&nbsp; 🌍 <b>{len(LANGS)}</b> languages</div>',
        unsafe_allow_html=True)
    undo_sidebar(cb)
    with sb.expander("⟲ Reset demo data"):
        ok = st.checkbox("Confirm full reset", key="reset_ok")
        if st.button("Reset & replay simulation", disabled=not ok,
                     use_container_width=True):
            for k in list(st.session_state.keys()):
                del st.session_state[k]
            st.rerun()
    with sb.expander("🛡 Governance & safety"):
        st.markdown(
            '<div style="font-size:.76rem;line-height:1.7;color:#D7ECE7">'
            '• All patients, clinicians and documents are <b>fictional</b>.<br>'
            '• Not medical advice; a qualified clinician must review every handout.<br>'
            '• Translation gaps are flagged for certified humans, never hidden.<br>'
            '• Fully offline — no API keys, no data leaves this device.<br>'
            '• Hash-chained audit supports accountability and retention.<br>'
            '• MIT-style demo. Replace seeds with governed data before any pilot.</div>',
            unsafe_allow_html=True)
    return page


def main() -> None:
    st.set_page_config(page_title="ConsentBridge — Patient Communication Studio",
                       page_icon="🩺", layout="wide",
                       initial_sidebar_state="expanded")
    ss = st.session_state
    if "cb" not in ss:
        ss.cb = seed()
        ss.nav = PAGES[0]
        ss.sel_patient = "P-004"
        ss.sim_speed = 1.0
        ss.sim_caps = True
        ss.set_inst = ss.cb["settings"]["institution"]
        ss.set_deid = False
        ss.set_ret = 90
        ss.rec_search = ""
        ss.rec_langs = []
        ss.rec_method = "All"
        ss.rec_sort = "Newest first"
        ss.rec_view = "(apply a saved view)"
    apply_pending()
    cb = ss.cb
    ent = "" if cb["settled"] else " ent"
    st.markdown(CSS, unsafe_allow_html=True)
    n_rec = len(cb["records"])
    st.markdown(
        f'<div class="cb-top{ent}">'
        f'<div style="font-size:1.7rem">🩺</div>'
        f'<div><div class="cb-brand">ConsentBridge</div>'
        f'<div class="cb-tag">Approved consent → plain language → any language → '
        f'accessible → questions → signed review → sealed record</div></div>'
        f'<div class="cb-chips"><span class="tchip">OFFLINE • NO API KEYS</span>'
        f'<span class="tchip">{n_rec} SEALED RECORDS</span>'
        f'<span class="tchip hot">FICTIONAL DEMO</span></div></div>',
        unsafe_allow_html=True)
    page = sidebar(cb)
    if page == PAGES[0]:
        page_simulation()
    elif page == PAGES[1]:
        page_studio()
    elif page == PAGES[2]:
        page_language()
    elif page == PAGES[3]:
        page_questions()
    else:
        page_records()
    st.markdown(
        '<div class="foot">ConsentBridge • single-file Streamlit demo • fictional data, '
        'human review required • hash-chained audit • built for hospital subscriptions '
        'and patient-communication licensing</div>', unsafe_allow_html=True)
    cb["settled"] = True


main()