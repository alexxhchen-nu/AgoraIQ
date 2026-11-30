"""Built-in CC0-1.0 empirical Computational Social Science benchmark corpora."""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

from agoraiq.models import DatasetSummary

BUILTIN_DATASET_IDS: tuple[str, ...] = (
    "municipal_ai_hearings",
    "climate_grid_forum",
    "civic_housing_survey",
)

_DATASET_METADATA: dict[str, dict[str, str]] = {
    "municipal_ai_hearings": {
        "title": "Municipal AI Governance Public Hearings",
        "domain": "Urban AI Procurement, Labor & Algorithmic Oversight",
        "license": "CC0-1.0",
        "description": (
            "Curated municipal hearing transcripts covering algorithmic "
            "audits, clerk displacement concerns, citizen assemblies, "
            "civic service efficiency, vendor capture, and equitable access."
        ),
    },
    "climate_grid_forum": {
        "title": "Regional Climate Transition & Power Grid Forum",
        "domain": (
            "Energy Transition, Grid Modernization & Environmental Justice"
        ),
        "license": "CC0-1.0",
        "description": (
            "Structured regional energy forum statements examining utility "
            "oversight, power-plant worker livelihoods, neighborhood "
            "dialogue, grid innovation, utility monopolies, and climate "
            "justice."
        ),
    },
    "civic_housing_survey": {
        "title": "Metropolitan Civic Housing & Zoning Survey",
        "domain": "Housing Affordability, Land Use & Democratic Planning",
        "license": "CC0-1.0",
        "description": (
            "Open-ended metropolitan housing survey responses capturing "
            "permitting accountability, service-worker wage pressure, "
            "participatory zoning assemblies, modular building efficiency, "
            "corporate landlord skepticism, and tenant protection."
        ),
    },
}

