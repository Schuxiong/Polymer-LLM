from __future__ import annotations

import re


METHOD_ALIASES = {
    "ftir": "FTIR",
    "fourier transform infrared spectroscopy": "FTIR",
    "xrd": "XRD",
    "x-ray diffraction": "XRD",
    "sem": "SEM",
    "scanning electron microscopy": "SEM",
    "tem": "TEM",
    "transmission electron microscopy": "TEM",
    "dsc": "DSC",
    "differential scanning calorimetry": "DSC",
    "tga": "TGA",
    "thermogravimetric analysis": "TGA",
    "nmr": "NMR",
    "nuclear magnetic resonance": "NMR",
    "electrochemical impedance spectroscopy": "EIS",
    "eis": "EIS",
    "cyclic voltammetry": "CV",
    "cv": "CV",
}

MATERIAL_ALIASES = {
    "polyethylene oxide": "PEO",
    "peo": "PEO",
    "poly(vinyl alcohol)": "PVA",
    "pva": "PVA",
    "polyethylene glycol": "PEG",
    "peg": "PEG",
    "poly(vinylidene fluoride)": "PVDF",
    "pvdf": "PVDF",
    "litsfi": "LiTFSI",
    "lithium bis(trifluoromethanesulfonyl)imide": "LiTFSI",
    "graphene oxide": "GO",
}

POLYMER_SYSTEM_ALIASES = {
    "polymer electrolyte": "聚合物电解质",
    "solid polymer electrolyte": "固态聚合物电解质",
    "hydrogel": "水凝胶",
    "membrane": "膜材料",
    "elastomer": "弹性体",
    "nanocomposite": "纳米复合材料",
    "composite": "复合材料",
}

PERFORMANCE_PATTERNS = [
    r"\b\d+(?:\.\d+)?\s?(?:mS/cm|S/cm|MPa|GPa|%|°C|V)\b",
    r"\bionic conductivity\b",
    r"\btensile strength\b",
    r"\bstability\b",
    r"\bcycle life\b",
]


def normalize_methods(methods: list[str]) -> list[str]:
    return _normalize_terms(methods, METHOD_ALIASES)


def normalize_materials(materials: list[str]) -> list[str]:
    return _normalize_terms(materials, MATERIAL_ALIASES)


def normalize_polymer_systems(items: list[str]) -> list[str]:
    return _normalize_terms(items, POLYMER_SYSTEM_ALIASES)


def extract_performance_metrics(text: str) -> list[str]:
    matches: list[str] = []
    for pattern in PERFORMANCE_PATTERNS:
        matches.extend(re.findall(pattern, text, flags=re.IGNORECASE))
    normalized: list[str] = []
    for match in matches:
        value = match if isinstance(match, str) else " ".join(part for part in match if part)
        if value and value not in normalized:
            normalized.append(value)
    return normalized


def _normalize_terms(items: list[str], aliases: dict[str, str]) -> list[str]:
    normalized: list[str] = []
    for item in items:
        canonical = aliases.get(item.strip().lower(), item.strip())
        if canonical and canonical not in normalized:
            normalized.append(canonical)
    return normalized
