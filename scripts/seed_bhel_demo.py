"""
seed_bhel_demo.py

Seeds the running Nexus API with an illustrative model of BHEL (Bharat
Heavy Electricals Limited): its real, publicly-known business segments
and current named projects, the raw materials those projects consume,
where those materials are known to come from, and who the end
customers are.

This is NOT BHEL's actual confidential bill-of-materials or supplier
list -- that isn't public. It's built from public reporting (BHEL press
releases, business press, government/industry sources) to be a
realistic, defensible illustration of supply-chain risk modeling,
including two real 2025 geopolitical events:

  - China's April 2025 export restrictions on rare-earth elements and
    magnets (partially eased after August 2025 talks) -- China supplies
    ~90% of the world's rare-earth magnets.
  - India's structural, deepening dependence on imported copper
    concentrate (>90% of concentrate imported; refined copper imports
    over 520,000 tonnes / $10B+ in FY25).

Run against a live Nexus API:

    python scripts/seed_bhel_demo.py [--base-url http://127.0.0.1:8000]
"""

from __future__ import annotations

import argparse

import httpx

# -- Suppliers (raw-material origin / country) ------------------------------
# risk_level is about *geopolitical/supply* risk (concentration + exposure to
# export controls or tariffs), not financial or execution risk.
SUPPLIERS = [
    (
        "supplier-domestic-steel",
        "Domestic Steel Mills (SAIL / Tata / JSW)",
        {
            "risk_level": "moderate",
            "note": (
                "Mostly domestic. US Section 232 tariffs on steel reached 50% in "
                "2025 with exemptions removed, squeezing Indian steel export "
                "economics and domestic pricing dynamics."
            ),
        },
    ),
    (
        "supplier-copper-imports",
        "Imported Copper Concentrate (Chile / Zambia / DRC)",
        {
            "risk_level": "high",
            "note": (
                "India imports over 90% of its copper concentrate and over "
                "520,000 tonnes of refined copper in FY25 (worth $10B+) -- a "
                "deep, structural import dependency, tariff or no tariff."
            ),
        },
    ),
    (
        "supplier-china-rare-earth",
        "Rare-Earth Magnets (China)",
        {
            "risk_level": "high",
            "note": (
                "China supplies ~90% of the world's rare-earth magnets. It "
                "restricted exports of 7 rare-earth elements and magnets in "
                "April 2025, easing some curbs after August 2025 talks."
            ),
        },
    ),
    (
        "supplier-forgings-japan-europe",
        "Specialty Turbine Forgings & Castings (Japan / Europe)",
        {
            "risk_level": "moderate",
            "note": "Large single-piece turbine/generator forgings are a globally concentrated capability.",
        },
    ),
    (
        "supplier-aluminum",
        "Aluminum (Domestic + Imported)",
        {
            "risk_level": "moderate",
            "note": "US aluminum tariffs rose to an effective 50% in 2025 with exemptions eliminated, pressuring export competitiveness.",
        },
    ),
    (
        "supplier-germany-electrolyser",
        "Electrolyser Stack Technology (thyssenkrupp nucera, Germany)",
        {
            "risk_level": "moderate",
            "note": "BHEL signed a 2026 collaboration for phased indigenization of alkaline electrolyser systems, reducing import share over time.",
        },
    ),
    (
        "supplier-dae-nuclear-alloys",
        "Nuclear-Grade Special Alloys (Domestic, DAE-controlled)",
        {
            "risk_level": "low",
            "note": "Sourced through India's tightly regulated domestic Department of Atomic Energy supply chain -- low external exposure.",
        },
    ),
]

# -- Raw materials, each sourced_from one supplier ---------------------------
MATERIALS = [
    ("material-boiler-steel", "Boiler & Structural Steel", "supplier-domestic-steel"),
    ("material-copper", "Copper (Windings / Conductors)", "supplier-copper-imports"),
    ("material-rare-earth-magnets", "Rare-Earth Permanent Magnets", "supplier-china-rare-earth"),
    ("material-turbine-forgings", "Turbine Forgings & Castings", "supplier-forgings-japan-europe"),
    ("material-aluminum", "Aluminum (Conductors / Structures)", "supplier-aluminum"),
    ("material-electrolyser-components", "Electrolyser Stack Components", "supplier-germany-electrolyser"),
    ("material-nuclear-alloys", "Nuclear-Grade Special Alloys", "supplier-dae-nuclear-alloys"),
]