_RAW_DATASETS: dict[str, list[dict[str, Any]]] = {
    "municipal_ai_hearings": [
        {
            "doc_id": "mai_01",
            "text": (
                "Independent audits and strict regulatory oversight are "
                "essential before city agencies deploy scoring software. "
                "Transparent governance restores institutional trust among "
                "taxpayers."
            ),
            "speaker": "Councilmember Alvarez",
            "group": "city_council",
            "timestamp": "2025-03-14T14:05:00Z",
            "metadata": {
                "dataset_id": "municipal_ai_hearings",
                "hearing_session": "session_1",
                "district": "District 2",
            },
            "gold_codes": ["INST_TRUST"],
        },
        {
            "doc_id": "mai_02",
            "text": (
                "Clerical workers fear sudden automation layoffs once "
                "automated intake tools replace front-desk jobs. Our union "
                "demands wage guarantees and livelihood security."
            ),
            "speaker": "Steward Bennett",
            "group": "labor_union",
            "timestamp": "2025-03-14T14:12:00Z",
            "metadata": {
                "dataset_id": "municipal_ai_hearings",
                "hearing_session": "session_1",
                "district": "District 4",
            },
            "gold_codes": ["ECON_PRECARITY"],
        },
        {
            "doc_id": "mai_03",
            "text": (
                "Neighborhood citizen assemblies must guide algorithmic "
                "procurement through open democratic deliberation. "
                "Genuine community dialogue helps bridge steep local divides."
            ),
            "speaker": "Organizer Chen",
            "group": "civic_advocacy",
            "timestamp": "2025-03-14T14:20:00Z",
            "metadata": {
                "dataset_id": "municipal_ai_hearings",
                "hearing_session": "session_1",
                "district": "District 1",
            },
            "gold_codes": ["CIVIC_DELIBERATION"],
        },
        {
            "doc_id": "mai_04",
            "text": (
                "Predictive maintenance software brings clear efficiency "
                "gains and faster repair productivity for aging water mains. "
                "Thoughtful innovation creates an opportunity to modernize "
                "municipal fleets."
            ),
            "speaker": "Director Patel",
            "group": "tech_industry",
            "timestamp": "2025-03-14T14:28:00Z",
            "metadata": {
                "dataset_id": "municipal_ai_hearings",
                "hearing_session": "session_1",
                "district": "District 6",
            },
            "gold_codes": ["TECH_OPTIMISM"],
        },
        {
            "doc_id": "mai_05",
            "text": (
                "Corporate software monopolies use aggressive lobby tactics "
                "to capture city hall contracts. Residents reject unchecked "
                "top-down mandates written by distant elites."
            ),
            "speaker": "Resident Morales",
            "group": "resident",
            "timestamp": "2025-03-14T14:35:00Z",
            "metadata": {
                "dataset_id": "municipal_ai_hearings",
                "hearing_session": "session_1",
                "district": "District 5",
            },
            "gold_codes": ["ELITE_SKEPTICISM"],
        },
        {
            "doc_id": "mai_06",
            "text": (
                "Multilingual service portals must prioritize equitable "
                "access and universal protection for elderly households. "
                "Digital policy should strengthen our social safety net "
                "with genuine solidarity."
            ),
            "speaker": "Advocate Okafor",
            "group": "civic_advocacy",
            "timestamp": "2025-03-14T14:43:00Z",
            "metadata": {
                "dataset_id": "municipal_ai_hearings",
                "hearing_session": "session_1",
                "district": "District 3",
            },
            "gold_codes": ["COLLECTIVE_EQUITY"],
        },
        {
            "doc_id": "mai_07",
            "text": (
                "Routine third-party audits and clear institutional "
                "accountability can coexist with scientific innovation. "
                "Strong oversight lets departments accelerate triage "
                "efficiency responsibly."
            ),
            "speaker": "Councilmember Brooks",
            "group": "city_council",
            "timestamp": "2025-03-14T15:02:00Z",
            "metadata": {
                "dataset_id": "municipal_ai_hearings",
                "hearing_session": "session_2",
                "district": "District 2",
            },
            "gold_codes": ["INST_TRUST", "TECH_OPTIMISM"],
        },
        {
            "doc_id": "mai_08",
            "text": (
                "Dispatch workers face mounting economic precarity when "
                "corporate lobby groups push unchecked automation deals. "
                "Rigged vendor contracts threaten union wages and jobs."
            ),
            "speaker": "Representative Kowalski",
            "group": "labor_union",
            "timestamp": "2025-03-14T15:11:00Z",
            "metadata": {
                "dataset_id": "municipal_ai_hearings",
                "hearing_session": "session_2",
                "district": "District 4",
            },
            "gold_codes": ["ECON_PRECARITY", "ELITE_SKEPTICISM"],
        },
        {
            "doc_id": "mai_09",
            "text": (
                "Participatory citizen assemblies should evaluate how new "
                "software serves distributive justice across low-income "
                "blocks. Open dialogue builds lasting solidarity and equity."
            ),
            "speaker": "Resident Nguyen",
            "group": "resident",
            "timestamp": "2025-03-14T15:19:00Z",
            "metadata": {
                "dataset_id": "municipal_ai_hearings",
                "hearing_session": "session_2",
                "district": "District 7",
            },
            "gold_codes": ["CIVIC_DELIBERATION", "COLLECTIVE_EQUITY"],
        },
        {
            "doc_id": "mai_10",
            "text": (
                "Without transparent governance and an independent regulator, "
                "corporate monopolies will capture vital civic registries. "
                "Clear institutional accountability stops rigged mandates."
            ),
            "speaker": "Councilmember Sato",
            "group": "city_council",
            "timestamp": "2025-03-14T15:28:00Z",
            "metadata": {
                "dataset_id": "municipal_ai_hearings",
                "hearing_session": "session_2",
                "district": "District 1",
            },
            "gold_codes": ["INST_TRUST", "ELITE_SKEPTICISM"],
        },
        {
            "doc_id": "mai_11",
            "text": (
                "Software innovation can lift clinic efficiency, yet "
                "automation should not displace municipal nurses or erode "
                "their livelihood. Any budget savings require fair "
                "redistribution and a stronger safety net for affected "
                "workers."
            ),
            "speaker": "Steward Delgado",
            "group": "labor_union",
            "timestamp": "2025-03-14T15:36:00Z",
            "metadata": {
                "dataset_id": "municipal_ai_hearings",
                "hearing_session": "session_2",
                "district": "District 5",
            },
            "gold_codes": [
                "TECH_OPTIMISM",
                "ECON_PRECARITY",
                "COLLECTIVE_EQUITY",
            ],
        },
        {
            "doc_id": "mai_12",
            "text": (
                "A recent breakthrough in routing analytics can accelerate "
                "emergency response and boost productivity. Hosting a "
                "community dialogue lets citizens co-design these tools."
            ),
            "speaker": "Engineer Ross",
            "group": "tech_industry",
            "timestamp": "2025-03-14T15:45:00Z",
            "metadata": {
                "dataset_id": "municipal_ai_hearings",
                "hearing_session": "session_2",
                "district": "District 6",
            },
            "gold_codes": ["TECH_OPTIMISM", "CIVIC_DELIBERATION"],
        },
        {
            "doc_id": "mai_13",
            "text": (
                "We cannot trust opaque scoring rules imposed without "
                "democratic deliberation. Every resident deserves oversight "
                "and participatory assemblies before deployment."
            ),
            "speaker": "Resident Haddad",
            "group": "resident",
            "timestamp": "2025-03-14T15:54:00Z",
            "metadata": {
                "dataset_id": "municipal_ai_hearings",
                "hearing_session": "session_2",
                "district": "District 3",
            },
            "gold_codes": ["INST_TRUST", "CIVIC_DELIBERATION"],
        },
        {
            "doc_id": "mai_14",
            "text": (
                "Unchecked corporate mandates ignore both worker precarity "
                "and universal equity. We need fair protection for staff "
                "facing layoffs alongside strict limits on elite capture."
            ),
            "speaker": "Advocate Mensah",
            "group": "civic_advocacy",
            "timestamp": "2025-03-14T16:03:00Z",
            "metadata": {
                "dataset_id": "municipal_ai_hearings",
                "hearing_session": "session_2",
                "district": "District 7",
            },
            "gold_codes": [
                "ELITE_SKEPTICISM",
                "ECON_PRECARITY",
                "COLLECTIVE_EQUITY",
            ],
        },
    ],
    "climate_grid_forum": [
        {
            "doc_id": "cgf_01",
            "text": (
                "Strict regulator oversight and annual rate audits keep "
                "regional grid governance credible. Transparent reporting "
                "strengthens institutional trust during power upgrades."
            ),
            "speaker": "Commissioner Grant",
            "group": "local_official",
            "timestamp": "2025-04-08T09:05:00Z",
            "metadata": {
                "dataset_id": "climate_grid_forum",
                "panel": "governance",
                "region": "North Basin",
            },
            "gold_codes": ["INST_TRUST"],
        },
        {
            "doc_id": "cgf_02",
            "text": (
                "Coal plant closures risk sudden layoffs and severe wage "
                "loss for experienced line workers. Protecting rural jobs "
                "and family livelihood must stay central."
            ),
            "speaker": "Foreman Miller",
            "group": "ratepayer_coalition",
            "timestamp": "2025-04-08T09:14:00Z",
            "metadata": {
                "dataset_id": "climate_grid_forum",
                "panel": "workforce",
                "region": "East Valley",
            },
            "gold_codes": ["ECON_PRECARITY"],
        },
        {
            "doc_id": "cgf_03",
            "text": (
                "Local citizen assemblies and neighborhood dialogue must "
                "shape substation siting decisions. Participatory "
                "deliberation helps bridge rural and urban priorities."
            ),
            "speaker": "Facilitator Lin",
            "group": "local_official",
            "timestamp": "2025-04-08T09:22:00Z",
            "metadata": {
                "dataset_id": "climate_grid_forum",
                "panel": "siting",
                "region": "South Ridge",
            },
            "gold_codes": ["CIVIC_DELIBERATION"],
        },
        {
            "doc_id": "cgf_04",
            "text": (
                "Battery storage breakthroughs and smart sensors accelerate "
                "grid efficiency during peak heat waves. Scientific "
                "innovation offers a clear opportunity to modernize feeders."
            ),
            "speaker": "Engineer Kapoor",
            "group": "clean_tech",
            "timestamp": "2025-04-08T09:31:00Z",
            "metadata": {
                "dataset_id": "climate_grid_forum",
                "panel": "storage",
                "region": "Metro Core",
            },
            "gold_codes": ["TECH_OPTIMISM"],
        },
        {
            "doc_id": "cgf_05",
            "text": (
                "Investor-owned utility monopolies rely on lobby capture "
                "to push rigged rate hikes. Unchecked corporate mandates "
                "leave families paying for executive errors."
            ),
            "speaker": "Advocate Reyes",
            "group": "ratepayer_coalition",
            "timestamp": "2025-04-08T09:40:00Z",
            "metadata": {
                "dataset_id": "climate_grid_forum",
                "panel": "rates",
                "region": "Westside",
            },
            "gold_codes": ["ELITE_SKEPTICISM"],
        },
        {
            "doc_id": "cgf_06",
            "text": (
                "Climate justice demands universal bill relief and equitable "
                "heat-pump rebates for frontline neighborhoods. Clean air "
                "protection is a shared solidarity commitment."
            ),
            "speaker": "Director Baptiste",
            "group": "environmental_justice",
            "timestamp": "2025-04-08T09:49:00Z",
            "metadata": {
                "dataset_id": "climate_grid_forum",
                "panel": "justice",
                "region": "Harbor Ward",
            },
            "gold_codes": ["COLLECTIVE_EQUITY"],
        },
        {
            "doc_id": "cgf_07",
            "text": (
                "Grid operators welcome scientific innovation that lifts "
                "substation productivity, yet clear institutional "
                "accountability and audits must verify every reliability "
                "claim."
            ),
            "speaker": "Operator Novak",
            "group": "grid_operator",
            "timestamp": "2025-04-08T10:05:00Z",
            "metadata": {
                "dataset_id": "climate_grid_forum",
                "panel": "reliability",
                "region": "North Basin",
            },
            "gold_codes": ["TECH_OPTIMISM", "INST_TRUST"],
        },
        {
            "doc_id": "cgf_08",
            "text": (
                "Automated meter rollouts should not displace field workers "
                "into economic precarity. Fair climate redistribution and a "
                "retraining safety net guarantee equitable outcomes."
            ),
            "speaker": "Organizer Osei",
            "group": "environmental_justice",
            "timestamp": "2025-04-08T10:15:00Z",
            "metadata": {
                "dataset_id": "climate_grid_forum",
                "panel": "workforce",
                "region": "East Valley",
            },
            "gold_codes": ["ECON_PRECARITY", "COLLECTIVE_EQUITY"],
        },
        {
            "doc_id": "cgf_09",
            "text": (
                "Democratic assemblies give citizens a real voice against "
                "utility monopolies and elite capture. Community dialogue "
                "counters top-down corporate mandates."
            ),
            "speaker": "Resident Gallagher",
            "group": "ratepayer_coalition",
            "timestamp": "2025-04-08T10:24:00Z",
            "metadata": {
                "dataset_id": "climate_grid_forum",
                "panel": "governance",
                "region": "Westside",
            },
            "gold_codes": ["CIVIC_DELIBERATION", "ELITE_SKEPTICISM"],
        },
        {
            "doc_id": "cgf_10",
            "text": (
                "Microgrid efficiency and solar breakthroughs accelerate "
                "climate resilience while advancing distributive equity for "
                "rural clinics and universal cooling centers."
            ),
            "speaker": "Founder Tanaka",
            "group": "clean_tech",
            "timestamp": "2025-04-08T10:33:00Z",
            "metadata": {
                "dataset_id": "climate_grid_forum",
                "panel": "storage",
                "region": "South Ridge",
            },
            "gold_codes": ["TECH_OPTIMISM", "COLLECTIVE_EQUITY"],
        },
        {
            "doc_id": "cgf_11",
            "text": (
                "Independent audits expose when corporate lobby networks "
                "try to capture rate boards. Strong regulator oversight "
                "restores trust in regional governance."
            ),
            "speaker": "Commissioner Diaz",
            "group": "local_official",
            "timestamp": "2025-04-08T10:42:00Z",
            "metadata": {
                "dataset_id": "climate_grid_forum",
                "panel": "rates",
                "region": "Metro Core",
            },
            "gold_codes": ["INST_TRUST", "ELITE_SKEPTICISM"],
        },
        {
            "doc_id": "cgf_12",
            "text": (
                "Technicians worry that rapid automation and utility "
                "monopolies will cut union jobs and erode wages. Without "
                "checks on corporate mandates, worker precarity deepens."
            ),
            "speaker": "Steward Petrov",
            "group": "grid_operator",
            "timestamp": "2025-04-08T10:51:00Z",
            "metadata": {
                "dataset_id": "climate_grid_forum",
                "panel": "workforce",
                "region": "Harbor Ward",
            },
            "gold_codes": ["ECON_PRECARITY", "ELITE_SKEPTICISM"],
        },
        {
            "doc_id": "cgf_13",
            "text": (
                "Hosting participatory forums builds community trust and "
                "institutional accountability around grid innovation and "
                "efficiency investments. Citizens expect transparent "
                "governance and open dialogue."
            ),
            "speaker": "Coordinator Park",
            "group": "grid_operator",
            "timestamp": "2025-04-08T11:02:00Z",
            "metadata": {
                "dataset_id": "climate_grid_forum",
                "panel": "siting",
                "region": "North Basin",
            },
            "gold_codes": [
                "CIVIC_DELIBERATION",
                "INST_TRUST",
                "TECH_OPTIMISM",
            ],
        },
        {
            "doc_id": "cgf_14",
            "text": (
                "Climate justice and worker livelihood belong together in "
                "democratic deliberation. Citizen assemblies can design "
                "equitable jobs programs that honor solidarity."
            ),
            "speaker": "Advocate Farah",
            "group": "environmental_justice",
            "timestamp": "2025-04-08T11:12:00Z",
            "metadata": {
                "dataset_id": "climate_grid_forum",
                "panel": "justice",
                "region": "Harbor Ward",
            },
            "gold_codes": [
                "COLLECTIVE_EQUITY",
                "ECON_PRECARITY",
                "CIVIC_DELIBERATION",
            ],
        },
    ],
    "civic_housing_survey": [
        {
            "doc_id": "chs_01",
            "text": (
                "Clear permitting audits and transparent zoning governance "
                "build institutional trust across every ward. Consistent "
                "regulator accountability reduces costly delays."
            ),
            "speaker": "Planner Whitman",
            "group": "urban_planner",
            "timestamp": "2025-05-02T11:00:00Z",
            "metadata": {
                "dataset_id": "civic_housing_survey",
                "wave": "spring_2025",
                "ward": "Ward 1",
            },
            "gold_codes": ["INST_TRUST"],
        },
        {
            "doc_id": "chs_02",
            "text": (
                "Service workers face acute economic precarity when flat "
                "wages cannot keep pace with rising rent. Losing nearby "
                "jobs threatens family livelihood across the metro."
            ),
            "speaker": "Tenant Rivera",
            "group": "tenant_union",
            "timestamp": "2025-05-02T11:08:00Z",
            "metadata": {
                "dataset_id": "civic_housing_survey",
                "wave": "spring_2025",
                "ward": "Ward 3",
            },
            "gold_codes": ["ECON_PRECARITY"],
        },
        {
            "doc_id": "chs_03",
            "text": (
                "Neighborhood citizen assemblies and participatory "
                "deliberation should guide density maps. Respectful "
                "community dialogue helps bridge renter and owner views."
            ),
            "speaker": "Chairwoman O'Connor",
            "group": "homeowner_assoc",
            "timestamp": "2025-05-02T11:16:00Z",
            "metadata": {
                "dataset_id": "civic_housing_survey",
                "wave": "spring_2025",
                "ward": "Ward 2",
            },
            "gold_codes": ["CIVIC_DELIBERATION"],
        },
        {
            "doc_id": "chs_04",
            "text": (
                "Modular timber innovation and factory building efficiency "
                "accelerate apartment supply and construction productivity. "
                "New designs offer a timely opportunity to modernize codes."
            ),
            "speaker": "Builder Hassan",
            "group": "developer",
            "timestamp": "2025-05-02T11:24:00Z",
            "metadata": {
                "dataset_id": "civic_housing_survey",
                "wave": "spring_2025",
                "ward": "Ward 5",
            },
            "gold_codes": ["TECH_OPTIMISM"],
        },
        {
            "doc_id": "chs_05",
            "text": (
                "Corporate landlord monopolies and real-estate lobby groups "
                "capture city committees to guard rigged tax loopholes. "
                "Renters resent unchecked mandates favored by elites."
            ),
            "speaker": "Organizer Cruz",
            "group": "tenant_union",
            "timestamp": "2025-05-02T11:32:00Z",
            "metadata": {
                "dataset_id": "civic_housing_survey",
                "wave": "spring_2025",
                "ward": "Ward 4",
            },
            "gold_codes": ["ELITE_SKEPTICISM"],
        },
        {
            "doc_id": "chs_06",
            "text": (
                "Universal voucher protection and equitable land trusts "
                "anchor housing justice for low-income seniors. A durable "
                "safety net reflects regional solidarity."
            ),
            "speaker": "Director Cho",
            "group": "housing_nonprofit",
            "timestamp": "2025-05-02T11:40:00Z",
            "metadata": {
                "dataset_id": "civic_housing_survey",
                "wave": "spring_2025",
                "ward": "Ward 6",
            },
            "gold_codes": ["COLLECTIVE_EQUITY"],
        },
        {
            "doc_id": "chs_07",
            "text": (
                "Modernizing digital permitting boosts efficiency and "
                "builder productivity, provided independent audits and "
                "transparent governance safeguard institutional trust."
            ),
            "speaker": "Planner Singh",
            "group": "urban_planner",
            "timestamp": "2025-05-02T11:48:00Z",
            "metadata": {
                "dataset_id": "civic_housing_survey",
                "wave": "spring_2025",
                "ward": "Ward 1",
            },
            "gold_codes": ["TECH_OPTIMISM", "INST_TRUST"],
        },
        {
            "doc_id": "chs_08",
            "text": (
                "Corporate monopolies displace hospitality workers when "
                "unchecked rent hikes outstrip local wages. Rigged zoning "
                "rules deepen worker precarity."
            ),
            "speaker": "Tenant Mensah",
            "group": "tenant_union",
            "timestamp": "2025-05-02T11:56:00Z",
            "metadata": {
                "dataset_id": "civic_housing_survey",
                "wave": "spring_2025",
                "ward": "Ward 3",
            },
            "gold_codes": ["ELITE_SKEPTICISM", "ECON_PRECARITY"],
        },
        {
            "doc_id": "chs_09",
            "text": (
                "Democratic assemblies allow citizens to co-create "
                "equitable inclusionary policies. Participatory dialogue "
                "advances housing justice and neighborhood solidarity."
            ),
            "speaker": "Coordinator Vance",
            "group": "housing_nonprofit",
            "timestamp": "2025-05-02T12:04:00Z",
            "metadata": {
                "dataset_id": "civic_housing_survey",
                "wave": "spring_2025",
                "ward": "Ward 6",
            },
            "gold_codes": ["CIVIC_DELIBERATION", "COLLECTIVE_EQUITY"],
        },
        {
            "doc_id": "chs_10",
            "text": (
                "Homeowners distrust top-down mandates drafted behind "
                "closed doors by wealthy elites, even when pitched as "
                "housing innovation and efficiency. Genuine community "
                "deliberation and citizen assemblies restore consent."
            ),
            "speaker": "Resident Foster",
            "group": "homeowner_assoc",
            "timestamp": "2025-05-02T12:12:00Z",
            "metadata": {
                "dataset_id": "civic_housing_survey",
                "wave": "spring_2025",
                "ward": "Ward 2",
            },
            "gold_codes": [
                "ELITE_SKEPTICISM",
                "TECH_OPTIMISM",
                "CIVIC_DELIBERATION",
            ],
        },
        {
            "doc_id": "chs_11",
            "text": (
                "Low-wage workers need equitable rent protection and a "
                "strong eviction safety net. Fair redistribution keeps "
                "essential jobs staffed inside the city."
            ),
            "speaker": "Caseworker Al-Mansoor",
            "group": "housing_nonprofit",
            "timestamp": "2025-05-02T12:20:00Z",
            "metadata": {
                "dataset_id": "civic_housing_survey",
                "wave": "spring_2025",
                "ward": "Ward 4",
            },
            "gold_codes": ["ECON_PRECARITY", "COLLECTIVE_EQUITY"],
        },
        {
            "doc_id": "chs_12",
            "text": (
                "Prefabrication breakthroughs accelerate climate-friendly "
                "apartments with lower utility bills. Smart innovation "
                "expands universal equity for young families."
            ),
            "speaker": "Developer Lindqvist",
            "group": "developer",
            "timestamp": "2025-05-02T12:28:00Z",
            "metadata": {
                "dataset_id": "civic_housing_survey",
                "wave": "spring_2025",
                "ward": "Ward 5",
            },
            "gold_codes": ["TECH_OPTIMISM", "COLLECTIVE_EQUITY"],
        },
        {
            "doc_id": "chs_13",
            "text": (
                "Transparent oversight of housing funds prevents lobby "
                "capture and restores institutional accountability. "
                "Independent audits show residents that rules are not rigged."
            ),
            "speaker": "Planner Gutierrez",
            "group": "urban_planner",
            "timestamp": "2025-05-02T12:36:00Z",
            "metadata": {
                "dataset_id": "civic_housing_survey",
                "wave": "spring_2025",
                "ward": "Ward 1",
            },
            "gold_codes": ["INST_TRUST", "ELITE_SKEPTICISM"],
        },
        {
            "doc_id": "chs_14",
            "text": (
                "Transparent governance paired with neighborhood dialogue "
                "helps bridge mistrust over zoning changes while stabilizing "
                "wages and jobs for local workers. Open citizen assemblies "
                "ensure accountability for families."
            ),
            "speaker": "Resident Takahashi",
            "group": "homeowner_assoc",
            "timestamp": "2025-05-02T12:44:00Z",
            "metadata": {
                "dataset_id": "civic_housing_survey",
                "wave": "spring_2025",
                "ward": "Ward 2",
            },
            "gold_codes": [
                "INST_TRUST",
                "CIVIC_DELIBERATION",
                "ECON_PRECARITY",
            ],
        },
    ],
}


