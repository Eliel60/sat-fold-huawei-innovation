"""What the examination guide knows: signs to look for, by body zone, and the diseases they fit.

DECISION SUPPORT, NOT A DIAGNOSIS. The guide lists diseases COMPATIBLE with the signs seen; the
vet decides and the lab confirms. It is written for cattle.

Sources
- [WOAH-card] WOAH technical disease card, Foot and mouth disease (last updated April 2013):
  clinical signs in cattle, lesion sites, differential diagnosis list, samples, lab tests.
  https://www.woah.org/app/uploads/2021/03/foot-and-mouth-disease.pdf
- [WOAH-recognise] WOAH leaflet "Foot and mouth disease - How to recognise the disease in your
  cattle or other farm animals" (2023).
- [WOAH-sampling] WOAH leaflet "Sampling for foot and mouth disease diagnosis - The role of
  veterinarians and veterinary paraprofessionals" (2023).
- [WOAH-page] https://www.woah.org/en/disease/foot-and-mouth-disease/ ("FMD is a WOAH-listed
  disease and must be reported"; FMD "cannot be differentiated clinically from other vesicular
  diseases").
- [vet-check] General veterinary knowledge used for the other diseases' distinguishing signs
  and for the weights. NOT from WOAH: TO BE VALIDATED BY A VETERINARIAN before real use.

Weights (1 = fits, 2 = typical, 3 = hallmark) only order the list; they are not probabilities.
"""

ZONES = {
    "mouth": "Mouth, tongue, gums",
    "muzzle": "Muzzle, nostrils",
    "eyes": "Eyes",
    "feet": "Feet: claws, coronary band",
    "udder": "Udder, teats",
    "rear": "Rear: tail, vulva, hindquarters",
    "general": "General state",
}

# code -> (zone, label, source)
SIGNS = {
    "mouth_vesicles": ("mouth", "Vesicles (blisters) on the tongue, dental pad, gums, cheeks, palate or lips", "WOAH-card"),
    "mouth_erosions": ("mouth", "Erosions (raw areas) in the mouth, e.g. where blisters burst", "WOAH-card"),
    "drooling": ("mouth", "Drooling, strings of saliva", "WOAH-card"),
    "lip_smacking": ("mouth", "Smacking of the lips, grinding of the teeth", "WOAH-card"),
    "oral_papules": ("mouth", "Raised red bumps (papules), not blisters, in the mouth or on the muzzle", "vet-check"),
    "nose_vesicles": ("muzzle", "Vesicles or erosions on the nostrils or muzzle", "WOAH-card"),
    "nasal_discharge": ("muzzle", "Nasal discharge, red inflamed nose", "vet-check"),
    "eye_discharge": ("eyes", "Watery or pus discharge, red eyes (conjunctivitis)", "vet-check"),
    "corneal_opacity": ("eyes", "Cloudy (opaque) cornea", "vet-check"),
    "foot_vesicles": ("feet", "Vesicles between the claws or on the coronary band", "WOAH-card"),
    "lameness": ("feet", "Lameness, stamping or kicking the feet", "WOAH-card"),
    "coronitis": ("feet", "Red, swollen coronary band without blisters", "vet-check"),
    "teat_vesicles": ("udder", "Vesicles or erosions on the teats or udder", "WOAH-card"),
    "teat_only": ("udder", "Lesions on the teats ONLY, none in the mouth or on the feet", "vet-check"),
    "tail_soiling": ("rear", "Tail and hindquarters soiled with diarrhoea", "vet-check"),
    "vulva_lesions": ("rear", "Pustules or red sores on the vulva", "vet-check"),
    "vulval_discharge": ("rear", "Discharge from the vulva, or afterbirth not passed after an abortion", "vet-check"),
    "fever": ("general", "Fever", "WOAH-card"),
    "shivering": ("general", "Shivering", "WOAH-card"),
    "anorexia": ("general", "Not eating (loss of appetite)", "WOAH-card"),
    "milk_drop": ("general", "Drop in milk yield", "WOAH-card"),
    "less_active": ("general", "Moves less, reluctant to move", "WOAH-card"),
    "several_animals": ("general", "Several animals affected at the same time", "WOAH-card"),
    "young_deaths": ("general", "Sudden deaths of young calves", "WOAH-card"),
    "abortion": ("general", "Abortion", "WOAH-card"),
    "diarrhoea": ("general", "Diarrhoea", "vet-check"),
    "respiratory": ("general", "Coughing, fast or difficult breathing", "vet-check"),
    "horses_affected": ("general", "Horses on the farm also have mouth or foot lesions", "vet-check"),
    "sheep_contact": ("general", "Recent close contact with sheep (e.g. lambing) or wildebeest", "vet-check"),
}

