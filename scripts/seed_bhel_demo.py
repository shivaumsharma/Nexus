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
import os

import httpx

# -- Suppliers (raw-material origin / country) ------------------------------
# risk_level is about *geopolitical/supply* risk (concentration + exposure to
# export controls or tariffs), not financial or execution risk. Content below
# reflects public reporting as of ~July 2026 (dated per item); refresh by
# re-running research and updating this file, it is not a live feed.
SUPPLIERS = [
    (
        "supplier-domestic-steel",
        "Domestic Steel Mills (SAIL / Tata / JSW)",
        {
            "risk_level": "moderate",
            "origin_country": "India (SAIL, Tata Steel, JSW Steel)",
            "production_share": (
                "India is the world's 2nd-largest crude steel producer; BHEL "
                "sources the large majority of boiler & structural steel domestically."
            ),
            "explanation": (
                "Mostly shielded from a direct cutoff since it's domestic -- but "
                "US tariffs squeeze the export economics of BHEL's own overseas "
                "deals (like the Dangote turbine order) and reshape where global "
                "steel gets redirected, indirectly moving domestic prices."
            ),
            "note": "Domestic-sourced; exposed indirectly via US tariffs on Indian steel exports.",
            "news_query": "India steel tariff export",
            "trend_label": "US Section 232 tariff rate on steel exports (%)",
            "trend": [
                {"date": "2025-02", "value": 25, "label": "Tariff raised to 25%, country exemptions eliminated"},
                {"date": "2025-06", "value": 50, "label": "Doubled to 50%"},
                {"date": "2025-08", "value": 50, "label": "Scope expanded to 400+ derivative product codes"},
                {"date": "2026-07", "value": 50, "label": "Holding at 50%; separate 10% baseline tariff under litigation"},
            ],
            "latest_news": [
                {
                    "date": "2026-07",
                    "text": (
                        "US Section 232 tariffs remain at 50% on steel articles and 25% on "
                        "derivative products; a separate 10% baseline tariff is being litigated "
                        "and may lapse around July 24, 2026."
                    ),
                },
                {
                    "date": "2026",
                    "text": (
                        "Indian steelmakers (e.g. Jindal Stainless) have pushed for a 25% "
                        "domestic safeguard duty on stainless steel imports, citing dumping "
                        "risk from tariff-diverted global supply."
                    ),
                },
            ],
        },
    ),
    (
        "supplier-copper-imports",
        "Imported Copper Concentrate (Chile / Zambia / DRC)",
        {
            "risk_level": "high",
            "origin_country": "Chile, Zambia, DR Congo (via smelters)",
            "production_share": (
                "India imports over 90% of its copper concentrate and over 520,000 "
                "tonnes of refined copper in FY25 ($10B+); domestic mined output "
                "covers only ~570kt of ~1.9 million tonnes of annual demand."
            ),
            "explanation": (
                "The single biggest structural risk in this whole map -- not one "
                "tariff or one export ban, but a permanent, deepening dependency "
                "(India may import 91-97% of copper concentrate by 2047). It "
                "touches nearly every BHEL project, from thermal turbines to HVDC "
                "transmission."
            ),
            "note": "India imports >90% of copper concentrate -- a deep, structural dependency, tariff or no tariff.",
            "news_query": "India copper import price",
            "trend_label": "Indian copper price by quarter ($/kg)",
            "trend": [
                {"date": "2025 Q1", "value": 9.22, "label": "Baseline"},
                {"date": "2025 Q4", "value": 10.54, "label": "+9.7% QoQ"},
                {"date": "2026 Q1", "value": 11.68, "label": "+10.8% QoQ"},
            ],
            "latest_news": [
                {
                    "date": "2026-07-21",
                    "text": (
                        "Indian copper price at Rs 1,313/kg, up 0.52% on the day; tight global "
                        "concentrate supply and smelter maintenance are driving near-term price "
                        "strength and backwardation."
                    ),
                },
                {
                    "date": "2026 Q1",
                    "text": "Indian copper prices rose 10.8% quarter-on-quarter, continuing a multi-quarter upward trend driven by tight concentrate supply.",
                },
            ],
        },
    ),
    (
        "supplier-china-rare-earth",
        "Rare-Earth Magnets (China)",
        {
            "risk_level": "high",
            "origin_country": "China (~90% of global rare-earth magnet supply)",
            "production_share": (
                "India sources 85-90% of its rare-earth magnets from China; "
                "domestic PLI-backed production targets only 5,000 tonnes/year "
                "by 2030 (roughly 25% of India's demand)."
            ),
            "explanation": (
                "The most acute single-point risk in the map: one country "
                "supplying ~90% of a material that specific nuclear turbine "
                "programs need, with a pause on the harshest export curbs set to "
                "expire around November 2026. India's domestic magnet industry is "
                "real but years away from covering the gap."
            ),
            "note": "China supplies ~90% of global rare-earth magnets; restricted exports April 2025, curbs paused (not lifted) through Nov 2026.",
            "news_query": "China rare earth magnet export India",
            "latest_news": [
                {
                    "date": "2026-07",
                    "text": "China's pause on the harshest rare-earth export restrictions is set to expire around November 2026 -- the reprieve is temporary, not resolved.",
                },
                {
                    "date": "2026 (early)",
                    "text": "China began clearing rare-earth magnet export licenses to India after Foreign Minister Wang Yi's visit eased tensions.",
                },
                {
                    "date": "2026-03",
                    "text": "India approved a Rs 700 crore indigenous rare-earth magnet facility in Uttar Pradesh under the ECMS/PLI scheme; new capacity from projects like this starts coming online in summer 2026.",
                },
            ],
        },
    ),
    (
        "supplier-forgings-japan-europe",
        "Specialty Turbine Forgings & Castings (Japan / Europe)",
        {
            "risk_level": "moderate",
            "origin_country": "Japan, Europe",
            "production_share": (
                "No single dominant country the way copper/rare-earths are, but "
                "very few facilities worldwide can forge the largest turbine and "
                "generator shafts."
            ),
            "explanation": (
                "Less acute than copper or rare earths, but a real bottleneck: "
                "BHEL's biggest turbine/generator shafts depend on a small number "
                "of heavy-forging facilities worldwide, so lead times -- not just "
                "price -- are the main risk here."
            ),
            "note": "Large single-piece turbine/generator forgings are a globally concentrated capability.",
            "news_query": "turbine forging supply chain",
            "latest_news": [
                {
                    "date": "ongoing",
                    "text": "Capacity for the largest single-piece forgings (1000+ ton presses) remains concentrated in a handful of Japanese, European, and Chinese facilities.",
                },
            ],
        },
    ),
    (
        "supplier-aluminum",
        "Aluminum (Domestic + Imported)",
        {
            "risk_level": "moderate",
            "origin_country": "India (domestic smelters) + imports",
            "production_share": "India is a large global aluminum producer, but still a major target of US metals tariffs on exports.",
            "explanation": (
                "Similar story to steel: mostly a domestic-supply material for "
                "BHEL, but US tariffs are a persistent tax on BHEL's "
                "competitiveness in any aluminum-heavy export deal."
            ),
            "note": "US aluminum tariffs at an effective 50% in 2025-26 with exemptions eliminated, pressuring export competitiveness.",
            "news_query": "India aluminum tariff export",
            "trend_label": "US Section 232 tariff rate on aluminum exports (%)",
            "trend": [
                {"date": "2025-02", "value": 25, "label": "Raised to 25%, country exemptions eliminated"},
                {"date": "2025-03", "value": 25, "label": "General approved exclusions terminated"},
                {"date": "2025-06", "value": 50, "label": "Doubled to 50%"},
                {"date": "2026-07", "value": 50, "label": "Holding at 50%"},
            ],
            "latest_news": [
                {
                    "date": "2026-07",
                    "text": "Section 232 aluminum tariffs remain at 50% on primary articles, 25% on derivatives -- exemptions removed since 2025.",
                },
                {
                    "date": "2026-02",
                    "text": "A separate India-specific reciprocal tariff was cut from 25% to 18%; metals-specific Section 232 tariffs are unaffected by that change.",
                },
            ],
        },
    ),
    (
        "supplier-germany-electrolyser",
        "Electrolyser Stack Technology (thyssenkrupp nucera, Germany)",
        {
            "risk_level": "moderate",
            "origin_country": "Germany (technology partner), phased indigenization underway",
            "production_share": "Currently import/technology-transfer dependent; the BHEL-thyssenkrupp nucera deal is explicitly aimed at shifting manufacturing to India over time.",
            "explanation": (
                "A risk that's actively shrinking by design -- every year this "
                "partnership matures, less of the Green Hydrogen program depends "
                "on imported stack components."
            ),
            "note": "BHEL signed a 2026 collaboration for phased indigenization of alkaline electrolyser systems.",
            "news_query": "thyssenkrupp nucera electrolyser India",
            "latest_news": [
                {
                    "date": "2026-07-07",
                    "text": "BHEL signed a Strategic Collaboration Agreement with thyssenkrupp nucera India for Alkaline Electrolyser Systems, with phased indigenization of components.",
                },
            ],
        },
    ),
    (
        "supplier-dae-nuclear-alloys",
        "Nuclear-Grade Special Alloys (Domestic, DAE-controlled)",
        {
            "risk_level": "low",
            "origin_country": "India (Department of Atomic Energy-controlled domestic chain)",
            "production_share": "Fully domestic and tightly regulated -- deliberately insulated from ordinary import/export dynamics.",
            "explanation": (
                "The lowest likelihood-of-disruption node in the whole map, "
                "precisely because India treats it as strategically sensitive -- "
                "but it still feeds two of BHEL's most important programs "
                "(Kudankulam, the 700 MWe PHWR turbines, naval gas turbines), so "
                "if it were disrupted, the impact would still be serious."
            ),
            "note": "Sourced through India's tightly regulated domestic Department of Atomic Energy supply chain -- low external exposure.",
            "news_query": "India Department of Atomic Energy nuclear alloy",
            "latest_news": [
                {
                    "date": "ongoing",
                    "text": "No significant external supply-chain disruptions reported -- that's by design, given its strategic/defense sensitivity.",
                },
            ],
        },
    ),
    (
        "supplier-crgo-steel",
        "CRGO Electrical Steel (China / Japan / Korea / Russia)",
        {
            "risk_level": "high",
            "origin_country": "China, Japan, South Korea, Russia",
            "production_share": (
                "India imports ~90% of its CRGO (Cold Rolled Grain Oriented) "
                "electrical steel requirements; the only domestic producer "
                "(JSW JFE Electrical Steel, via the former thyssenkrupp Nashik "
                "plant) covers under a tenth of national demand."
            ),
            "explanation": (
                "The most specific, least-known risk in this map: every single "
                "transformer BHEL builds needs CRGO steel for its magnetic core, "
                "and India has almost no domestic capacity. An anti-dumping "
                "investigation opened in June 2026 against the exact countries "
                "BHEL depends on could raise costs right as the global transformer "
                "industry is already running a 2-3 year manufacturing backlog."
            ),
            "note": "~90% import-dependent (China/Japan/Korea/Russia); active 2026 anti-dumping investigation against those same countries.",
            "news_query": "CRGO electrical steel India anti-dumping",
            "trend_label": "Indian electrical steel price ($/tonne)",
            "trend": [
                {"date": "2026-03", "value": 2065, "label": "Rising on transmission/distribution demand"},
            ],
            "latest_news": [
                {
                    "date": "2026-06-22",
                    "text": (
                        "India's DGTR formally launched an anti-dumping investigation into CRGO "
                        "and amorphous metal imports from China, Japan, Korea, and Russia, "
                        "following a complaint from the sole domestic producer."
                    ),
                },
                {
                    "date": "2026",
                    "text": (
                        "Analysts (GTRI) warn the anti-dumping duty could push up transformer "
                        "costs and impact grid expansion, since CRGO is indispensable and "
                        "domestic supply covers under 10% of demand."
                    ),
                },
                {
                    "date": "2026 (ongoing)",
                    "text": "The global transformer industry faces a 2-3 year manufacturing backlog; price pressure is unlikely to ease before 2027.",
                },
            ],
        },
    ),
]

