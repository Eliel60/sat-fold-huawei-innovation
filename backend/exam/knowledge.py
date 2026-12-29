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