VESICLE_SIGNS = ("mouth_vesicles", "nose_vesicles", "foot_vesicles", "teat_vesicles")

# What the collar already measured (alert reasons, herd warning) -> sign, ticked for the vet.
MEASURED = {"temperature high": "fever", "activity low": "less_active"}

# id -> name, sign weights, signs that do NOT fit, note, source of the note
DISEASES = {
    "fmd": {
        "name": "Foot-and-mouth disease",
        "signs": {"mouth_vesicles": 3, "foot_vesicles": 3, "teat_vesicles": 2, "nose_vesicles": 2,
                  "mouth_erosions": 1, "drooling": 2, "lip_smacking": 2, "lameness": 2, "fever": 1,
                  "shivering": 1, "anorexia": 1, "milk_drop": 1, "less_active": 1,
                  "several_animals": 2, "young_deaths": 2, "abortion": 1},
        "against": ["teat_only", "oral_papules"],
        "note": "Cannot be told apart from vesicular stomatitis by examination (WOAH). WOAH-listed: "
                "a suspicion must be reported to the veterinary authorities. Lab confirmation is urgent.",
        "source": "WOAH-card",
    },
    "vs": {
        "name": "Vesicular stomatitis",
        "signs": {"mouth_vesicles": 3, "nose_vesicles": 2, "foot_vesicles": 2, "teat_vesicles": 2,
                  "drooling": 2, "mouth_erosions": 1, "lameness": 1, "fever": 1, "several_animals": 1,
                  "horses_affected": 3},
        "against": ["teat_only"],
        "note": "Clinically indistinguishable from foot-and-mouth disease (WOAH). Horses can also be "
                "affected, which does not happen with foot-and-mouth disease.",
        "source": "WOAH-card",
    },
    "bvd": {
        "name": "Bovine viral diarrhoea / mucosal disease",
        "signs": {"mouth_erosions": 2, "diarrhoea": 3, "tail_soiling": 2, "vulval_discharge": 1, "fever": 1, "anorexia": 1, "nasal_discharge": 1,
                  "drooling": 1, "coronitis": 1, "lameness": 1, "abortion": 1},
        "against": [],
        "note": "Erosions without blisters before them; diarrhoea is common.",
        "source": "vet-check",
    },
    "ibr": {
        "name": "Infectious bovine rhinotracheitis",
        "signs": {"nasal_discharge": 3, "respiratory": 3, "eye_discharge": 2, "vulva_lesions": 3,
                  "vulval_discharge": 1, "fever": 1,
                  "milk_drop": 1, "anorexia": 1, "abortion": 1},
        "against": [],
        "note": "Mainly a respiratory disease: red nose, discharge, coughing. Its genital form "
                "gives pustules on the vulva.",
        "source": "vet-check",
    },
    "bt": {
        "name": "Bluetongue",
        "signs": {"coronitis": 2, "mouth_erosions": 1, "drooling": 1, "nasal_discharge": 1,
                  "fever": 1, "lameness": 1, "less_active": 1},
        "against": [],
        "note": "Often mild or without signs in cattle; spread by biting midges.",
        "source": "vet-check",
    },
    "ehd": {
        "name": "Epizootic haemorrhagic disease",
        "signs": {"coronitis": 2, "mouth_erosions": 1, "drooling": 1, "fever": 1, "lameness": 1,
                  "anorexia": 1},
        "against": [],
        "note": "Resembles bluetongue; spread by biting midges.",
        "source": "vet-check",
    },
    "mammillitis": {
        "name": "Bovine mammillitis",
        "signs": {"teat_vesicles": 2, "teat_only": 3},
        "against": ["mouth_vesicles", "foot_vesicles"],
        "note": "Lesions limited to the teats and udder.",
        "source": "vet-check",
    },
    "bps": {
        "name": "Bovine papular stomatitis",
        "signs": {"oral_papules": 3, "mouth_erosions": 1},
        "against": ["mouth_vesicles", "foot_vesicles"],
        "note": "Raised papules rather than blisters; usually mild, mostly in young cattle.",
        "source": "vet-check",
    },
    "mcf": {
        "name": "Malignant catarrhal fever",
        "signs": {"corneal_opacity": 3, "sheep_contact": 3, "fever": 2, "nasal_discharge": 1,
                  "eye_discharge": 1, "mouth_erosions": 1, "diarrhoea": 1, "tail_soiling": 1},
        "against": [],
        "note": "High fever, cloudy eyes, often fatal; linked to contact with sheep or wildebeest.",
        "source": "vet-check",
    },
}