# -- Raw materials, each sourced_from one supplier ---------------------------
# (id, name, supplier_id, short description of what the material actually is / is used for)
MATERIALS = [
    (
        "material-boiler-steel",
        "Boiler & Structural Steel",
        "supplier-domestic-steel",
        "Heavy-gauge steel used in the pressure parts, headers, and structural framing of thermal power boilers.",
    ),
    (
        "material-copper",
        "Copper (Windings / Conductors)",
        "supplier-copper-imports",
        "Used in generator windings, transformer coils, and electrical conductors across nearly every BHEL product line.",
    ),
    (
        "material-rare-earth-magnets",
        "Rare-Earth Permanent Magnets",
        "supplier-china-rare-earth",
        "Neodymium-based permanent magnets used in certain generator excitation and control systems.",
    ),
    (
        "material-turbine-forgings",
        "Turbine Forgings & Castings",
        "supplier-forgings-japan-europe",
        "Large single-piece forged and cast components -- turbine rotors, generator shafts, casings -- machined to extremely tight tolerances.",
    ),
    (
        "material-aluminum",
        "Aluminum (Conductors / Structures)",
        "supplier-aluminum",
        "Used in electrical conductors, bus bars, and structural components, especially in transmission equipment.",
    ),
    (
        "material-electrolyser-components",
        "Electrolyser Stack Components",
        "supplier-germany-electrolyser",
        "Stack components (electrodes, membranes, cell frames) at the core of alkaline electrolysers that split water into hydrogen and oxygen.",
    ),
    (
        "material-nuclear-alloys",
        "Nuclear-Grade Special Alloys",
        "supplier-dae-nuclear-alloys",
        "Radiation- and corrosion-resistant alloys used in reactor-adjacent components, qualified under strict nuclear-grade standards.",
    ),
    (
        "material-crgo-steel",
        "CRGO Electrical Steel (Transformer Cores)",
        "supplier-crgo-steel",
        "Cold Rolled Grain Oriented electrical steel used for transformer magnetic cores -- its grain structure minimizes energy loss.",
    ),
]