# -- BHEL's real, named, current projects, each requiring several materials -
PROJECTS = [
    (
        "project-meja-stpp",
        "Meja Super Thermal Power Project (3x800MW)",
        ["material-boiler-steel", "material-turbine-forgings", "material-copper"],
    ),
    (
        "project-telangana-stpp2",
        "Telangana Stage-II STPP (3x800MW)",
        ["material-boiler-steel", "material-turbine-forgings", "material-copper"],
    ),
    (
        "project-sipat-stpp3",
        "Sipat Stage-III STPP (1x800MW, Chhattisgarh)",
        ["material-boiler-steel", "material-turbine-forgings", "material-copper"],
    ),
    (
        "project-kudankulam-34",
        "Kudankulam Nuclear Units 3 & 4 (Erection)",
        ["material-nuclear-alloys", "material-copper", "material-turbine-forgings"],
    ),
    (
        "project-phwr-700",
        "700 MWe PHWR Steam Turbine Generators",
        ["material-nuclear-alloys", "material-copper", "material-turbine-forgings", "material-rare-earth-magnets"],
    ),
    (
        "project-khavda-nagpur-hvdc",
        "Khavda-Nagpur 800kV HVDC Transmission",
        ["material-copper", "material-aluminum", "material-boiler-steel"],
    ),
    (
        "project-dangote-nigeria",
        "Dangote Refinery Gas Turbines (Nigeria Export)",
        ["material-turbine-forgings", "material-copper", "material-boiler-steel"],
    ),
    (
        "project-lm2500-naval",
        "LM2500 Naval Gas Turbine Fabrication (DRDO-NSTL)",
        ["material-turbine-forgings", "material-nuclear-alloys", "material-copper"],
    ),
    (
        "project-green-hydrogen",
        "Green Hydrogen Electrolyser Manufacturing",
        ["material-electrolyser-components", "material-boiler-steel", "material-copper"],
    ),
    (
        "project-coal-gasification",
        "Coal Gasification Projects",
        ["material-boiler-steel", "material-turbine-forgings"],
    ),
]

# -- End customers, each depends_on one or more projects ---------------------
CUSTOMERS = [
    ("customer-ntpc", "NTPC Ltd", ["project-meja-stpp", "project-telangana-stpp2", "project-sipat-stpp3"]),
    ("customer-npcil", "NPCIL", ["project-kudankulam-34", "project-phwr-700"]),
    ("customer-powergrid", "Power Grid Corporation of India", ["project-khavda-nagpur-hvdc"]),
    ("customer-indian-navy", "Indian Navy / DRDO-NSTL", ["project-lm2500-naval"]),
    ("customer-dangote", "Dangote Petroleum Refinery (Nigeria)", ["project-dangote-nigeria"]),
    ("customer-green-h2-offtakers", "National Green Hydrogen Mission Off-takers", ["project-green-hydrogen"]),
    ("customer-industrial-offtakers", "Coal Gasification Off-takers (Fertiliser/Chemicals)", ["project-coal-gasification"]),
]


def seed(base_url: str) -> None:
    with httpx.Client(base_url=base_url, timeout=15) as client:
        client.post(
            "/auth/register", json={"username": "seed-admin", "password": "seed-password-123"}
        )
        token = client.post(
            "/auth/login", data={"username": "seed-admin", "password": "seed-password-123"}
        ).json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        def create_node(node_id: str, name: str, node_type: str, metadata: dict | None = None) -> None:
            resp = client.post(
                "/graph/nodes",
                json={"id": node_id, "name": name, "node_type": node_type, "metadata": metadata or {}},
                headers=headers,
            )
            assert resp.status_code in (201, 409), resp.text

        def create_edge(source_id: str, target_id: str, dependency_type: str) -> None:
            resp = client.post(
                "/graph/edges",
                json={"source_id": source_id, "target_id": target_id, "dependency_type": dependency_type},
                headers=headers,
            )
            assert resp.status_code in (201, 409), resp.text

        for node_id, name, metadata in SUPPLIERS:
            create_node(node_id, name, "supplier", metadata)

        for node_id, name, _supplier_id in MATERIALS:
            create_node(node_id, name, "raw_material")

        for node_id, name, _materials in PROJECTS:
            create_node(node_id, name, "project")

        for node_id, name, _projects in CUSTOMERS:
            create_node(node_id, name, "customer")

        for node_id, _name, supplier_id in MATERIALS:
            create_edge(node_id, supplier_id, "sourced_from")

        for node_id, _name, material_ids in PROJECTS:
            for material_id in material_ids:
                create_edge(node_id, material_id, "requires")

        for node_id, _name, project_ids in CUSTOMERS:
            for project_id in project_ids:
                create_edge(node_id, project_id, "depends_on")

        node_count = len(SUPPLIERS) + len(MATERIALS) + len(PROJECTS) + len(CUSTOMERS)
        edge_count = (
            len(MATERIALS)
            + sum(len(m) for _, _, m in PROJECTS)
            + sum(len(p) for _, _, p in CUSTOMERS)
        )
        print(f"Seeded {node_count} nodes and {edge_count} edges.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    args = parser.parse_args()
    seed(args.base_url)