# Also in WOAH's differential list, but not ranked for cattle here.
NOT_RANKED = [
    "Rinderpest: eradicated worldwide (declared in 2011).",
    "Swine vesicular disease, vesicular exanthema of swine: diseases of pigs.",
    "Contagious ecthyma (orf): mainly sheep and goats.",
]

SHOW_FROM = 2   # a disease is listed from this total weight

# What to do when a blister (vesicle) is seen: from WOAH-card, WOAH-page and WOAH-sampling.
VESICULAR_STEPS = [
    "Report the suspicion to the veterinary authorities now: foot-and-mouth disease is "
    "WOAH-listed and cannot be ruled out by examination alone.",
    "Keep the animals on the farm and stop movements of animals, people and vehicles; clean and "
    "disinfect boots, clothing, tools and vehicles.",
    "Sample: about 1 g of tissue from an unruptured or recently ruptured vesicle, and vesicular "
    "fluid. Put epithelium in transport medium at pH 7.2-7.6 and keep it cool.",
    "If asked by the lab: oesophageal-pharyngeal fluid (probang cup), refrigerated or frozen at "
    "once, and blood for serum.",
    "Label each container with a waterproof marker; add the animal (age, sex, breed, vaccination "
    "status, ID) and owner details. Take duplicates if two labs will test.",
    "Keep samples at 4 °C with ice packs for a 1-2 day shipment. Suspect foot-and-mouth "
    "material needs special precautions for transport.",
    "Lab tests: antigen ELISA (also gives the serotype) and RT-PCR, in a laboratory meeting "
    "WOAH requirements.",
]
GENERAL_STEPS = [
    "No blister seen: foot-and-mouth disease is less likely, but check every zone, on several "
    "animals if more are sick.",
    "Choose the lab test with the lab for the most compatible disease below, and record the "
    "sample on the alert page.",
]