# -- BHEL's real, named, current projects, each requiring several materials -
# (id, name, description, [required material ids])
PROJECTS = [
    (
        "project-meja-stpp",
        "Meja Super Thermal Power Project (3x800MW)",
        "A 3x800MW coal-based supercritical thermal power project in Uttar Pradesh for NTPC, an EPC contract worth roughly Rs 21,000 crore, to be commissioned within 70 months.",
        ["material-boiler-steel", "material-turbine-forgings", "material-copper", "material-crgo-steel"],
    ),
    (
        "project-telangana-stpp2",
        "Telangana Stage-II STPP (3x800MW)",
        "A 3x800MW supercritical thermal power project for NTPC in Telangana, worth roughly Rs 29,344 crore.",
        ["material-boiler-steel", "material-turbine-forgings", "material-copper", "material-crgo-steel"],
    ),
    (
        "project-sipat-stpp3",
        "Sipat Stage-III STPP (1x800MW, Chhattisgarh)",
        "A 1x800MW supercritical thermal power extension at NTPC's Sipat station in Chhattisgarh, worth over Rs 6,100 crore.",
        ["material-boiler-steel", "material-turbine-forgings", "material-copper", "material-crgo-steel"],
    ),
    (
        "project-kudankulam-34",
        "Kudankulam Nuclear Units 3 & 4 (Erection)",
        "Erection works for Units 3 & 4 of the Kudankulam Nuclear Power Plant in Tamil Nadu -- India's largest nuclear power station, built with Russian VVER reactor technology.",
        ["material-nuclear-alloys", "material-copper", "material-turbine-forgings"],
    ),
    (
        "project-phwr-700",
        "700 MWe PHWR Steam Turbine Generators",
        "BHEL's first order for steam turbine generators at the new, larger 700 MWe rating for India's indigenously developed Pressurised Heavy Water Reactors -- a breakthrough for BHEL's nuclear segment.",
        ["material-nuclear-alloys", "material-copper", "material-turbine-forgings", "material-rare-earth-magnets"],
    ),
    (
        "project-khavda-nagpur-hvdc",
        "Khavda-Nagpur 800kV HVDC Transmission",
        "An 800kV, 6,000MW, ~1,200km HVDC transmission link (with Hitachi Energy) moving renewable power from Gujarat to Maharashtra, targeted for completion by 2029.",
        ["material-copper", "material-aluminum", "material-boiler-steel", "material-crgo-steel"],
    ),
    (
        "project-dangote-nigeria",
        "Dangote Refinery Gas Turbines (Nigeria Export)",
        "BHEL's largest export order to date: eight gas turbines for the Dangote Petroleum Refinery in Nigeria, worth roughly Rs 2,000-2,500 crore.",
        ["material-turbine-forgings", "material-copper", "material-boiler-steel"],
    ),
    (
        "project-lm2500-naval",
        "LM2500 Naval Gas Turbine Fabrication (DRDO-NSTL)",
        "Fabrication of LM2500 gas turbine components for Indian Navy vessels, under a technology agreement with DRDO's Naval Science & Technological Laboratory.",
        ["material-turbine-forgings", "material-nuclear-alloys", "material-copper"],
    ),
    (
        "project-green-hydrogen",
        "Green Hydrogen Electrolyser Manufacturing",
        "A strategic collaboration with thyssenkrupp nucera to develop and manufacture alkaline electrolyser systems in India for green hydrogen production, with phased indigenization of components.",
        ["material-electrolyser-components", "material-boiler-steel", "material-copper"],
    ),
    (
        "project-coal-gasification",
        "Coal Gasification Projects",
        "Projects applying coal gasification technology for downstream fertiliser and chemical production, reducing reliance on imported natural gas feedstock.",
        ["material-boiler-steel", "material-turbine-forgings"],
    ),
]