def _resolve_collision_safe_path(target_path: Path) -> Path:
    """Return a non-colliding file path by appending _1, _2, ... if needed."""
    if not (target_path.exists() or target_path.is_symlink()):
        return target_path
    stem = target_path.stem
    suffix = target_path.suffix
    parent = target_path.parent
    idx = 1
    while True:
        candidate = parent / f"{stem}_{idx}{suffix}"
        if not (candidate.exists() or candidate.is_symlink()):
            return candidate
        idx += 1


def list_builtin_datasets() -> list[DatasetSummary]:
    """Return metadata summaries for all built-in CC0-1.0 CSS datasets."""
    summaries: list[DatasetSummary] = []
    for dataset_id in BUILTIN_DATASET_IDS:
        meta = _DATASET_METADATA[dataset_id]
        records = _RAW_DATASETS[dataset_id]
        groups = sorted({str(r["group"]) for r in records if r.get("group")})
        code_ids = sorted(
            {
                str(code)
                for r in records
                for code in r.get("gold_codes", [])
            }
        )
        summaries.append(
            DatasetSummary(
                dataset_id=dataset_id,
                title=meta["title"],
                domain=meta["domain"],
                description=meta["description"],
                license=meta["license"],
                document_count=len(records),
                has_gold_codes=all(
                    bool(r.get("gold_codes")) for r in records
                ),
                groups=groups,
                code_ids=code_ids,
            )
        )
    return summaries