def assess(signs, measured=()):
    """Diseases compatible with the ticked `signs` (plus the `measured` ones), best first.

    Returns {"signs": [...], "vesicular": bool, "diseases": [...], "steps": [...]}. Each disease:
    {id, name, score, matched: [labels], against: [labels], note, source}.
    """
    ticked = [s for s in dict.fromkeys([*measured, *signs]) if s in SIGNS]
    chosen = set(ticked)
    diseases = []
    for did, d in DISEASES.items():
        matched = [s for s in d["signs"] if s in chosen]
        against = [s for s in d["against"] if s in chosen]
        score = sum(d["signs"][s] for s in matched) - 2 * len(against)
        if score >= SHOW_FROM:
            diseases.append({
                "id": did, "name": d["name"], "score": score,
                "matched": [SIGNS[s][1] for s in matched],
                "against": [SIGNS[s][1] for s in against],
                "note": d["note"], "source": d["source"],
            })
    diseases.sort(key=lambda x: (-x["score"], x["name"]))
    vesicular = any(s in chosen for s in VESICLE_SIGNS)
    return {"signs": ticked, "vesicular": vesicular, "diseases": diseases,
            "steps": VESICULAR_STEPS if vesicular else (GENERAL_STEPS if ticked else [])}


def measured_signs(alert, herd_warning=False):
    """Signs the collar already measured for this alert."""
    out = [MEASURED[r] for r in (alert.reasons or []) if r in MEASURED]
    if herd_warning:
        out.append("several_animals")
    return list(dict.fromkeys(out))


# ---------------------------------------------------------------------------------------------
# Farmer check: plain questions, zone by zone, and how urgent it is to call the vet.
# The farmer answers yes / no / not sure; the guide says WHEN to call the vet, never what the
# disease is. "Call now" rules follow WOAH (blisters, drooling with lameness, several animals,
# deaths of young calves: a suspicion to report). The other levels are general veterinary
# practice [vet-check]: TO BE VALIDATED BY A VETERINARIAN.
# ---------------------------------------------------------------------------------------------

# zone -> (how to look, [(sign code, question)])
FARMER = {
    "general": ("Look at her from a few metres away first, then at the other animals.", [
        ("anorexia", "Is she not eating, or eating much less than usual?"),
        ("milk_drop", "Is she giving much less milk than usual?"),
        ("fever", "Did you take her temperature (thermometer in the rectum): is it above 39.5 °C?"),
        ("less_active", "Is she moving much less than usual, or not wanting to get up?"),
        ("shivering", "Is she shivering?"),
        ("respiratory", "Is she coughing, or breathing fast or with difficulty?"),
        ("diarrhoea", "Does she have diarrhoea?"),
        ("several_animals", "Are other animals sick in the same way?"),
        ("young_deaths", "Have young calves died suddenly?"),
        ("abortion", "Has she (or another cow) aborted?"),
        ("horses_affected", "Do horses on the farm also have sores in the mouth or on the feet?"),
    ]),
    "mouth": ("Wear gloves. Have someone hold her head, lift the lip gently and look at the "
              "tongue, the gums and the hard pad at the top front. Use a torch.", [
        ("drooling", "Is she drooling, with strings of saliva hanging from her mouth?"),
        ("mouth_vesicles", "Do you see blisters (bubbles of skin with liquid) in the mouth or on the lips?"),
        ("mouth_erosions", "Do you see raw red patches, as if skin has peeled off, in the mouth?"),
        ("lip_smacking", "Is she smacking her lips or grinding her teeth?"),
    ]),
    "muzzle": ("Look at the nose and the nostrils.", [
        ("nose_vesicles", "Do you see blisters or raw patches on the nose or nostrils?"),
        ("nasal_discharge", "Is her nose running, or very red?"),
    ]),
    "eyes": ("Look at both eyes from the side.", [
        ("eye_discharge", "Are her eyes red, watery, or with pus?"),
        ("corneal_opacity", "Is the front of an eye cloudy or white?"),
    ]),
    "feet": ("Watch her walk, then look between the claws and at the top of the hoof (wear gloves).", [
        ("lameness", "Is she limping, stamping or kicking her feet, or not wanting to walk?"),
        ("foot_vesicles", "Do you see blisters or raw patches between the claws or at the top of the hoof?"),
    ]),
    "udder": ("Look at the teats and the udder before milking (wear gloves).", [
        ("teat_vesicles", "Do you see blisters or raw patches on the teats or the udder?"),
    ]),
    "rear": ("Look at the tail, under the tail and at the back legs.", [
        ("tail_soiling", "Are the tail and back legs dirty with diarrhoea?"),
        ("vulval_discharge", "Is liquid or pus coming from under the tail (vulva)?"),
        ("vulva_lesions", "Do you see spots or red sores on the vulva?"),
    ]),
}
FARMER_SIGNS = {code for _, qs in FARMER.values() for code, _ in qs}