# -- End customers, each depends_on one or more projects ---------------------
# (id, name, description, [project ids depended on])
CUSTOMERS = [
    (
        "customer-ntpc",
        "NTPC Ltd",
        "India's largest power utility (state-run), the primary customer for BHEL's thermal power EPC business.",
        ["project-meja-stpp", "project-telangana-stpp2", "project-sipat-stpp3"],
    ),
    (
        "customer-npcil",
        "NPCIL",
        "Nuclear Power Corporation of India Limited -- the sole operator of India's nuclear power plants and BHEL's customer for nuclear turbine/generator equipment.",
        ["project-kudankulam-34", "project-phwr-700"],
    ),
    (
        "customer-powergrid",
        "Power Grid Corporation of India",
        "The central transmission utility responsible for India's interstate power transmission network.",
        ["project-khavda-nagpur-hvdc"],
    ),
    (
        "customer-indian-navy",
        "Indian Navy / DRDO-NSTL",
        "The Indian Navy, via DRDO's NSTL laboratory, building indigenous naval gas turbine capability.",
        ["project-lm2500-naval"],
    ),
    (
        "customer-dangote",
        "Dangote Petroleum Refinery (Nigeria)",
        "Africa's largest oil refinery complex, under development by the Dangote Group in Nigeria.",
        ["project-dangote-nigeria"],
    ),
    (
        "customer-green-h2-offtakers",
        "National Green Hydrogen Mission Off-takers",
        "Industrial sectors (steel, fertiliser, refining, transportation) targeted by India's National Green Hydrogen Mission as future off-takers of green hydrogen.",
        ["project-green-hydrogen"],
    ),
    (
        "customer-industrial-offtakers",
        "Coal Gasification Off-takers (Fertiliser/Chemicals)",
        "Fertiliser and chemical manufacturers that would use syngas from coal gasification instead of imported natural gas or naphtha.",
        ["project-coal-gasification"],
    ),
]