def get_builtin_dataset(dataset_id: str) -> list[dict[str, Any]]:
    """Return a defensive deep copy of a built-in CSS benchmark corpus."""
    if dataset_id not in _RAW_DATASETS:
        available = ", ".join(BUILTIN_DATASET_IDS)
        msg = (
            f"Unknown built-in dataset '{dataset_id}'. "
            f"Available datasets: {available}"
        )
        raise ValueError(msg)

    records: list[dict[str, Any]] = []
    for item in _RAW_DATASETS[dataset_id]:
        rec = copy.deepcopy(item)
        rec["sanitized_text"] = rec["text"]
        records.append(rec)
    return records


def materialize_dataset(dataset_id: str, target_dir: Path | str) -> Path:
    """Write a built-in dataset to target_dir as a collision-safe JSONL file."""
    records = get_builtin_dataset(dataset_id)
    dest_dir = Path(target_dir).expanduser().resolve()
    if dest_dir.exists() and not dest_dir.is_dir():
        msg = f"Target path is not a directory: {dest_dir}"
        raise NotADirectoryError(msg)
    dest_dir.mkdir(parents=True, exist_ok=True)

    output_path = _resolve_collision_safe_path(
        dest_dir / f"{dataset_id}.jsonl"
    )
    lines: list[str] = []
    for rec in records:
        disk_row = {
            "doc_id": rec["doc_id"],
            "text": rec["text"],
            "speaker": rec["speaker"],
            "group": rec["group"],
            "timestamp": rec["timestamp"],
            "metadata": rec["metadata"],
            "gold_codes": rec["gold_codes"],
        }
        lines.append(json.dumps(disk_row, ensure_ascii=False))
    output_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return output_path