# Alone, these are mild; with others, or two of them, call the vet today.
MINOR = {"less_active", "eye_discharge", "nasal_discharge", "shivering", "lip_smacking"}
URGENT_ALONE = set(VESICLE_SIGNS) | {"young_deaths", "horses_affected"}
URGENT_PAIRS = [("drooling", "lameness"), ("drooling", "several_animals"),
                ("lameness", "several_animals"), ("mouth_erosions", "several_animals")]

TRIAGE = {
    "now": ("Call the vet now",
            ["Call the vet now and say what you saw (the message below).",
             "Keep ALL animals on the farm: do not sell, move or lend any animal until the vet has come.",
             "Keep her apart from the others if you can. Keep visitors and vehicles away.",
             "After touching her: wash your hands, clean your boots, change your clothes before "
             "going near other animals.",
             "Do not burst or touch the blisters."]),
    "today": ("Call the vet today",
              ["Call the vet today and say what you saw (the message below).",
               "Keep her apart if you can; give her water, food and shade.",
               "Look at her again in a few hours. If you see blisters, drooling with limping, or "
               "other animals getting sick: call the vet NOW."]),
    "watch": ("Watch her",
              ["Look at her again in about 6 hours, and when the collar alerts again.",
               "Call the vet if she gets worse, stops eating, or if you are worried: you can always call."]),
}


def triage(yes, unsure=()):
    """How urgent it is to call the vet, from the farmer's answers. Not a diagnosis.

    Returns {"level": "now"|"today"|"watch"|None, "title", "why": [...], "do": [...],
    "signs": [codes], "unsure": [codes], "seen": [labels], "unsure_labels": [labels]}."""
    yes = [s for s in dict.fromkeys(yes) if s in SIGNS]
    unsure = [s for s in dict.fromkeys(unsure) if s in SIGNS and s not in yes]
    y = set(yes)
    why = []
    if y & set(VESICLE_SIGNS):
        why.append("Blisters can be foot-and-mouth disease: it spreads very fast and must be "
                   "reported to the veterinary authorities. Only the vet and the lab can say what it is.")
    if "young_deaths" in y:
        why.append("Sudden deaths of young calves can come with a disease that spreads fast.")
    if "horses_affected" in y:
        why.append("Horses with the same sores: a disease that spreads between animals is possible.")
    for a, b in URGENT_PAIRS:
        if a in y and b in y:
            why.append(f"{SIGNS[a][1]} together with: {SIGNS[b][1].lower()}.")
    if why:
        level = "now"
    else:
        serious = y - MINOR
        unsure_blisters = set(unsure) & set(VESICLE_SIGNS)
        if serious or len(y) >= 2 or unsure_blisters:
            level = "today"
            if unsure_blisters:
                why.append("You were not sure about blisters: the vet must look at them.")
            if serious or len(y) >= 2:
                why.append("She shows signs of illness that the vet should examine.")
        elif y or unsure:
            level = "watch"
            why.append("Only a mild sign so far.")
        else:
            level = None
    title, do = TRIAGE[level] if level else ("", [])
    return {"level": level, "title": title, "why": why, "do": do, "signs": yes, "unsure": unsure,
            "seen": [SIGNS[s][1] for s in yes], "unsure_labels": [SIGNS[s][1] for s in unsure]}