def seed(base_url: str, admin_username: str, admin_password: str) -> None:
    with httpx.Client(base_url=base_url, timeout=15) as client:
        client.post(
            "/auth/register", json={"username": admin_username, "password": admin_password}
        )
        token = client.post(
            "/auth/login", data={"username": admin_username, "password": admin_password}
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

        for node_id, name, _supplier_id, description in MATERIALS:
            create_node(node_id, name, "raw_material", {"description": description})

        for node_id, name, description, _materials in PROJECTS:
            create_node(node_id, name, "project", {"description": description})

        for node_id, name, description, _projects in CUSTOMERS:
            create_node(node_id, name, "customer", {"description": description})

        for node_id, _name, supplier_id, _description in MATERIALS:
            create_edge(node_id, supplier_id, "sourced_from")

        for node_id, _name, _description, material_ids in PROJECTS:
            for material_id in material_ids:
                create_edge(node_id, material_id, "requires")

        for node_id, _name, _description, project_ids in CUSTOMERS:
            for project_id in project_ids:
                create_edge(node_id, project_id, "depends_on")

        node_count = len(SUPPLIERS) + len(MATERIALS) + len(PROJECTS) + len(CUSTOMERS)
        edge_count = (
            len(MATERIALS)
            + sum(len(m) for _, _, _, m in PROJECTS)
            + sum(len(p) for _, _, _, p in CUSTOMERS)
        )
        print(f"Seeded {node_count} nodes and {edge_count} edges.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument(
        "--admin-username",
        default=os.environ.get("SEED_ADMIN_USERNAME", "seed-admin"),
        help="Username to bootstrap as ADMIN (first user ever registered gets that role). "
        "Defaults to $SEED_ADMIN_USERNAME or 'seed-admin'.",
    )
    parser.add_argument(
        "--admin-password",
        default=os.environ.get("SEED_ADMIN_PASSWORD"),
        help="Password for the bootstrapped admin account. Required -- set via this flag or "
        "$SEED_ADMIN_PASSWORD. No default: never bake a real admin password into source.",
    )
    args = parser.parse_args()
    if not args.admin_password:
        parser.error(
            "--admin-password is required (or set $SEED_ADMIN_PASSWORD). "
            "This account is bootstrapped as full ADMIN -- pick a real password, "
            "especially if --base-url points anywhere but localhost."
        )
    seed(args.base_url, args.admin_username, args.admin_password)