# Example photos for the farmer questions: "does it look like this?". Real cases from Wikimedia
# Commons, resized (frontend/static/img/signs/, credits in CREDITS.md there). An example of
# the SIGN, not of the disease: the caption says which case it comes from.
# sign code -> [(file, caption, author, licence, Commons file name)]
_IZ = "Dr. Tsv. Alexandrov (uploaded by Izvora)"
_LU = "Lucyin (Lucien Mahin)"
SIGN_PHOTOS = {
    "mouth_vesicles": [
        ("mouth_vesicles-1.jpg", "Burst blister on the inside of the lip (cow with foot-and-mouth disease).",
         "OutJackHD", "CC BY 3.0", "Febre aftosa1.png"),
        ("mouth_vesicles-2.jpg", "Burst blister on the dental pad, skin peeling off (cow with foot-and-mouth disease).",
         "USDA", "Public domain", "Foot and mouth disease in mouth.jpg"),
    ],
    "mouth_erosions": [
        ("mouth_erosions-1.jpg", "Raw red patches on the gums and the dental pad (cow with foot-and-mouth disease).",
         _IZ, "CC BY-SA 3.0", "FMD Ki 4.JPG"),
        ("mouth_erosions-2.jpg", "Raw patches on the tongue (cow with foot-and-mouth disease).",
         _IZ, "CC BY-SA 3.0", "FMD Ki 7.JPG"),
    ],
    "drooling": [
        ("drooling-1.jpg", "Strings of saliva and a runny nose (cow with infectious bovine rhinotracheitis).",
         _LU, "CC BY-SA 4.0", "Nazitchenålite virûsse corante nåze.jpg"),
    ],
    "nasal_discharge": [
        ("nasal_discharge-1.jpg", "Clear, runny nose (cow with infectious bovine rhinotracheitis).",
         _LU, "CC BY-SA 4.0", "Nazitchenålite virûsse åmaye claire nåze.jpg"),
    ],
    "eye_discharge": [
        ("eye_discharge-1.jpg", "Red, swollen inside of the eyelid (conjunctivitis, infectious bovine rhinotracheitis).",
         _LU, "CC BY-SA 4.0", "Nazitchenålite virûsse djontivite toprès.jpg"),
    ],
    "corneal_opacity": [
        ("corneal_opacity-1.jpg", "Cloudy, white front of the eye (cow with malignant catarrhal fever).",
         "Fakri Fatima Zohra, with L. Mahin", "CC BY-SA 3.0", "Malignant catarrhal fever eye large ring.jpg"),
    ],
    "foot_vesicles": [
        ("foot_vesicles-1.jpg", "Raw sore between the claws (cow with foot-and-mouth disease).",
         _IZ, "CC BY-SA 3.0", "FMD Ki 6.JPG"),
        ("foot_vesicles-2.jpg", "Sore at the top of the hoof and between the claws (cow with foot-and-mouth disease).",
         _IZ, "CC BY-SA 3.0", "FMD Ki 2.JPG"),
    ],
    "teat_vesicles": [
        ("teat_vesicles-1.jpg", "Blisters and sores on the teats (cow with foot-and-mouth disease).",
         _IZ, "CC BY-SA 3.0", "FMD Ki 3.JPG"),
        ("teat_vesicles-2.jpg", "Blisters on the teats (cow with foot-and-mouth disease).",
         "Dr. D. Denev (uploaded by Izvora)", "CC BY-SA 3.0", "FMD Rz 2.JPG"),
    ],
    "tail_soiling": [
        ("tail_soiling-1.jpg", "Tail and back legs dirty with liquid diarrhoea.",
         "AHMinervino", "CC BY-SA 4.0", "Diarreia acidose.png"),
    ],
}


def commons_url(name):
    from urllib.parse import quote
    return "https://commons.wikimedia.org/wiki/File:" + quote(name.replace(" ", "_"))
